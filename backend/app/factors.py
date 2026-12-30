"""Opt-in TOTP for password users. Raw keys and backup codes never enter audit logs."""

import base64
import hmac
import json
import secrets
import time
from urllib.parse import quote

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.twofactor.totp import TOTP
from fastapi import APIRouter, HTTPException, Request
from pydantic import Field, SecretStr
from sqlalchemy import text

from app.config import get_settings
from app.dependencies import DBSession
from app.identity import Payload, audit, cookie_name, digest, login_limit, matches, principal
from app.security import MutationRateLimiter

router = APIRouter(prefix="/auth/mfa")
attempts = MutationRateLimiter(8, 300)


class Setup(Payload):
    current: SecretStr = Field(min_length=1, max_length=128)


class Confirmation(Payload):
    setup: SecretStr = Field(max_length=2048)
    code: SecretStr = Field(min_length=6, max_length=6)


class Disable(Setup):
    code: SecretStr = Field(min_length=6, max_length=48)


def cipher():
    key = get_settings().MFA_ENCRYPTION_KEY
    if not key:
        raise HTTPException(503, "Authenticator key unavailable.")
    return Fernet(key)


def time_step(seed, code, last, now):
    totp = TOTP(seed, 6, hashes.SHA1(), 30)
    for step in range(now // 30 - 1, now // 30 + 2):
        if (last is None or step > last) and hmac.compare_digest(
            totp.generate(step * 30), code.encode()
        ):
            return step
    return None


def consume(db, actor, row, code):
    attempts.check_or_raise(actor)
    try:
        seed = cipher().decrypt(row["totp_secret"].encode())
        step = time_step(seed, code, row["last_step"], int(time.time()))
    except InvalidToken:
        step = None
    if step is not None:
        db.execute(
            text("UPDATE workspace_users SET last_step=:s WHERE username=:u"), dict(u=actor, s=step)
        )
        return "totp"
    if db.scalar(
        text("""DELETE FROM workspace_recovery WHERE username=:u AND digest=:d RETURNING 1"""),
        dict(u=actor, d=digest(code.strip())),
    ):
        audit(db, actor, "mfa.recovery_used")
        return "recovery"
    audit(db, actor, "mfa.verify", outcome="denied")
    db.commit()
    raise HTTPException(401, "Invalid or already used code. Try a fresh code.")


def locked_user(db, request, password=None):
    actor = principal(request)
    if get_settings().AUTH_MODE == "sso":
        raise HTTPException(403, "Your organization manages MFA.")
    login_limit.check_or_raise(request.client.host if request.client else "local")
    key = digest(request.cookies.get(cookie_name(get_settings()), ""))
    row = (
        db.execute(
            text("""SELECT password_hash,totp_secret,last_step FROM workspace_users
        WHERE username=:u AND active FOR UPDATE"""),
            dict(u=actor),
        )
        .mappings()
        .first()
    )
    if not row or not db.scalar(
        text("""SELECT 1 FROM workspace_sessions
            WHERE username=:u AND digest=:key AND expires_at>now()"""),
        dict(u=actor, key=key),
    ):
        raise HTTPException(401, "Sign in again.")
    if password and not matches(row["password_hash"], password.get_secret_value()):
        audit(db, actor, "mfa.reauthenticate", outcome="denied")
        db.commit()
        raise HTTPException(403, "Current password incorrect.")
    return actor, key, row


@router.post("/setup")
def setup(body: Setup, request: Request, db: DBSession):
    actor, key, row = locked_user(db, request, body.current)
    if row["totp_secret"]:
        raise HTTPException(409, "Already enrolled.")
    seed = base64.b32encode(secrets.token_bytes(20)).decode()
    ticket = cipher().encrypt(json.dumps([actor, key, seed]).encode()).decode()
    uri = "otpauth://totp/AIOps:" + quote(actor) + "?secret=" + seed + "&issuer=AIOps&digits=6&period=30"
    return {"setup": ticket, "uri": uri, "secret": seed}


def finish(db, actor, key, event):
    db.execute(
        text("DELETE FROM workspace_sessions WHERE username=:u AND digest<>:key"), dict(u=actor, key=key)
    )
    audit(db, actor, event)
    db.commit()


@router.post("/confirm")
def confirm(body: Confirmation, request: Request, db: DBSession):
    actor, key, row = locked_user(db, request)
    if row["totp_secret"]:
        raise HTTPException(409, "Already enrolled.")
    try:
        name, binding, value = json.loads(
            cipher().decrypt(body.setup.get_secret_value().encode(), ttl=300)
        )
    except (InvalidToken, ValueError):
        raise HTTPException(400, "Start setup again.") from None
    if (actor, key) != (name, binding):
        raise HTTPException(403, "Start setup in this session.")
    seed = base64.b32decode(value)
    step = time_step(seed, body.code.get_secret_value(), None, int(time.time()))
    if step is None:
        attempts.check_or_raise(actor)
        raise HTTPException(422, "Enter the current six-digit authenticator code.")
    codes = [secrets.token_hex(10) for _ in range(8)]
    db.execute(
        text("UPDATE workspace_users SET totp_secret=:secret,last_step=:step WHERE username=:u"),
        dict(u=actor, secret=cipher().encrypt(seed).decode(), step=step),
    )
    db.execute(
        text("INSERT INTO workspace_recovery(username,digest) VALUES (:u,:d)"),
        [dict(u=actor, d=digest(code)) for code in codes],
    )
    db.execute(
        text(
            "UPDATE workspace_sessions SET auth_method='totp' WHERE digest=:key AND auth_method='password'"
        ),
        dict(key=key),
    )
    finish(db, actor, key, "mfa.enabled")
    return {"codes": codes}


@router.post("/disable")
def disable(body: Disable, request: Request, db: DBSession):
    actor, key, row = locked_user(db, request, body.current)
    if not row["totp_secret"]:
        raise HTTPException(409, "Authenticator is off.")
    consume(db, actor, row, body.code.get_secret_value())
    db.execute(
        text("UPDATE workspace_users SET totp_secret=NULL,last_step=NULL WHERE username=:u"),
        dict(u=actor),
    )
    db.execute(text("DELETE FROM workspace_recovery WHERE username=:u"), dict(u=actor))
    db.execute(
        text(
            "UPDATE workspace_sessions SET auth_method='password' WHERE digest=:key AND auth_method<>'sso'"
        ),
        dict(key=key),
    )
    finish(db, actor, key, "mfa.disabled")
    return {"disabled": True}
