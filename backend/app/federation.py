"""OIDC authorization code flow. The IdP authenticates, the workspace assigns roles."""

import base64
import hashlib
import hmac
import logging
import secrets
from urllib.parse import urlencode, urlsplit

import httpx
import jwt
from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import text
from starlette.responses import RedirectResponse

from app.config import get_settings
from app.dependencies import DBSession
from app.identity import audit, digest, issue_session
from app.security import MutationRateLimiter

router = APIRouter(prefix="/auth/oidc")
FLOW = "__Host-aiops-flow"
CALLBACK = "/api/v1/auth/oidc/callback"
starts = MutationRateLimiter(30, 60)


def challenge(verifier):
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")


def metadata(client, settings):
    issuer = settings.OIDC_ISSUER
    doc = client.get(issuer.rstrip("/") + "/.well-known/openid-configuration").raise_for_status().json()
    if doc["issuer"] != issuer:
        raise ValueError("Unexpected issuer")
    for key in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
        url = urlsplit(doc[key])
        if (
            url.scheme != "https"
            or not url.hostname
            or (settings.HARDEN_LOGIN or settings.RECOVERY_ONLY) and url.netloc != urlsplit(issuer).netloc
            or url.username is not None
            or url.fragment
            or url.query
        ):
            raise ValueError("Expected HTTPS provider endpoint")
    return doc


def subject(token, keys, nonce, settings):
    header = jwt.get_unverified_header(token)
    kid = header.get("kid")
    if not isinstance(kid, str) or not kid or header.get("alg") != "RS256":
        raise ValueError("Expected RS256 signing key")
    matches = [
        k
        for k in keys
        if k.get("kid") == kid
        and k.get("kty") == "RSA"
        and k.get("use", "sig") == "sig"
        and k.get("alg", "RS256") == "RS256"
    ]
    if len(matches) != 1:
        raise ValueError("Unknown key")
    key = jwt.PyJWK.from_dict(matches[0]).key
    claims = jwt.decode(
        token,
        key,
        algorithms=["RS256"],
        audience=settings.OIDC_CLIENT_ID,
        issuer=settings.OIDC_ISSUER,
        leeway=15,
        options={"require": ["sub", "iss", "exp", "iat", "aud", "nonce"], "strict_aud": True},
    )
    if not hmac.compare_digest(nonce.encode(), claims["nonce"].encode()) or (
        claims.get("azp", settings.OIDC_CLIENT_ID) != settings.OIDC_CLIENT_ID
    ):
        raise ValueError("Wrong authorization context")
    amr = claims.get("amr")
    if settings.OIDC_MFA_ACR:
        verified = claims.get("acr") == settings.OIDC_MFA_ACR
    else:
        verified = isinstance(amr, list) and "mfa" in amr
    if (
        not verified
        or not 0 < len(claims["sub"]) <= 255
        or not claims["sub"].isascii()
        or not claims["sub"].isprintable()
    ):
        raise ValueError("Missing assurance or subject")
    return claims["sub"]


def client():
    import ssl
    ca = get_settings().OIDC_CA_FILE
    return httpx.Client(timeout=httpx.Timeout(6, read=75 if get_settings().OIDC_ISSUER.endswith('.onrender.com') else 6), follow_redirects=False, trust_env=False,
                        verify=ssl.create_default_context(cafile=ca) if ca else True)


PROVIDER_ERRORS = (
    httpx.HTTPError,
    jwt.PyJWTError,
    ValueError,
    TypeError,
    KeyError,
    AttributeError,
    OverflowError,
)


def provider(settings, backup):
    if not backup:
        return settings
    if not settings.OIDC_BACKUP_ISSUER:
        raise ValueError("Backup sign-in is disabled")
    return settings.model_copy(update={"OIDC_ISSUER": settings.OIDC_BACKUP_ISSUER,
                                      "OIDC_CLIENT_SECRET": settings.OIDC_BACKUP_SECRET})


def discover(http, settings, manual):
    # Only availability errors qualify. Bad metadata or a rejected login never
    # silently switches trust to the other service.
    if not manual:
        try:
            return metadata(http, settings), False
        except httpx.HTTPStatusError as error:
            if error.response.status_code < 500:
                raise
        except httpx.TransportError:
            pass
    return metadata(http, provider(settings, True)), True


def mapped_subject(settings, sub, backup):
    if not backup:
        return sub
    if not hmac.compare_digest(sub, settings.OIDC_BACKUP_SUBJECT):
        raise ValueError("Unmapped recovery identity")
    return settings.OIDC_VIEWER_SUBJECT


def valid_issuer(params, chosen, required):
    values = params.getlist("iss")
    return values == [chosen.OIDC_ISSUER] or (not required and not values)


