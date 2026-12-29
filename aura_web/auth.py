from __future__ import annotations

import hashlib
import os
import re
import secrets
import smtplib
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Iterator

from argon2 import PasswordHasher

PASSWORD_HASHER = PasswordHasher()
EMAIL_PATTERN = re.compile(r"^[^\s@]{1,64}@[^\s@.]{1,255}\.[^\s@.]{2,63}$")
SESSION_COOKIE = "aura_session"
SESSION_LIFETIME = timedelta(days=7)
VERIFICATION_LIFETIME = timedelta(hours=24)


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    web_origin: str = "http://localhost:5173"
    allowed_origins: tuple[str, ...] = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    )
    dev_verification: bool = False
    cookie_secure: bool = False
    bind_host: str = "127.0.0.1"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_starttls: bool = True
    seed_admin_email: str = ""
    seed_admin_password: str = ""
    seed_user_email: str = ""
    seed_user_password: str = ""

    @classmethod
    def from_env(cls, root: Path) -> Settings:
        origins = os.environ.get("AURA_ALLOWED_ORIGINS", "")
        web_origin = os.environ.get("AURA_WEB_ORIGIN", "http://localhost:5173").rstrip("/")
        allowed_origins = tuple(
            origin.strip().rstrip("/")
            for origin in (origins.split(",") if origins else cls.allowed_origins)
            if origin.strip()
        )
        if web_origin not in allowed_origins:
            allowed_origins += (web_origin,)
        return cls(
            data_dir=Path(os.environ.get("AURA_DATA_DIR", root / "donnees" / "application")),
            web_origin=web_origin,
            allowed_origins=allowed_origins,
            dev_verification=os.environ.get("AURA_AUTH_DEV_MODE", "").lower() == "true",
            cookie_secure=os.environ.get("AURA_COOKIE_SECURE", "").lower() == "true",
            bind_host=os.environ.get("AURA_BIND_HOST", "127.0.0.1"),
            smtp_host=os.environ.get("AURA_SMTP_HOST", ""),
            smtp_port=int(os.environ.get("AURA_SMTP_PORT", "587")),
            smtp_username=os.environ.get("AURA_SMTP_USERNAME", ""),
            smtp_password=os.environ.get("AURA_SMTP_PASSWORD", ""),
            smtp_from=os.environ.get("AURA_SMTP_FROM", ""),
            smtp_starttls=os.environ.get("AURA_SMTP_STARTTLS", "true").lower() == "true",
            seed_admin_email=os.environ.get("AURA_SEED_ADMIN_EMAIL", "").strip(),
            seed_admin_password=os.environ.get("AURA_SEED_ADMIN_PASSWORD", ""),
            seed_user_email=os.environ.get("AURA_SEED_USER_EMAIL", "").strip(),
            seed_user_password=os.environ.get("AURA_SEED_USER_PASSWORD", ""),
        )

    @property
    def database(self) -> Path:
        return self.data_dir / "aura.sqlite3"


