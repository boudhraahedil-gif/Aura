from __future__ import annotations

import asyncio
import base64
import os
import secrets
import shutil
import smtplib
import socket
import subprocess
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from argon2 import exceptions as argon2_errors
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from aura_web.auth import (
    AuthStore,
    SESSION_COOKIE,
    SESSION_LIFETIME,
    Settings,
    PASSWORD_HASHER,
    digest,
    send_verification_email,
    validate_credentials,
    validate_email,
)

ROOT = Path(__file__).resolve().parents[1]
_DUMMY_PASSWORD_HASH = PASSWORD_HASHER.hash(secrets.token_urlsafe(32))


class Credentials(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=128)


class VerificationRequest(BaseModel):
    token: str = Field(min_length=20, max_length=128)


class EmailAddress(BaseModel):
    email: str = Field(max_length=320)


class OpenCodeUnavailable(Exception):
    pass


class SpaStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as error:
            if error.status_code != 404:
                raise
            return await super().get_response("index.html", scope)


class OpenCodeManager:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.data_root = settings.data_dir.resolve() / "users"
        self.data_root.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(self.data_root, 0o700)
        self.processes: dict[str, tuple[subprocess.Popen[bytes], int, str]] = {}
        self.locks: dict[str, asyncio.Lock] = {}

    async def get(self, user_id: str) -> tuple[int, str]:
        lock = self.locks.setdefault(user_id, asyncio.Lock())
        async with lock:
            existing = self.processes.get(user_id)
            if existing and existing[0].poll() is None:
                return existing[1], existing[2]
            if existing:
                self.processes.pop(user_id, None)

            parsed_id, home, output = self._prepare_workspace(user_id)
            user_dir = home.parent

            executable = os.environ.get("AURA_OPENCODE_BIN", "opencode")
            command = shutil.which(executable) if os.path.sep not in executable else executable
            if not command or not Path(command).is_file():
                raise OpenCodeUnavailable("La commande OpenCode est introuvable sur le serveur.")
            llm_url = os.environ.get("LITELLM_URL")
            llm_key = os.environ.get("LITELLM_KEY")
            if not llm_url or not llm_key:
                raise OpenCodeUnavailable("La configuration du fournisseur LiteLLM est incomplète.")
            port = available_port()
            password = secrets.token_urlsafe(36)
            environment = build_opencode_environment(
                home=home,
                output=output,
                output_root=self.data_root,
                password=password,
                bank=f"aura-{parsed_id.hex}",
                llm_url=llm_url,
                llm_key=llm_key,
            )
            log_path = user_dir / "opencode.log"
            try:
                with log_path.open("ab") as log_file:
                    process = subprocess.Popen(
                        [command, "serve", "--hostname", "127.0.0.1", "--port", str(port)],
                        cwd=ROOT,
                        env=environment,
                        stdin=subprocess.DEVNULL,
                        stdout=log_file,
                        stderr=subprocess.STDOUT,
                        start_new_session=True,
                        close_fds=True,
                    )
            except OSError as error:
                raise OpenCodeUnavailable("Impossible de démarrer OpenCode.") from error

            self.processes[user_id] = (process, port, password)
            authorization = "Basic " + base64.b64encode(
                f"opencode:{password}".encode("utf-8")
            ).decode("ascii")
            ready = False
            async with httpx.AsyncClient(timeout=1, trust_env=False) as client:
                for _ in range(60):
                    if process.poll() is not None:
                        break
                    try:
                        response = await client.get(
                            f"http://127.0.0.1:{port}/api/mcp",
                            headers={"Authorization": authorization},
                        )
                        if response.is_success:
                            ready = True
                            break
                    except httpx.HTTPError:
                        pass
                    await asyncio.sleep(0.5)
            if not ready:
                self._stop(process)
                self.processes.pop(user_id, None)
                raise OpenCodeUnavailable("OpenCode n’a pas démarré correctement.")
            return port, password

    def _prepare_workspace(self, user_id: str) -> tuple[uuid.UUID, Path, Path]:
        try:
            parsed_id = uuid.UUID(user_id)
        except ValueError as error:
            raise OpenCodeUnavailable("Espace utilisateur invalide.") from error

        user_dir = self.data_root / str(parsed_id)
        if user_dir.is_symlink():
            raise OpenCodeUnavailable("Espace utilisateur refusé.")
        user_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not user_dir.resolve().is_relative_to(self.data_root):
            raise OpenCodeUnavailable("Espace utilisateur refusé.")
        os.chmod(user_dir, 0o700)
        home = user_dir / "home"
        output = user_dir / "sortie"
        for directory in (home, output):
            if directory.is_symlink():
                raise OpenCodeUnavailable("Espace utilisateur refusé.")
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            if not directory.resolve().is_relative_to(user_dir):
                raise OpenCodeUnavailable("Espace utilisateur refusé.")
            os.chmod(directory, 0o700)
        return parsed_id, home, output

    async def close(self) -> None:
        processes = [item[0] for item in self.processes.values()]
        self.processes.clear()
        for process in processes:
            self._stop(process)

    async def close_user(self, user_id: str) -> None:
        item = self.processes.pop(user_id, None)
        if item:
            self._stop(item[0])

    @staticmethod
    def _stop(process: subprocess.Popen[bytes]) -> None:
        if process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def available_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def build_opencode_environment(
    *,
    home: Path,
    output: Path,
    output_root: Path,
    password: str,
    bank: str,
    llm_url: str,
    llm_key: str,
) -> dict[str, str]:
    environment = {
        name: os.environ[name]
        for name in ("PATH", "LANG", "LC_ALL", "TZ", "TMPDIR", "NODE_EXTRA_CA_CERTS")
        if os.environ.get(name)
    }
    environment.update(
        {
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "XDG_STATE_HOME": str(home / ".local" / "state"),
            "XDG_CACHE_HOME": str(home / ".cache"),
            "LITELLM_URL": llm_url,
            "LITELLM_KEY": llm_key,
            "OPENCODE_SERVER_PASSWORD": password,
            "AURA_SORTIE_DIR": str(output),
            "AURA_SORTIE_ROOT": str(output_root),
            "AURA_HINDSIGHT_BANK": bank,
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
        }
    )
    return environment


