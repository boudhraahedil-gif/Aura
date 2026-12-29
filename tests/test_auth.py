import asyncio
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aura_web.auth import AuthStore, Settings  # noqa: E402
from aura_web.server import (
    OpenCodeManager,
    OpenCodeUnavailable,
    build_opencode_environment,
    create_app,
    seed_configured_accounts,
)  # noqa: E402

ORIGIN = "http://localhost:5173"
HEADERS = {"Origin": ORIGIN, "X-Aura-Request": "1"}
PASSWORD = "correct-horse-battery-staple"


class FakeOpenCodeManager:
    def __init__(self):
        self.user_ids = []

    async def get(self, user_id):
        self.user_ids.append(user_id)
        return 0, "not-used"

    async def close(self):
        pass

    async def close_user(self, user_id):
        pass


def make_client(tmp_path, *, dev_verification=True, mailer=None, manager=None):
    settings = Settings(
        data_dir=tmp_path / "private",
        dev_verification=dev_verification,
        allowed_origins=(ORIGIN,),
    )
    app = create_app(settings, opencode_manager=manager or FakeOpenCodeManager(), mailer=mailer)
    return TestClient(app, client=("127.0.0.1", 12345))


def register_and_verify(client, email, role=None):
    credentials = {"email": email, "password": PASSWORD}
    if role is not None:
        credentials["role"] = role
    response = client.post(
        "/auth/register",
        json=credentials,
        headers=HEADERS,
    )
    assert response.status_code == 202
    link = response.json().get("devVerificationUrl")
    assert link
    token = parse_qs(urlparse(link).query)["token"][0]
    return token


def test_signup_requires_verified_email_and_issues_private_session(tmp_path):
    with make_client(tmp_path) as client:
        token = register_and_verify(client, "Alice@example.com", role="admin")
        assert client.post(
            "/auth/login", json={"email": "alice@example.com", "password": PASSWORD}, headers=HEADERS
        ).status_code == 403

        verified = client.post("/auth/verify", json={"token": token}, headers=HEADERS)
        assert verified.status_code == 200
        assert client.post("/auth/verify", json={"token": token}, headers=HEADERS).status_code == 400

        response = client.post(
            "/auth/login", json={"email": "alice@example.com", "password": PASSWORD}, headers=HEADERS
        )
        assert response.status_code == 200
        assert response.headers["set-cookie"].startswith("aura_session=")
        assert "httponly" in response.headers["set-cookie"].lower()
        current_user = client.get("/auth/me").json()["user"]
        assert current_user["email"] == "alice@example.com"
        assert current_user["role"] == "user"
        assert response.json()["user"]["role"] == "user"

        store = AuthStore(tmp_path / "private" / "aura.sqlite3")
        session_token = client.cookies.get("aura_session")
        with store.connect() as connection:
            row = connection.execute("SELECT password_hash FROM users").fetchone()
            assert row["password_hash"] != PASSWORD
            assert PASSWORD not in row["password_hash"]
            saved_session = connection.execute("SELECT token_hash FROM web_sessions").fetchone()
            assert saved_session["token_hash"] == hashlib.sha256(session_token.encode()).hexdigest()
            assert saved_session["token_hash"] != session_token

        assert client.post("/auth/logout", headers=HEADERS).status_code == 204
        assert client.get("/auth/me").status_code == 401


def test_open_code_proxy_requires_login_and_maps_each_account_separately(tmp_path):
    manager = FakeOpenCodeManager()
    with make_client(tmp_path, manager=manager) as first, make_client(
        tmp_path / "second", manager=manager
    ) as second:
        assert first.get("/api/mcp").status_code == 401
        assert first.post("/api/session", json={}, headers=HEADERS).status_code == 401
        assert manager.user_ids == []

        first_token = register_and_verify(first, "one@example.com")
        first.post("/auth/verify", json={"token": first_token}, headers=HEADERS)
        first.post("/auth/login", json={"email": "one@example.com", "password": PASSWORD}, headers=HEADERS)
        assert first.get("/api/mcp").status_code == 502

        second_token = register_and_verify(second, "two@example.com")
        second.post("/auth/verify", json={"token": second_token}, headers=HEADERS)
        second.post("/auth/login", json={"email": "two@example.com", "password": PASSWORD}, headers=HEADERS)
        assert second.get("/api/mcp").status_code == 502
        assert len(manager.user_ids) == 2
        assert manager.user_ids[0] != manager.user_ids[1]


def test_auth_mutations_reject_requests_without_same_origin_header(tmp_path):
    with make_client(tmp_path) as client:
        response = client.post(
            "/auth/register",
            json={"email": "alice@example.com", "password": PASSWORD},
        )
        assert response.status_code == 403


def test_local_verification_mode_cannot_bind_to_public_interface(tmp_path):
    settings = Settings(
        data_dir=tmp_path / "private",
        dev_verification=True,
        bind_host="0.0.0.0",
    )
    try:
        create_app(settings, opencode_manager=FakeOpenCodeManager())
    except RuntimeError as error:
        assert "localhost" in str(error)
    else:
        raise AssertionError("Public bind was accepted with local verification enabled")