class AuthStore:
    def __init__(self, database: Path):
        self.database = database
        database.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(database.parent, 0o700)
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('admin', 'user')),
                    email_verified_at TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS one_time_tokens (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    purpose TEXT NOT NULL CHECK (purpose = 'verify_email'),
                    expires_at TEXT NOT NULL,
                    consumed_at TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS web_sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS web_sessions_user_id ON web_sessions(user_id);
                CREATE TABLE IF NOT EXISTS rate_limits (
                    bucket TEXT PRIMARY KEY,
                    window_started_at INTEGER NOT NULL,
                    attempts INTEGER NOT NULL
                );
                """
            )
            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(users)").fetchall()
            }
            if "role" not in columns:
                connection.execute(
                    "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user' "
                    "CHECK (role IN ('admin', 'user'))"
                )
        os.chmod(database, 0o600)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def take_rate_limit(self, key: str, limit: int, window_seconds: int) -> bool:
        now = int(datetime.now(timezone.utc).timestamp())
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT window_started_at, attempts FROM rate_limits WHERE bucket = ?",
                (key,),
            ).fetchone()
            if row is None or now - row["window_started_at"] >= window_seconds:
                connection.execute(
                    """
                    INSERT INTO rate_limits(bucket, window_started_at, attempts)
                    VALUES(?, ?, 1)
                    ON CONFLICT(bucket) DO UPDATE SET
                        window_started_at = excluded.window_started_at, attempts = 1
                    """,
                    (key, now),
                )
                return True
            if row["attempts"] >= limit:
                return False
            connection.execute(
                "UPDATE rate_limits SET attempts = attempts + 1 WHERE bucket = ?", (key,)
            )
            return True

    def create_user(
        self,
        email: str,
        password_hash: str,
        *,
        role: str = "user",
        verified: bool = False,
    ) -> str | None:
        if role not in {"admin", "user"}:
            raise ValueError("Rôle de compte invalide.")
        user_id = str(uuid.uuid4())
        now = utc_now()
        try:
            with self.connect() as connection:
                connection.execute(
                    """
                    INSERT INTO users(id, email, password_hash, role, email_verified_at, created_at)
                    VALUES(?, ?, ?, ?, ?, ?)
                    """,
                    (user_id, email, password_hash, role, now if verified else None, now),
                )
        except sqlite3.IntegrityError:
            return None
        return user_id

    def seed_accounts(self, accounts: list[tuple[str, str, str]]) -> None:
        prepared = []
        seen_emails: set[str] = set()
        for email, password, role in accounts:
            if role not in {"admin", "user"}:
                raise ValueError("Rôle de compte invalide.")
            normalized_email, normalized_password = validate_credentials(email, password)
            if normalized_email in seen_emails:
                raise ValueError("Les adresses des comptes seed doivent être différentes.")
            seen_emails.add(normalized_email)
            prepared.append(
                (normalized_email, PASSWORD_HASHER.hash(normalized_password), role)
            )

        now = utc_now()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            for email, _, role in prepared:
                existing = connection.execute(
                    "SELECT role, email_verified_at FROM users WHERE email = ?", (email,)
                ).fetchone()
                if existing is not None and existing["role"] != role:
                    raise RuntimeError(
                        f"Le compte seed {email!r} existe déjà avec un rôle différent."
                    )
                if existing is not None and existing["email_verified_at"] is None:
                    raise RuntimeError(
                        f"Le compte seed {email!r} existe mais n’a pas vérifié son adresse."
                    )
            for email, password_hash, role in prepared:
                connection.execute(
                    """
                    INSERT INTO users(id, email, password_hash, role, email_verified_at, created_at)
                    VALUES(?, ?, ?, ?, ?, ?)
                    ON CONFLICT(email) DO NOTHING
                    """,
                    (str(uuid.uuid4()), email, password_hash, role, now, now),
                )

    def get_user_by_email(self, email: str) -> sqlite3.Row | None:
        with self.connect() as connection:
            return connection.execute(
                "SELECT * FROM users WHERE email = ?", (email,)
            ).fetchone()

    def user_for_session(self, token: str) -> sqlite3.Row | None:
        with self.connect() as connection:
            return connection.execute(
                """
                SELECT users.id, users.email, users.role
                FROM web_sessions
                JOIN users ON users.id = web_sessions.user_id
                WHERE web_sessions.token_hash = ? AND web_sessions.expires_at > ?
                  AND users.email_verified_at IS NOT NULL
                """,
                (digest(token), utc_now()),
            ).fetchone()

    def issue_verification(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        now = utc_now()
        with self.connect() as connection:
            connection.execute(
                "UPDATE one_time_tokens SET consumed_at = ? WHERE user_id = ? AND consumed_at IS NULL",
                (now, user_id),
            )
            connection.execute(
                """
                INSERT INTO one_time_tokens(token_hash, user_id, purpose, expires_at, created_at)
                VALUES(?, ?, 'verify_email', ?, ?)
                """,
                (digest(token), user_id, (datetime.now(timezone.utc) + VERIFICATION_LIFETIME).isoformat(), now),
            )
        return token

    def verify_email(self, token: str) -> bool:
        now = utc_now()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT user_id FROM one_time_tokens
                WHERE token_hash = ? AND purpose = 'verify_email'
                  AND consumed_at IS NULL AND expires_at > ?
                """,
                (digest(token), now),
            ).fetchone()
            if row is None:
                connection.rollback()
                return False
            connection.execute(
                "UPDATE one_time_tokens SET consumed_at = ? WHERE token_hash = ?",
                (now, digest(token)),
            )
            connection.execute(
                "UPDATE users SET email_verified_at = ? WHERE id = ?", (now, row["user_id"])
            )
            connection.commit()
        return True

    def create_session(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO web_sessions(token_hash, user_id, expires_at, created_at) VALUES(?, ?, ?, ?)",
                (digest(token), user_id, (now + SESSION_LIFETIME).isoformat(), now.isoformat()),
            )
        return token

    def delete_session(self, token: str) -> None:
        with self.connect() as connection:
            connection.execute("DELETE FROM web_sessions WHERE token_hash = ?", (digest(token),))


def validate_credentials(email: str, password: str) -> tuple[str, str]:
    normalized_email = validate_email(email)
    if len(password) < 12 or len(password) > 128:
        raise ValueError("Le mot de passe doit contenir entre 12 et 128 caractères.")
    return normalized_email, password


def validate_email(email: str) -> str:
    normalized_email = email.strip().casefold()
    if not EMAIL_PATTERN.fullmatch(normalized_email):
        raise ValueError("Saisissez une adresse e-mail valide.")
    return normalized_email


def send_verification_email(settings: Settings, email: str, link: str) -> None:
    if not settings.smtp_host or not settings.smtp_from:
        raise RuntimeError("Le serveur e-mail n’est pas configuré. Renseignez les paramètres SMTP.")
    message = EmailMessage()
    message["Subject"] = "Vérifiez votre adresse e-mail — AURA"
    message["From"] = settings.smtp_from
    message["To"] = email
    message.set_content(
        "Bonjour,\n\n"
        "Pour activer votre compte AURA, ouvrez ce lien de vérification :\n"
        f"{link}\n\n"
        "Ce lien expire dans 24 heures. Si vous n’avez pas créé ce compte, ignorez ce message.\n"
    )
    smtp_client = smtplib.SMTP if settings.smtp_starttls else smtplib.SMTP_SSL
    with smtp_client(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_starttls:
            smtp.starttls()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
