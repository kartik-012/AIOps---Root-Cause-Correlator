"""Workspace deployment controls shared by HTTP and WebSocket routes."""

import asyncio
import base64
import binascii
import hmac
import re
from urllib.parse import urlsplit

from sqlalchemy import text
from sqlalchemy.engine import make_url
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.dependencies import get_session_factory
from app.config import get_settings
from app.security import MutationRateLimiter

HEAD = "cc712e0e621f"


def validate_release(settings):
    if settings.WRITER_URL or settings.MIRROR_URL or settings.WITNESS_URL or settings.REJOIN_URL:
        from app.services.writer import validate
        validate(settings)
    if settings.ARCHIVE_URL:
        from app.services.continuity import validate_target
        if not settings.protected or not settings.MULTI_USER or settings.RECOVERY_ONLY:
            raise RuntimeError("Only the protected primary may publish snapshots")
        validate_target(settings.DATABASE_URL, settings.ARCHIVE_URL)
    if settings.ARCHIVE_VIEW and not settings.RECOVERY_ONLY:
        raise RuntimeError("Archive view requires the read-only profile")
    if settings.ROUTER_ORIGIN and not re.fullmatch(r"https://[a-z0-9.-]+", settings.ROUTER_ORIGIN):
        raise RuntimeError("Invalid health check origin")
    if settings.RECOVERY_ONLY and not (
        settings.protected and settings.MULTI_USER and settings.AUTH_MODE == "sso"
        and not settings.KAFKA_ENABLED and not settings.SEED_TRAINING_DATA
        and not settings.REPLICA_MODE and not settings.ALLOW_CHAOS and not settings.LEGACY_OPERATOR
        and make_url(settings.DATABASE_URL).username == "aiops_recovery"
        and settings.OIDC_CLIENT_ID == "aiops-recovery"
    ):
        raise RuntimeError("Recovery requires isolated SSO, a restricted database login and no producers")
    if settings.RECOVERY_ORIGIN and not re.fullmatch(r"https://[a-z0-9.-]+", settings.RECOVERY_ORIGIN):
        raise RuntimeError("Invalid recovery origin")
    if settings.GENERATION_URL and not re.fullmatch(r"https://[a-z0-9.-]+", settings.GENERATION_URL):
        raise RuntimeError("Generation requires an HTTPS origin")
    if settings.REPLICA_MODE and (not settings.protected or not settings.MULTI_USER or settings.LEGACY_OPERATOR):
        raise RuntimeError("Replicas require a protected multi-user release without legacy access")
    if settings.MFA_ENCRYPTION_KEY:
        from cryptography.fernet import Fernet

        Fernet(settings.MFA_ENCRYPTION_KEY)
    if settings.WEST_ORIGIN and not re.fullmatch(r"https://[a-z0-9.-]+", settings.WEST_ORIGIN):
        raise RuntimeError("Invalid secondary workspace")
    if any((settings.OIDC_BACKUP_ISSUER, settings.OIDC_BACKUP_SECRET,
            settings.OIDC_BACKUP_SUBJECT, settings.OIDC_VIEWER_SUBJECT)):
        if (settings.AUTH_MODE == "password" or not (settings.HARDEN_LOGIN or settings.RECOVERY_ONLY)
                or not re.fullmatch(r"https://[a-z0-9.-]+", settings.OIDC_BACKUP_ISSUER)
                or settings.OIDC_BACKUP_ISSUER == settings.OIDC_ISSUER.rstrip("/")
                or len(settings.OIDC_BACKUP_SECRET) < 40
                or settings.OIDC_BACKUP_SECRET == settings.OIDC_CLIENT_SECRET
                or not all(re.fullmatch(r"[a-zA-Z0-9_-]{24,128}", value) for value in
                           (settings.OIDC_BACKUP_SUBJECT, settings.OIDC_VIEWER_SUBJECT))):
            raise RuntimeError("Backup SSO needs separate credentials and a pinned viewer binding")
    if settings.AUTH_MODE != "password":
        issuer = urlsplit(settings.OIDC_ISSUER)
        if settings.OIDC_END_SESSION:
            end = urlsplit(settings.OIDC_END_SESSION)
            if end.scheme != 'https' or end.netloc != issuer.netloc or end.fragment or end.query:
                raise RuntimeError("Sign-out endpoint must use the issuer origin")
        if (
            settings.OIDC_MFA_ACR != settings.OIDC_MFA_ACR.strip()
            or not settings.protected
            or not settings.MULTI_USER
            or settings.LEGACY_OPERATOR
            or issuer.scheme != "https"
            or not issuer.hostname
            or issuer.username is not None
            or issuer.query
            or issuer.fragment
            or not settings.OIDC_CLIENT_ID.strip()
            or not settings.OIDC_CLIENT_SECRET.strip()
            or len(settings.OIDC_ISSUER) > 500
        ):
            raise RuntimeError(
                "SSO needs a protected workspace, HTTPS issuer, client credentials and no legacy login"
            )
    if settings.DATABASE_STANDBY_HOST:
        url = make_url(settings.DATABASE_URL)
        hosts = (url.host, settings.DATABASE_STANDBY_HOST)
        if (
            not settings.protected
            or url.drivername not in ("postgresql", "postgresql+psycopg2")
            or any(not h or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}", h) for h in hosts)
            or hosts[0].lower().rstrip(".") == hosts[1].lower().rstrip(".")
            or {"host", "hostaddr", "port", "service"}.intersection(url.query)
            or url.query.get("target_session_attrs", "read-write") != "read-write"
        ):
            raise RuntimeError("Use distinct primary and standby DNS hosts in a protected PostgreSQL release")
    if not settings.protected:
        return
    origin = urlsplit(settings.PUBLIC_ORIGIN or "")
    if (
        origin.scheme != "https"
        or not origin.hostname
        or origin.username is not None
        or origin.password
        or any(ch.isspace() for ch in settings.PUBLIC_ORIGIN)
        or origin.path
        or origin.query
        or origin.fragment
    ):
        raise RuntimeError("PUBLIC_ORIGIN must be a single HTTPS origin without a trailing slash")
    token = settings.API_AUTH_TOKEN or ""
    if settings.DEBUG or not settings.REQUIRE_AUTH_FOR_MUTATIONS:
        raise RuntimeError("Disable DEBUG and enable REQUIRE_AUTH_FOR_MUTATIONS")
    legacy = not settings.MULTI_USER or settings.LEGACY_OPERATOR
    if len(settings.SECRET_KEY.strip()) < 32 or (
        legacy and (len(token.strip()) < 32 or token == settings.SECRET_KEY or not token.isascii())
    ):
        raise RuntimeError("Use distinct, randomly generated operator and signing secrets")
    db = make_url(settings.DATABASE_URL)
    if (
        db.get_backend_name() != "postgresql"
        or db.password == "aiops_secret"
        or db.query.get("sslmode") != "verify-full"
    ):
        raise RuntimeError("Configure a PostgreSQL URL with sslmode=verify-full")
    if settings.COPILOT_PROVIDER in ("openai", "groq") and (
        not settings.LLM_API_KEY or settings.LLM_PROVIDER != settings.COPILOT_PROVIDER
    ):
        raise RuntimeError("Set a key and matching LLM_PROVIDER for the selected cloud copilot")