def test_auth_rate_limit_blocks_after_configured_attempts(tmp_path):
    store = AuthStore(tmp_path / "private" / "aura.sqlite3")

    assert store.take_rate_limit("login:client", 2, 900)
    assert store.take_rate_limit("login:client", 2, 900)
    assert not store.take_rate_limit("login:client", 2, 900)


def test_seeded_admin_and_user_are_verified_and_seed_is_idempotent(tmp_path):
    settings = Settings(
        data_dir=tmp_path / "private",
        seed_admin_email="Admin@example.test",
        seed_admin_password="admin-seed-password-123",
        seed_user_email="analyst@example.test",
        seed_user_password="user-seed-password-456",
    )
    app = create_app(settings, opencode_manager=FakeOpenCodeManager())
    store = app.state.auth_store

    with store.connect() as connection:
        users = connection.execute(
            "SELECT id, email, password_hash, role, email_verified_at FROM users ORDER BY role"
        ).fetchall()
    assert [(user["email"], user["role"]) for user in users] == [
        ("admin@example.test", "admin"),
        ("analyst@example.test", "user"),
    ]
    assert all(user["email_verified_at"] for user in users)
    assert all(user["password_hash"] not in {"admin-seed-password-123", "user-seed-password-456"} for user in users)
    original = {user["email"]: (user["id"], user["password_hash"]) for user in users}

    seed_configured_accounts(settings, store)
    with store.connect() as connection:
        repeated = connection.execute("SELECT id, email, password_hash FROM users").fetchall()
    assert {user["email"]: (user["id"], user["password_hash"]) for user in repeated} == original

    with TestClient(app) as client:
        response = client.post(
            "/auth/login",
            json={"email": "admin@example.test", "password": "admin-seed-password-123"},
            headers=HEADERS,
        )
    assert response.status_code == 200
    assert response.json()["user"]["role"] == "admin"


def test_seed_rejects_partial_configuration_and_duplicate_emails(tmp_path):
    store = AuthStore(tmp_path / "private" / "aura.sqlite3")
    partial = Settings(
        data_dir=tmp_path / "private",
        seed_admin_email="admin@example.test",
    )
    with pytest.raises(RuntimeError, match="renseignez les quatre"):
        seed_configured_accounts(partial, store)

    duplicate = Settings(
        data_dir=tmp_path / "private",
        seed_admin_email="same@example.test",
        seed_admin_password="admin-seed-password-123",
        seed_user_email="SAME@example.test",
        seed_user_password="user-seed-password-456",
    )
    with pytest.raises(RuntimeError, match="adresses"):
        seed_configured_accounts(duplicate, store)
    with store.connect() as connection:
        assert connection.execute("SELECT count(*) FROM users").fetchone()[0] == 0


def test_seed_refuses_to_promote_existing_account_or_replace_password(tmp_path):
    store = AuthStore(tmp_path / "private" / "aura.sqlite3")
    user_id = store.create_user(
        "admin@example.test",
        "existing-password-hash",
        role="user",
        verified=True,
    )
    with pytest.raises(RuntimeError, match="rôle différent"):
        store.seed_accounts(
            [
                ("admin@example.test", "admin-seed-password-123", "admin"),
                ("analyst@example.test", "user-seed-password-456", "user"),
            ]
        )
    with store.connect() as connection:
        users = connection.execute(
            "SELECT id, email, password_hash, role FROM users"
        ).fetchall()
    assert [(user["id"], user["email"], user["password_hash"], user["role"]) for user in users] == [
        (user_id, "admin@example.test", "existing-password-hash", "user")
    ]


def test_existing_auth_database_gets_user_role_migration(tmp_path):
    database = tmp_path / "private" / "aura.sqlite3"
    database.parent.mkdir()
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            CREATE TABLE users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                email_verified_at TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "INSERT INTO users VALUES('legacy-id', 'old@example.test', 'hash', 'verified', 'created')"
        )

    store = AuthStore(database)
    with store.connect() as connection:
        migrated = connection.execute(
            "SELECT role FROM users WHERE id = 'legacy-id'"
        ).fetchone()
    assert migrated["role"] == "user"


def test_opencode_environment_keeps_email_and_master_secrets_out(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "/usr/bin")
    monkeypatch.setenv("OPENCODE_API_KEY", "master-provider-secret")
    monkeypatch.setenv("AURA_SMTP_PASSWORD", "mail-password")
    monkeypatch.setenv("LITELLM_KEY", "local-provider-key")
    user_home = tmp_path / "users" / "account" / "home"
    output = tmp_path / "users" / "account" / "sortie"

    environment = build_opencode_environment(
        home=user_home,
        output=output,
        output_root=tmp_path / "users",
        password="generated-server-password",
        bank="aura-account",
        llm_url="http://127.0.0.1:4000/v1",
        llm_key="local-provider-key",
    )

    assert environment["HOME"] == str(user_home)
    assert environment["AURA_SORTIE_DIR"] == str(output)
    assert environment["AURA_SORTIE_ROOT"] == str(tmp_path / "users")
    assert environment["AURA_HINDSIGHT_BANK"] == "aura-account"
    assert environment["LITELLM_KEY"] == "local-provider-key"
    assert "OPENCODE_API_KEY" not in environment
    assert "AURA_SMTP_PASSWORD" not in environment


