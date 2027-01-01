"""One server-side access policy for HTTP, GraphQL and the incident stream."""

import asyncio
import re
from contextlib import suppress

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse

from app.dependencies import get_session_factory
from app.identity import ROLES, audit, cookie_name, digest, identity


def recovery_allowed(path, method):
    if method == "GET":
        return path in {
            "/api/v1/auth/session", "/api/v1/auth/oidc/callback", "/api/v1/incidents",
            "/api/v1/copilot/status",
        } or bool(re.fullmatch(r"/api/v1/investigations/[a-fA-F0-9-]{36}", path))
    return method == "POST" and path in {
        "/api/v1/auth/oidc/start", "/api/v1/auth/logout", "/api/v1/auth/revoke",
        "/api/v1/copilot/ask",
    }


def access_level(path, method):
    if path in {"/graphql", "/graphql/", "/ws/incidents", "/api/v1/ws/incidents"}:
        return "viewer"  # GraphQL checks each mutation independently.
    if not path.startswith("/api/v1/"):
        return "admin"
    route = path[len("/api/v1/") :].rstrip("/")
    if route in {
        "auth/session",
        "auth/logout",
        "auth/password",
        "auth/mfa/setup",
        "auth/mfa/confirm",
        "auth/mfa/disable",
        "auth/revoke",
    }:
        return "viewer"
    if method in {"GET", "HEAD"}:
        if route.startswith(("auth/", "runbook/governance/")):
            return "admin"
        if route in {
            "services",
            "services/graph",
            "incidents",
            "deployments",
            "copilot/status",
            "detection/anomalies",
            "detection/metrics/live",
            "kafka/topics",
            "kafka/status",
        }:
            return "viewer"
        if re.fullmatch(r"investigations/[^/]+", route):
            return "viewer"
        if route.startswith(
            ("impact/", "correlation/incidents/", "diagnostics/", "prediction/", "runbook/")
        ):
            return "viewer"
    if method == "POST":
        if route in {
            "copilot/ask",
            "suppression/similar",
            "counterfactual/simulate",
            "chaos/trace-critical-path",
            "diagnostics/otlp/v1/traces",
            "correlation/lagged-cross-correlation",
            "integrations/llm/post-mortem",
        } or re.fullmatch("explain/[^/]+", route):
            return "viewer"
        if route in {
            "correlation/run",
            "suppression/check",
            "telemetry/otel",
            "detection/ingest",
            "services",
            "services/dependencies",
            "deployments",
            "kafka/publish-telemetry",
            "kafka/publish-batch",
            "eval/run-scenarios",
            "eval/stress",
            "eval/benchmark-100-node",
            "integrations/slack/webhook",
        } or re.fullmatch(
            r"investigations/[^/]+/activity|suppression/mark-false-positive/[^/]+|runbook/[^/]+/governance/request-dossier",
            route,
        ):
            return "operator"
    return "admin"


def find_user(key):
    with get_session_factory()() as db:
        return identity(db, key)


def record(actor, action, outcome):
    with get_session_factory()() as db:
        audit(db, actor, action, outcome=outcome)
        db.commit()


async def monitored_socket(app, scope, receive, send, key, actor):
    async def watchdog():
        while True:
            await asyncio.sleep(10)
            try:
                if await run_in_threadpool(find_user, key) != actor:
                    return
            except SQLAlchemyError:
                return

    listener = asyncio.create_task(app(scope, receive, send))
    monitor = asyncio.create_task(watchdog())
    try:
        finished, _ = await asyncio.wait((listener, monitor), return_when=asyncio.FIRST_COMPLETED)
        if listener in finished:
            return await listener
        with suppress(RuntimeError, OSError):
            await send({"type": "websocket.close", "code": 1008})
    finally:
        listener.cancel()
        monitor.cancel()
        await asyncio.gather(listener, monitor, return_exceptions=True)


async def enforce(app, settings, scope, receive, send, legacy):
    ws = scope["type"] == "websocket"
    conn = HTTPConnection(scope)
    path, method = scope["path"], scope.get("method", "WS")
    read = method in ("GET", "HEAD")
    headers = conn.headers
    origin = headers.get("origin")
    trusted = settings.PUBLIC_ORIGIN
    local = {
        "http://127.0.0.1:8001",
        "http://localhost:8001",
        "http://127.0.0.1:5197",
        "http://localhost:5197",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    }
    origins = {trusted} if settings.protected else local

    async def deny(status, detail="Access denied"):
        if ws:
            return await send({"type": "websocket.close", "code": 1008})
        return await JSONResponse({"detail": detail}, status_code=status)(scope, receive, send)

    if read and (path in {"/health", "/ready", "/ready/west", "/demo", "/demo/"} or path.startswith("/assets/")):
        return await app(scope, receive, send)
    if settings.RECOVERY_ONLY and not recovery_allowed(path, method):
        return await deny(403, "Recovery workspace is read-only")
    if not settings.protected and headers.get("host") not in {
        "127.0.0.1:8001",
        "localhost:8001",
        "testserver",
    }:
        return await deny(403)
    if origin is not None and origin not in origins:
        return await deny(403)
    if not read and not origin and not legacy:
        return await deny(403, "A trusted Origin header is required")
    if not read and not ws and not legacy and headers.get("sec-fetch-site") == "cross-site":
        return await deny(403)
    if (path.startswith("/api/v1/auth/") or path == "/api/v1/copilot/ask") and not read:
        length = headers.get("content-length", "0")
        if (
            headers.get("transfer-encoding")
            or not length.isdecimal()
            or len(length) > 6
            or int(length) > 8192
        ):
            return await deny(413, "Request too large")
    if settings.AUTH_MODE != "password" and (
        (method == "GET" and path == "/api/v1/auth/oidc/callback")
        or (method == "POST" and path == "/api/v1/auth/oidc/start")
    ):
        return await app(scope, receive, send)
    if method == "POST" and path == "/api/v1/auth/login":
        return await app(scope, receive, send)

    raw = conn.cookies.get(cookie_name(settings))
    key = digest(raw) if raw else None
    try:
        actor = await run_in_threadpool(find_user, key) if key else None
    except SQLAlchemyError:
        return await deny(503, "Session store unavailable")
    if legacy and not path.startswith("/api/v1/auth/"):
        actor = {"username": "legacy-operator", "role": "admin"}
        key = None
    state = scope.setdefault("state", {})
    state["user"] = actor
    if read and path == "/api/v1/auth/session":
        return await app(scope, receive, send)
    if not actor:
        return await deny(401, "Sign in required")
    required = access_level(path, method)
    if ROLES[actor["role"]] < ROLES[required]:
        await run_in_threadpool(record, actor["username"], method + " " + path, "denied")
        return await deny(403, "Requires " + required + " access")
    state["authenticated_operator"] = True
    if ws and key:
        return await monitored_socket(app, scope, receive, send, key, actor)
    if not read and not ws and not path.startswith("/api/v1/auth/"):
        await run_in_threadpool(record, actor["username"], method + " " + path, "requested")
    return await app(scope, receive, send)