def database_status():
    try:
        with get_session_factory()() as session:
            dialect = session.get_bind().dialect.name
            session.execute(text("SELECT 1 FROM incidents LIMIT 1"))
            if dialect == "postgresql":
                if get_settings().RECOVERY_ONLY and not session.scalar(text("""
                    SELECT current_user='aiops_recovery' AND current_schema()='recovery'
                       AND NOT has_table_privilege(current_user,'public.incidents','UPDATE')
                       AND NOT has_table_privilege(current_user,'public.workspace_users','SELECT')
                       AND NOT has_table_privilege(current_user,'public.workspace_sessions','SELECT')
                """)):
                    return {"ready": False, "database": "unsafe recovery permissions"}
                if get_settings().ARCHIVE_VIEW and not session.scalar(text("""
                    SELECT EXISTS (SELECT 1 FROM recovery.snapshot WHERE singleton
                        AND captured_at BETWEEN now() - interval '24 hours' AND now()+interval '1 minute')
                """)):
                    return {"ready": False, "database": "expired snapshot"}
                writable = session.scalar(text(
                    "SELECT NOT pg_is_in_recovery() AND current_setting('transaction_read_only') = 'off'"
                ))
                revision = session.scalar(text("SELECT version_num FROM alembic_version"))
                vector = session.scalar(
                    text("SELECT extversion FROM pg_extension WHERE extname='vector'")
                )
                index = session.scalar(
                    text("SELECT to_regclass('public.idx_incidents_signature_hnsw') IS NOT NULL")
                )
                return {
                    "ready": bool(writable and revision == HEAD and vector and index),
                    "writable": bool(writable),
                    "writer": getattr(getattr(get_session_factory(), "writer", None), "active", "direct"),
                    "database": dialect,
                    "pgvector": vector,
                    "migration": revision,
                    "hnsw": bool(index),
                }
            return {"ready": True, "database": dialect}
    except Exception:
        return {"ready": False, "database": "unavailable"}