def test_each_account_receives_a_distinct_private_workspace(tmp_path):
    manager = OpenCodeManager(Settings(data_dir=tmp_path / "private"))
    _, first_home, first_output = manager._prepare_workspace("f671ff44-581b-46a4-9525-28670f1d2ef2")
    _, second_home, second_output = manager._prepare_workspace("d843d933-849e-4e77-a770-cd06c70d513d")
    (first_output / "note.md").write_text("account one", encoding="utf-8")

    assert first_home != second_home
    assert first_output != second_output
    assert (first_output / "note.md").read_text(encoding="utf-8") == "account one"
    assert not (second_output / "note.md").exists()


def test_workspace_refuses_a_symlink_to_another_location(tmp_path):
    settings = Settings(data_dir=tmp_path / "private")
    manager = OpenCodeManager(settings)
    external = tmp_path / "external"
    external.mkdir()
    user_id = "f671ff44-581b-46a4-9525-28670f1d2ef2"
    (manager.data_root / user_id).symlink_to(external, target_is_directory=True)

    try:
        manager._prepare_workspace(user_id)
    except OpenCodeUnavailable as error:
        assert "refusé" in str(error)
    else:
        raise AssertionError("Symlinked workspace was accepted")
    assert not (external / "home").exists()


def test_opencode_manager_starts_one_private_server_per_account(tmp_path, monkeypatch):
    executable = tmp_path / "fake-opencode"
    executable.write_text(
        """#!/usr/bin/env python3
import base64
import http.server
import json
import os
import sys

output = os.environ["AURA_SORTIE_DIR"]
with open(os.path.join(output, "process.json"), "w", encoding="utf-8") as stream:
    json.dump({
        "home": os.environ["HOME"],
        "output": output,
        "bank": os.environ["AURA_HINDSIGHT_BANK"],
        "has_mail_password": "AURA_SMTP_PASSWORD" in os.environ,
        "has_master_api_key": "OPENCODE_API_KEY" in os.environ,
    }, stream)

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        expected = "Basic " + base64.b64encode(
            ("opencode:" + os.environ["OPENCODE_SERVER_PASSWORD"]).encode()
        ).decode()
        self.send_response(200 if self.path == "/api/mcp" and self.headers.get("Authorization") == expected else 401)
        self.end_headers()
        self.wfile.write(b"{}")
    def log_message(self, *_):
        pass

http.server.HTTPServer(("127.0.0.1", int(sys.argv[-1])), Handler).serve_forever()
""",
        encoding="utf-8",
    )
    executable.chmod(0o700)
    monkeypatch.setenv("AURA_OPENCODE_BIN", str(executable))
    monkeypatch.setenv("LITELLM_URL", "http://127.0.0.1:4000/v1")
    monkeypatch.setenv("LITELLM_KEY", "local-key")
    monkeypatch.setenv("AURA_SMTP_PASSWORD", "must-not-be-inherited")
    monkeypatch.setenv("OPENCODE_API_KEY", "must-not-be-inherited")
    manager = OpenCodeManager(Settings(data_dir=tmp_path / "private"))

    async def verify_processes():
        first_id = "f671ff44-581b-46a4-9525-28670f1d2ef2"
        second_id = "d843d933-849e-4e77-a770-cd06c70d513d"
        first_port, _ = await manager.get(first_id)
        second_port, _ = await manager.get(second_id)
        first_data = json.loads(
            (manager.data_root / first_id / "sortie" / "process.json").read_text()
        )
        second_data = json.loads(
            (manager.data_root / second_id / "sortie" / "process.json").read_text()
        )
        assert first_port != second_port
        assert first_data["home"] != second_data["home"]
        assert first_data["output"] != second_data["output"]
        assert first_data["bank"] != second_data["bank"]
        assert not first_data["has_mail_password"] and not first_data["has_master_api_key"]
        assert not second_data["has_mail_password"] and not second_data["has_master_api_key"]
        await manager.close()

    try:
        asyncio.run(verify_processes())
    finally:
        asyncio.run(manager.close())


def test_smtp_failure_is_reported_and_token_is_not_returned(tmp_path):
    def failing_mailer(*_):
        raise OSError("smtp unavailable")

    with make_client(tmp_path, dev_verification=False, mailer=failing_mailer) as client:
        response = client.post(
            "/auth/register",
            json={"email": "alice@example.com", "password": PASSWORD},
            headers=HEADERS,
        )
        assert response.status_code == 503
        assert "SMTP" in response.json()["detail"]
        assert "token" not in response.text.lower()

        connection = sqlite3.connect(tmp_path / "private" / "aura.sqlite3")
        try:
            token_hash = connection.execute(
                "SELECT token_hash FROM one_time_tokens"
            ).fetchone()[0]
        finally:
            connection.close()
        assert len(token_hash) == 64
        assert hashlib.sha256(b"not-the-token").hexdigest() != token_hash
