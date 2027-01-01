from unittest.mock import Mock
from starlette.datastructures import QueryParams
import httpx
import pytest
from app import federation as oidc
from app.config import Settings
from app.identity import digest, identity
from app.runtime import validate_release


def config(**changes):
    values = dict(ENVIRONMENT="production", MULTI_USER=True, AUTH_MODE="hybrid",
                  DEBUG=False, HARDEN_LOGIN=True, REQUIRE_AUTH_FOR_MUTATIONS=True,
                  SECRET_KEY="s"*48, PUBLIC_ORIGIN="https://app.example",
                  DATABASE_URL="postgresql://app@db.invalid/db?sslmode=verify-full",
                  OIDC_ISSUER="https://one.example", OIDC_CLIENT_ID="app",
                  OIDC_CLIENT_SECRET="c"*48, OIDC_BACKUP_ISSUER="https://two.example",
                  OIDC_BACKUP_SECRET="d"*48, OIDC_BACKUP_SUBJECT="a"*32,
                  OIDC_VIEWER_SUBJECT="b"*32)
    return Settings(_env_file=None, **{**values, **changes})


@pytest.mark.parametrize("bad", [
    {"OIDC_BACKUP_ISSUER": "https://one.example"},
    {"OIDC_BACKUP_ISSUER": "https://bad.example/path"},
    {"OIDC_BACKUP_SECRET": "c"*48},
    {"OIDC_VIEWER_SUBJECT": ""},
    {"HARDEN_LOGIN": False},
])
def test_separate_issuer(bad):
    validate_release(config())
    with pytest.raises(RuntimeError):
        validate_release(config(**bad))


def test_discovery_outage_only(monkeypatch):
    lookup = Mock(side_effect=[httpx.ConnectTimeout("offline"), {"issuer":"https://two.example"}])
    monkeypatch.setattr(oidc, "metadata", lookup)
    assert oidc.discover(None,config(),False) == ({"issuer":"https://two.example"},True)
    assert lookup.call_args.args[1].OIDC_CLIENT_SECRET == "d"*48
    lookup.reset_mock()
    lookup.side_effect = ValueError("invalid metadata")
    with pytest.raises(ValueError):
        oidc.discover(None,config(),False)
    assert lookup.call_count == 1


def test_issuer_binding_and_subject():
    settings = config()
    issuer = oidc.provider(settings,True)
    assert not oidc.valid_issuer(QueryParams(),issuer,True)
    assert not oidc.valid_issuer(QueryParams(iss=settings.OIDC_ISSUER),issuer,True)
    assert not oidc.valid_issuer(QueryParams("iss=x&iss=y"),issuer,True)
    assert oidc.valid_issuer(QueryParams(iss=issuer.OIDC_ISSUER),issuer,True)
    assert oidc.mapped_subject(settings,"a"*32,True)=="b"*32
    with pytest.raises(ValueError):
        oidc.mapped_subject(settings,"unregistered",True)


def test_recovery_session_cannot_be_promoted(monkeypatch):
    monkeypatch.setattr("app.identity.get_settings", config)
    db = Mock()
    row = {"username":"viewer", "role":"viewer", "auth_method":"sso"}
    db.execute.return_value.mappings.return_value.first.return_value = row
    key = digest("west-session.test")
    assert len(key)==64 and identity(db,key)==row
    row["role"]="admin"
    assert identity(db,key) is None


@pytest.mark.asyncio
async def test_anonymous_root_stays_private_with_restrictive_csp():
    from app.runtime import OperatorGate
    from starlette.datastructures import Headers

    sent = []
    async def send(message):
        sent.append(message)

    async def app(*args):
        pytest.fail("anonymous root should be intercepted")

    scope = dict(type="http", method="GET", path="/", headers=[], query_string=b"")
    await OperatorGate(app, config())(scope, None, send)
    assert sent[0]["status"] == 401
    policy = Headers(raw=sent[0]["headers"])["content-security-policy"]
    assert "default-src 'none'" in policy and "frame-ancestors 'none'" in policy


@pytest.mark.parametrize("host, origin, path, allowed", [
    ("https://aiops-operations-west.onrender.com", "https://aiops-recovery-012-e5e1a3.web.app", "/ready", True),
    ("https://aiops-investigation.onrender.com", "https://aiops-recovery-012-e5e1a3.web.app", "/ready", True),
    ("https://aiops-recovery-room.onrender.com", "https://aiops-recovery-012-e5e1a3.web.app", "/ready", True),
    ("https://aiops-operations-west.onrender.com", "https://aiops-recovery-012-e5e1a3.web.app", "/health", False),
    ("https://aiops-recovery-room.onrender.com", "https://aiops-recovery-012-e5e1a3.web.app", "/ready/west", False),
    ("https://aiops-investigation.onrender.com", "https://unrelated.web.app", "/ready", False),
    ("https://aiops-operations-west.onrender.com", "https://kartik-012.github.io", "/ready", True),
    ("https://aiops-investigation.onrender.com", "https://kartik-012.github.io", "/ready", True),
    ("https://aiops-recovery-room.onrender.com", "https://kartik-012.github.io", "/ready", True),
    ("https://app.example", "https://kartik-012.github.io", "/ready", False),
    ("https://aiops-operations-west.onrender.com", "https://other.github.io", "/ready", False),
    ("https://aiops-operations-west.onrender.com", "https://kartik-012.github.io", "/health", False),
    ("https://aiops-recovery-room.onrender.com", "https://kartik-012.github.io", "/ready/west", False),
    ("https://aiops-recovery-room.onrender.com", "https://router.example", "/ready/west", True),
])
def test_readiness_sharing(host, origin, path, allowed):
    from starlette.responses import JSONResponse
    from starlette.testclient import TestClient
    from app.runtime import OperatorGate

    async def endpoint(scope, receive, send):
        await JSONResponse({"ready": True})(scope, receive, send)

    from starlette.middleware.cors import CORSMiddleware
    cors = CORSMiddleware(endpoint, allow_origins=[host], allow_credentials=True)
    app = OperatorGate(cors, config(PUBLIC_ORIGIN=host, ROUTER_ORIGIN="https://router.example"))
    response = TestClient(app, base_url=host).get(path, headers={"Origin": origin})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == (origin if allowed else None)
    if path in ("/ready", "/ready/west"):
        assert "access-control-allow-credentials" not in response.headers