def authenticated(headers, token):
    if not token:
        return False
    authorization = headers.get("authorization", "")
    scheme, _, value = authorization.partition(" ")
    key = headers.get("x-api-key", "")
    if scheme.lower() == "basic":
        try:
            user, _, key = base64.b64decode(value, validate=True).decode().partition(":")
            if user != "operator":
                return False
        except (binascii.Error, UnicodeError, ValueError):
            return False
    elif scheme.lower() == "bearer":
        key = value
    return hmac.compare_digest(key.encode(), token.encode())


class OperatorGate:
    """Same-origin single-team installation behind an HTTPS reverse proxy."""

    def __init__(self, app, settings):
        self.app = app
        self.settings = settings
        self.failures = MutationRateLimiter(20, 60)
        # Keep capacity for health checks and socket revalidation in the ten-connection pool.
        self.requests = asyncio.Semaphore(8)
        self.pending = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket") or not (
            self.settings.protected or self.settings.MULTI_USER
        ):
            return await self.app(scope, receive, send)
        if self.settings.MULTI_USER:
            from app.access import enforce

            headers = Headers(scope=scope)
            use_legacy = self.settings.LEGACY_OPERATOR and authenticated(
                headers, self.settings.API_AUTH_TOKEN
            )
            if headers.get("authorization", "").lower().startswith("basic ") and not headers.get(
                "origin"
            ):
                if scope.get("method") not in ("GET", "HEAD"):
                    use_legacy = False

            async def harden(message):
                if message["type"] == "http.response.start":
                    out = MutableHeaders(scope=message)
                    out["Cache-Control"] = "no-store"
                    out["Referrer-Policy"] = "no-referrer"
                    out["X-Content-Type-Options"] = "nosniff"
                    out["X-Frame-Options"] = "DENY"
                    out["Cross-Origin-Resource-Policy"] = "same-origin"
                    origin = headers.get("origin")
                    router = (scope["path"] in ("/ready", "/ready/west")
                              and self.settings.ROUTER_ORIGIN and origin == self.settings.ROUTER_ORIGIN)
                    samples = (
                        scope["path"] == "/ready" and scope.get("method") == "GET"
                        and origin in {
                            "https://kartik-012.github.io",
                            "https://aiops-recovery-012-e5e1a3.web.app",
                        }
                        and self.settings.PUBLIC_ORIGIN in {
                            "https://aiops-investigation.onrender.com",
                            "https://aiops-operations-west.onrender.com",
                            "https://aiops-recovery-room.onrender.com",
                        }
                    )
                    if scope["path"] in ("/ready", "/ready/west") and origin != self.settings.PUBLIC_ORIGIN:
                        # The inner CORS middleware adds this even for unlisted origins.
                        if "Access-Control-Allow-Credentials" in out:
                            del out["Access-Control-Allow-Credentials"]
                    if router or samples:
                        out["Access-Control-Allow-Origin"] = origin
                        out["Vary"] = "Origin"
                    out["Cross-Origin-Opener-Policy"] = "same-origin"
                    out["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
                    policy = (
                        "frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'"
                    )
                    if scope["path"] in ("/demo", "/demo/"):
                        socket = (
                            self.settings.PUBLIC_ORIGIN.replace("https://", "wss://")
                            if self.settings.protected
                            else "ws://127.0.0.1:8001 ws://localhost:8001"
                        )
                        policy += (
                            "; default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                            "img-src 'self' data: blob:; font-src 'self' data:; worker-src 'self' blob:; "
                            "connect-src 'self' " + socket
                        )
                    elif scope["path"] == "/" or message["status"] >= 400:
                        # JSON and denial responses need no executable resources.
                        policy += "; default-src 'none'; script-src 'none'"
                    out["Content-Security-Policy"] = policy
                    if self.settings.protected:
                        out["Strict-Transport-Security"] = "max-age=31536000"
                await send(message)

            path = scope["path"]
            if (
                scope["type"] == "websocket"
                or path in {"/health", "/ready", "/demo", "/demo/"}
                or path.startswith("/assets/")
            ):
                return await enforce(self.app, self.settings, scope, receive, harden, use_legacy)

            async def unavailable():
                return await JSONResponse(
                    {"detail": "Busy, retry shortly."}, status_code=503, headers={"Retry-After": "2"}
                )(scope, receive, harden)

            if self.pending >= 256:
                return await unavailable()
            self.pending += 1
            try:
                await asyncio.wait_for(self.requests.acquire(), timeout=8)
            except TimeoutError:
                return await unavailable()
            finally:
                self.pending -= 1
            try:
                return await enforce(self.app, self.settings, scope, receive, harden, use_legacy)
            finally:
                self.requests.release()
        ws = scope["type"] == "websocket"
        headers = Headers(scope=scope)
        origin = headers.get("origin")
        trusted = self.settings.PUBLIC_ORIGIN
        public = not ws and scope["path"] in ("/health", "/ready") and scope["method"] == "GET"
        unsafe = ws or scope.get("method") not in ("GET", "HEAD", "OPTIONS")
        basic = headers.get("authorization", "").lower().startswith("basic ")
        denied = (origin is not None and origin != trusted) or (unsafe and basic and not origin)
        if not public and (denied or not authenticated(headers, self.settings.API_AUTH_TOKEN)):
            if ws:
                return await send({"type": "websocket.close", "code": 1008})
            status = 403 if denied else 401
            try:
                self.failures.check_or_raise((scope.get("client") or ("unknown",))[0])
            except HTTPException:
                status = 429
            response = JSONResponse(
                {"detail": "Access denied"},
                status_code=status,
                headers={"WWW-Authenticate": 'Basic realm="AIOps"'} if status == 401 else {},
            )
            return await response(scope, receive, send)
        scope.setdefault("state", {})["authenticated_operator"] = not public

        async def secure(message):
            if message["type"] == "http.response.start":
                response_headers = MutableHeaders(scope=message)
                response_headers["Cache-Control"] = "no-store"
                response_headers["Referrer-Policy"] = "no-referrer"
                response_headers["X-Content-Type-Options"] = "nosniff"
                response_headers["X-Frame-Options"] = "DENY"
                response_headers["Strict-Transport-Security"] = "max-age=31536000"
                response_headers["Content-Security-Policy"] = (
                    "frame-ancestors 'none'; object-src 'none'; base-uri 'self'"
                )
            await send(message)

        await self.app(scope, receive, secure)


def mount_ui(app, dist):
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    if not (dist / "index.html").is_file():
        raise RuntimeError("React bundle missing. Run npm run build from aiops-frontend.")
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="workspace-assets")

    @app.get("/demo/", include_in_schema=False)
    @app.get("/demo", include_in_schema=False)
    def workspace():
        return FileResponse(
            dist / "index.html", headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
        )