def create_app(
    settings: Settings | None = None,
    *,
    store: AuthStore | None = None,
    opencode_manager: OpenCodeManager | None = None,
    mailer=send_verification_email,
) -> FastAPI:
    settings = settings or Settings.from_env(ROOT)
    if settings.dev_verification and settings.bind_host not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("Le lien de vérification local exige une écoute sur localhost.")
    auth_store = store or AuthStore(settings.database)
    seed_configured_accounts(settings, auth_store)
    manager = opencode_manager or OpenCodeManager(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        await manager.close()

    app = FastAPI(title="AURA", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.auth_store = auth_store
    app.state.opencode_manager = manager
    app.state.settings = settings

    @app.get("/health")
    def health():
        return {"status": "ok"}

    def check_same_origin(request: Request) -> None:
        origin = request.headers.get("origin", "").rstrip("/")
        if (
            request.headers.get("x-aura-request") != "1"
            or not origin
            or origin not in settings.allowed_origins
        ):
            raise HTTPException(status_code=403, detail="Requête refusée.")

    def current_user(request: Request):
        token = request.cookies.get(SESSION_COOKIE)
        user = auth_store.user_for_session(token) if token else None
        if user is None:
            raise HTTPException(status_code=401, detail="Connectez-vous pour continuer.")
        return user

    def rate_limit(request: Request, action: str, limit: int, window: int) -> None:
        address = request.client.host if request.client else "unknown"
        key = f"{action}:{digest(address)}"
        if not auth_store.take_rate_limit(key, limit, window):
            raise HTTPException(status_code=429, detail="Trop de tentatives. Réessayez plus tard.")

    def verification_link(token: str) -> str:
        return f"{settings.web_origin}/verify?token={token}"

    def deliver_verification(email: str, token: str, request: Request) -> str | None:
        link = verification_link(token)
        if settings.dev_verification:
            client_host = request.client.host if request.client else ""
            if client_host not in {"127.0.0.1", "::1", "localhost", "testclient"}:
                raise HTTPException(
                    status_code=403,
                    detail="La vérification locale n’est accessible que depuis cette machine.",
                )
            return link
        try:
            mailer(settings, email, link)
        except (OSError, RuntimeError, smtplib.SMTPException) as error:
            raise HTTPException(
                status_code=503,
                detail="Envoi de l’e-mail impossible. Vérifiez la configuration SMTP et réessayez.",
            ) from error
        return None

    @app.get("/auth/me")
    def get_current_user(user=Depends(current_user)):
        return {"user": public_user(user)}

    @app.post("/auth/register", status_code=202)
    def register(credentials: Credentials, request: Request):
        check_same_origin(request)
        rate_limit(request, "register", 8, 3600)
        try:
            email, password = validate_credentials(credentials.email, credentials.password)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        user_id = auth_store.create_user(email, PASSWORD_HASHER.hash(password))
        if user_id is None:
            return {"message": "Si l’adresse peut être utilisée, un lien de vérification a été envoyé."}
        token = auth_store.issue_verification(user_id)
        dev_link = deliver_verification(email, token, request)
        return {
            "message": "Vérifiez votre adresse e-mail pour activer votre compte.",
            **({"devVerificationUrl": dev_link} if dev_link else {}),
        }

    @app.post("/auth/verification", status_code=202)
    def resend_verification(payload: EmailAddress, request: Request):
        check_same_origin(request)
        rate_limit(request, "verification", 5, 3600)
        try:
            email = validate_email(payload.email)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        user = auth_store.get_user_by_email(email)
        dev_link = None
        if user is not None and user["email_verified_at"] is None:
            token = auth_store.issue_verification(user["id"])
            dev_link = deliver_verification(email, token, request)
        return {
            "message": "Si un compte non vérifié correspond à cette adresse, un e-mail a été envoyé.",
            **({"devVerificationUrl": dev_link} if dev_link else {}),
        }

    @app.post("/auth/verify")
    def verify_email(payload: VerificationRequest, request: Request):
        check_same_origin(request)
        if not auth_store.verify_email(payload.token):
            raise HTTPException(status_code=400, detail="Le lien est invalide ou a expiré.")
        return {"message": "Adresse vérifiée. Vous pouvez vous connecter."}

    @app.post("/auth/login")
    def login(credentials: Credentials, request: Request, response: Response):
        check_same_origin(request)
        rate_limit(request, "login", 10, 900)
        try:
            email, password = validate_credentials(credentials.email, credentials.password)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        user = auth_store.get_user_by_email(email)
        password_hash = user["password_hash"] if user else _DUMMY_PASSWORD_HASH
        try:
            password_valid = PASSWORD_HASHER.verify(password_hash, password)
        except (argon2_errors.VerifyMismatchError, argon2_errors.VerificationError):
            password_valid = False
        if not user or not password_valid:
            raise HTTPException(status_code=401, detail="Adresse e-mail ou mot de passe incorrect.")
        if user["email_verified_at"] is None:
            raise HTTPException(
                status_code=403,
                detail="Vérifiez votre adresse e-mail avant de vous connecter.",
            )
        token = auth_store.create_session(user["id"])
        response.set_cookie(
            SESSION_COOKIE,
            token,
            max_age=int(SESSION_LIFETIME.total_seconds()),
            httponly=True,
            secure=settings.cookie_secure,
            samesite="lax",
            path="/",
        )
        return {"user": public_user(user)}

    @app.post("/auth/logout", status_code=204)
    async def logout(request: Request, user=Depends(current_user)):
        check_same_origin(request)
        token = request.cookies.get(SESSION_COOKIE)
        if token:
            auth_store.delete_session(token)
        await manager.close_user(user["id"])
        response = Response(status_code=204)
        response.delete_cookie(
            SESSION_COOKIE,
            path="/",
            httponly=True,
            secure=settings.cookie_secure,
            samesite="lax",
        )
        return response

    @app.api_route(
        "/api/{path:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        include_in_schema=False,
    )
    async def proxy_opencode(path: str, request: Request, user=Depends(current_user)):
        if request.method != "GET":
            check_same_origin(request)
        body = await request.body()
        if len(body) > 2_000_000:
            raise HTTPException(status_code=413, detail="Requête trop volumineuse.")
        try:
            port, password = await manager.get(user["id"])
        except OpenCodeUnavailable as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        authorization = "Basic " + base64.b64encode(
            f"opencode:{password}".encode("utf-8")
        ).decode("ascii")
        headers = {
            key: value
            for key, value in request.headers.items()
            if key.lower() in {"accept", "content-type", "if-none-match"}
        }
        headers["Authorization"] = authorization
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(210, connect=10),
                trust_env=False,
            ) as client:
                upstream = await client.request(
                    request.method,
                    f"http://127.0.0.1:{port}/api/{path}",
                    params=request.query_params,
                    content=body,
                    headers=headers,
                )
        except httpx.HTTPError as error:
            raise HTTPException(status_code=502, detail="OpenCode n’a pas répondu.") from error
        response_headers = {
            key: value
            for key, value in upstream.headers.items()
            if key.lower()
            not in {"connection", "keep-alive", "transfer-encoding", "content-encoding", "content-length", "set-cookie"}
        }
        return Response(
            content=upstream.content,
            status_code=upstream.status_code,
            headers=response_headers,
        )

    frontend_dist = ROOT / "frontend" / "dist"
    if (frontend_dist / "index.html").is_file():
        app.mount("/", SpaStaticFiles(directory=frontend_dist, html=True), name="frontend")

    return app


def seed_configured_accounts(settings: Settings, store: AuthStore) -> None:
    configured = (
        settings.seed_admin_email,
        settings.seed_admin_password,
        settings.seed_user_email,
        settings.seed_user_password,
    )
    if not any(configured):
        return
    if not all(configured):
        raise RuntimeError(
            "Pour seed les comptes, renseignez les quatre variables "
            "AURA_SEED_ADMIN_EMAIL/PASSWORD et AURA_SEED_USER_EMAIL/PASSWORD."
        )
    try:
        store.seed_accounts(
            [
                (settings.seed_admin_email, settings.seed_admin_password, "admin"),
                (settings.seed_user_email, settings.seed_user_password, "user"),
            ]
        )
    except ValueError as error:
        raise RuntimeError(f"Configuration invalide des comptes seed : {error}") from error


def public_user(user) -> dict[str, str]:
    return {"id": user["id"], "email": user["email"], "role": user["role"]}


app = create_app()