@router.post("/start")
def start(request: Request, response: Response, db: DBSession):
    settings = get_settings()
    if not settings.protected or settings.AUTH_MODE == "password":
        raise HTTPException(404)
    starts.check_or_raise(request.client.host if request.client else "local")
    try:
        with client() as http:
            doc, backup = discover(http, settings, request.query_params.get("provider") == "backup")
    except PROVIDER_ERRORS:
        raise HTTPException(503, "Organization sign-in is unavailable.") from None
    state, nonce, verifier = [secrets.token_urlsafe(40) for _ in range(3)]
    if backup:
        state = "west." + state
    db.execute(text("DELETE FROM workspace_flows WHERE expires_at<=now()"))
    db.execute(
        text("INSERT INTO workspace_flows VALUES (:d,now()+interval '5 minutes')"),
        dict(d=digest(state + "." + nonce + "." + verifier)),
    )
    db.commit()
    response.set_cookie(
        FLOW, nonce + "." + verifier, max_age=300, path="/", secure=True, httponly=True, samesite="lax"
    )
    params = dict(
        response_type="code",
        scope="openid",
        client_id=settings.OIDC_CLIENT_ID,
        redirect_uri=settings.PUBLIC_ORIGIN + CALLBACK,
        nonce=nonce,
        state=state,
        code_challenge=challenge(verifier),
        code_challenge_method="S256",
    )
    if settings.OIDC_MFA_ACR:
        params["acr_values"] = settings.OIDC_MFA_ACR
    return {"url": doc["authorization_endpoint"] + "?" + urlencode(params)}


def exchange(settings, code, nonce, verifier):
    with client() as http:
        doc = metadata(http, settings)
        data = dict(
            grant_type="authorization_code",
            code=code,
            code_verifier=verifier,
            redirect_uri=settings.PUBLIC_ORIGIN + CALLBACK,
        )
        result = (
            http.post(
                doc["token_endpoint"],
                data=data,
                auth=(settings.OIDC_CLIENT_ID, settings.OIDC_CLIENT_SECRET),
            )
            .raise_for_status()
            .json()
        )
        keys = http.get(doc["jwks_uri"]).raise_for_status().json()
        return subject(result["id_token"], keys["keys"], nonce, settings)


@router.get("/callback")
def callback(request: Request, db: DBSession):
    settings = get_settings()
    if not settings.protected or settings.AUTH_MODE == "password":
        raise HTTPException(404)

    def redirect(target):
        response = RedirectResponse(settings.PUBLIC_ORIGIN + target, status_code=303)
        response.delete_cookie(FLOW, path="/", secure=True, httponly=True, samesite="lax")
        return response

    def reject():
        audit(db, "oidc", "sso.login", outcome="denied")
        db.commit()
        return redirect("/demo?sso=failed")

    params = request.query_params
    binding = request.cookies.get(FLOW, "")
    if binding.count(".") != 1 or len(params.getlist("state")) != 1:
        return redirect("/demo?sso=failed")
    used = db.scalar(
        text("""DELETE FROM workspace_flows WHERE digest=:d
                    AND expires_at>now() RETURNING 1"""),
        dict(d=digest(params["state"] + "." + binding)),
    )
    db.commit()
    if not used:
        return redirect("/demo?sso=failed")
    backup = params["state"].startswith("west.")
    try:
        chosen = provider(settings, backup)
    except ValueError:
        return reject()
    if (
        params.get("error")
        or len(params.getlist("code")) != 1
        or not params["code"]
        or not valid_issuer(params, chosen, bool(settings.OIDC_BACKUP_ISSUER))
    ):
        return reject()
    try:
        sub = exchange(chosen, params["code"], *binding.split("."))
        sub = mapped_subject(settings, sub, backup)
    except PROVIDER_ERRORS as error:
        # Log the category only. Exception messages can include authentication data.
        logging.getLogger(__name__).warning("Provider verification failed (%s)", type(error).__name__)
        return reject()
    user = (
        db.execute(
            text(
                """SELECT username,role,totp_secret IS NOT NULL AS mfa FROM workspace_identities
        JOIN workspace_users USING(username) WHERE issuer=:i AND subject=:s AND active AND local_until IS NULL"""
                + ("" if settings.RECOVERY_ONLY else " FOR SHARE OF workspace_users")
            ),
            dict(i=settings.OIDC_ISSUER, s=sub),
        )
        .mappings()
        .first()
    )
    if (not user or (settings.RECOVERY_ONLY and user["role"] != "viewer")
            or (backup and (user["role"] != "viewer" or user["username"] != "viewer"))):
        logging.getLogger(__name__).warning("No active workspace identity for SSO")
        return reject()
    response = redirect("/demo#investigate")
    issue_session(db, request, response, user["username"], user["role"], "sso", user["mfa"], backup=backup)
    return response
