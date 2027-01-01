"""Database-backed identities for one shared operations workspace."""

from datetime import datetime, timezone, timedelta
from hashlib import sha256
import re
import secrets
from threading import BoundedSemaphore
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.dependencies import DBSession
from app.security import MutationRateLimiter

router = APIRouter(prefix="/auth")
ROLES = {"viewer": 1, "operator": 2, "admin": 3}
Role = Literal["viewer", "operator", "admin"]
hasher = PasswordHasher(time_cost=3, memory_cost=32768, parallelism=1)
dummy = hasher.hash(secrets.token_urlsafe(32))
login_limit = MutationRateLimiter(15, 60)
hash_slots = BoundedSemaphore(3)
SESSION_SECONDS = 8 * 3600
NAME = r"^[a-z][a-z0-9_.-]{2,47}$"


def cookie_name(settings):
    return "__Host-aiops" if settings.protected else "aiops_interview"


def digest(raw):
    value = sha256(raw.encode()).hexdigest()
    # Mark backup sessions in the stored digest, so a role change or disabling
    # the alternate provider cannot elevate a viewer session.
    return "w:" + value[2:] if raw.startswith("west-session.") else value


def audit(db, actor, action, subject="", outcome="ok"):
    db.execute(
        text("""INSERT INTO workspace_audit(actor, action, subject, outcome)
        VALUES (:actor,:action,:subject,:outcome)"""),
        dict(actor=actor[:48], action=action[:160], subject=subject[:100], outcome=outcome[:32]),
    )


def identity(db, key):
    settings = get_settings()
    row = (
        db.execute(
            text("""SELECT u.username, u.role, s.auth_method,
        (u.totp_secret IS NOT NULL) AS mfa FROM workspace_sessions s
        JOIN workspace_users u USING(username)
        WHERE s.digest=:key AND u.active AND s.expires_at > now()
        AND (u.local_until IS NULL OR (:interview AND u.local_until>now() AND u.role='viewer'))
        AND ((s.auth_method != 'sso' AND :mode != 'sso'
              AND (u.totp_secret IS NULL OR s.auth_method != 'password'))
          OR (s.auth_method='sso' AND :mode != 'password' AND EXISTS
              (SELECT 1 FROM workspace_identities i WHERE i.username=u.username AND i.issuer=:issuer)))
        """),
            {
                "key": key,
                "mode": settings.AUTH_MODE,
                "issuer": settings.OIDC_ISSUER,
                "interview": settings.ENVIRONMENT == "interview",
            },
        )
        .mappings()
        .first()
    )
    if row and key.startswith("w:") and (not settings.OIDC_BACKUP_ISSUER or row["role"] != "viewer"
            or row["username"] != "viewer" or row["auth_method"] != "sso"):
        return None
    return dict(row) if row else None


def password_hash(password):
    if len(password.strip()) < 15 or len(password) > 128:
        raise HTTPException(422, "Use 15 to 128 characters for your password.")
    return hasher.hash(password)


def matches(encoded, password):
    try:
        return hasher.verify(encoded, password)
    except (VerificationError, InvalidHashError):
        return False


def bootstrap(db, username, password, commit=True):
    if not re.fullmatch(NAME, username):
        raise ValueError("Use a lowercase username of 3 to 48 characters.")
    db.execute(text("SELECT pg_advisory_xact_lock(48593201)"))
    if db.scalar(text("SELECT count(*) FROM workspace_users")):
        raise ValueError("Workspace already initialized")
    db.execute(
        text("""INSERT INTO workspace_users(username,password_hash,role)
        VALUES (:u,:p,'admin')"""),
        {"u": username, "p": password_hash(password)},
    )
    audit(db, username, "workspace.initialized")
    if commit:
        db.commit()


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(Payload):
    username: str = Field(pattern=NAME)
    password: SecretStr = Field(min_length=1, max_length=128)


class Credentials(Login):
    code: SecretStr | None = Field(default=None, max_length=48)


class NewUser(Payload):
    username: str = Field(pattern=NAME)
    role: Role
    password: SecretStr | None = Field(default=None, min_length=15, max_length=128)


class Change(Payload):
    role: Role
    active: bool
    password: SecretStr | None = Field(default=None, max_length=128)


class Password(Payload):
    current: SecretStr = Field(min_length=1, max_length=128)
    password: SecretStr = Field(min_length=15, max_length=128)


def principal(request, admin=False):
    who = getattr(request.state, "user", None)
    if not who or (admin and who["role"] != "admin"):
        raise HTTPException(403, "Insufficient access")
    return who["username"]


@router.get("/session")
def session_info(request: Request):
    settings = get_settings()
    captured = None
    if settings.ARCHIVE_VIEW:
        from app.dependencies import get_session_factory
        with get_session_factory()() as db:
            captured = db.scalar(text("SELECT captured_at FROM recovery.snapshot WHERE singleton"))
        if not captured or datetime.now(timezone.utc) - captured >= timedelta(hours=24):
            raise HTTPException(503, "Recovery snapshot expired")
    user = getattr(request.state, "user", None)
    if user:
        user = {
            **user,
            "drills": user["role"] == "admin" and (not settings.protected or settings.ALLOW_CHAOS),
        }
    return {
        "enabled": settings.MULTI_USER,
        "user": user,
        "mode": settings.AUTH_MODE,
        "authenticator": bool(settings.MFA_ENCRYPTION_KEY),
        "snapshot_at": captured,
        "recovery": settings.RECOVERY_ONLY,
        "recovery_origin": settings.RECOVERY_ORIGIN,
        "backup_sso": bool(settings.OIDC_BACKUP_ISSUER),
    }


@router.post("/login")
def login(body: Credentials, request: Request, response: Response, db: DBSession):
    settings = get_settings()
    if not settings.MULTI_USER:
        raise HTTPException(404)
    if settings.AUTH_MODE == "sso":
        raise HTTPException(403, "Use organization sign-in.")
    login_limit.check_or_raise(request.client.host if request.client else "local")
    if not hash_slots.acquire(blocking=False):
        raise HTTPException(429, "Please retry shortly")
    try:
        row = (
            db.execute(
                text(
                    """SELECT password_hash, active, role, totp_secret, last_step FROM workspace_users
            WHERE username=:name AND (local_until IS NULL OR (:interview AND local_until>now() AND role='viewer')) FOR UPDATE"""
                ),
                {"name": body.username, "interview": settings.ENVIRONMENT == "interview"},
            )
            .mappings()
            .first()
        )
        if settings.HARDEN_LOGIN:
            # Serialize attempts on each existing account and count committed denials across restarts.
            attempts = db.scalar(text("""SELECT count(*) FROM (
              SELECT 1 FROM workspace_audit WHERE actor=:actor AND action IN ('login','mfa.verify')
              AND outcome='denied' AND happened_at > now()-interval '5 minutes' LIMIT 8
            ) recent"""), {"actor":body.username})
            if attempts >= 8:
                raise HTTPException(429, "Too many attempts. Try again later.", headers={"Retry-After":"300"})
        valid = matches(row["password_hash"] if row else dummy, body.password.get_secret_value())
    finally:
        hash_slots.release()
    if not valid or not row or not row["active"]:
        audit(db, body.username, "login", outcome="denied")
        db.commit()
        raise HTTPException(401, "Sign-in unsuccessful")
    method = "password"
    if row["totp_secret"]:
        from app.factors import consume

        if not body.code:
            return {"challenge": "authenticator"}
        method = consume(db, body.username, row, body.code.get_secret_value())
    return issue_session(
        db, request, response, body.username, row["role"], method, bool(row["totp_secret"])
    )


def issue_session(db, request, response, username, role, method, mfa, *, backup=False):
    settings = get_settings()
    duration = (900 if settings.RECOVERY_ONLY else
                3600 if settings.HARDEN_LOGIN and role == "admin" else SESSION_SECONDS)
    token = ("west-session." if backup else "") + secrets.token_urlsafe(32)
    cookie = cookie_name(settings)
    old = request.cookies.get(cookie, "")
    db.execute(
        text("DELETE FROM workspace_sessions WHERE expires_at<=now() OR digest=:old"),
        {"old": digest(old)},
    )
    db.execute(
        text("""INSERT INTO workspace_sessions(digest,username,expires_at,auth_method)
        VALUES (:key,:name,:expires,:method)"""),
        {
            "key": digest(token),
            "name": username,
            "method": method,
            "expires": datetime.now(timezone.utc) + timedelta(seconds=duration),
        },
    )
    audit(db, username, "login", method)
    db.commit()
    response.set_cookie(
        cookie,
        token,
        max_age=duration,
        path="/",
        httponly=True,
        secure=settings.protected,
        samesite="strict",
    )
    return {
        "username": username,
        "role": role,
        "auth_method": method,
        "mfa": mfa,
        "drills": role == "admin" and (not settings.protected or settings.ALLOW_CHAOS),
    }


def sign_out(response, db, request, all_sessions=False, event=None):
    actor = principal(request)
    settings = get_settings()
    cookie = cookie_name(settings)
    if all_sessions:
        db.execute(text("DELETE FROM workspace_sessions WHERE username=:u"), {"u": actor})
    else:
        db.execute(
            text("DELETE FROM workspace_sessions WHERE digest=:key"),
            {"key": digest(request.cookies.get(cookie, ""))},
        )
    audit(db, actor, event or ("password.changed" if all_sessions else "logout"))
    db.commit()
    response.delete_cookie(cookie, path="/", secure=settings.protected, httponly=True, samesite="strict")
    return {"signed_out": True}


@router.post("/logout")
def logout(request: Request, response: Response, db: DBSession):
    result = sign_out(response, db, request)
    settings = get_settings()
    end = settings.OIDC_END_SESSION
    if request.cookies.get(cookie_name(settings), "").startswith("west-session.") and settings.OIDC_BACKUP_ISSUER:
        end = settings.OIDC_BACKUP_ISSUER + "/session/end"
    if request.state.user.get("auth_method") == "sso" and end:
        result["end_session"] = end
    return result


@router.post("/revoke")
def revoke(request: Request, response: Response, db: DBSession):
    return sign_out(response, db, request, True, "sessions.revoked")


@router.post("/password")
def change_password(body: Password, request: Request, response: Response, db: DBSession):
    actor = principal(request)
    login_limit.check_or_raise(request.client.host if request.client else "local")
    if get_settings().AUTH_MODE == "sso":
        raise HTTPException(403, "Passwords are managed by your organization.")
    stored = db.scalar(
        text("SELECT password_hash FROM workspace_users WHERE username=:u FOR UPDATE"), {"u": actor}
    )
    if not stored or not matches(stored, body.current.get_secret_value()):
        raise HTTPException(403, "Current password incorrect")
    db.execute(
        text("UPDATE workspace_users SET password_hash=:p WHERE username=:u"),
        {"p": password_hash(body.password.get_secret_value()), "u": actor},
    )
    return sign_out(response, db, request, True)


@router.get("/users")
def users(request: Request, db: DBSession):
    principal(request, True)
    return db.execute(text("""SELECT username, role, active, created_at FROM workspace_users
        ORDER BY username""")).mappings().all()


@router.post("/users", status_code=201)
def create(body: NewUser, request: Request, db: DBSession):
    actor = principal(request, True)
    sso = get_settings().AUTH_MODE == "sso"
    if not sso and not body.password:
        raise HTTPException(422, "Enter an initial password.")
    encoded = password_hash(secrets.token_urlsafe(40) if sso else body.password.get_secret_value())
    try:
        db.execute(
            text("""INSERT INTO workspace_users(username,password_hash,role)
            VALUES (:u,:p,:r)"""),
            {"u": body.username, "r": body.role, "p": encoded},
        )
        audit(db, actor, "user.created." + body.role, body.username)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Username already in use") from None
    return {"username": body.username}


@router.patch("/users/{username}")
def update(username: str, body: Change, request: Request, db: DBSession):
    actor = principal(request, True)
    if get_settings().AUTH_MODE == "sso" and body.password:
        raise HTTPException(403, "Passwords are managed by your organization.")
    if body.role != "viewer" and db.scalar(
        text("SELECT local_until FROM workspace_users WHERE username=:u"), dict(u=username)
    ):
        raise HTTPException(409, "Temporary viewer accounts cannot be promoted.")
    if username == actor:
        raise HTTPException(
            409, "Use your profile to change your password. Another admin must change your role."
        )
    db.execute(text("SELECT pg_advisory_xact_lock(48593201)"))
    if not db.scalar(
        text("SELECT 1 FROM workspace_users WHERE username=:actor AND role='admin' AND active"),
        {"actor": actor},
    ):
        raise HTTPException(403, "Admin access expired")
    if not db.scalar(
        text("SELECT 1 FROM workspace_users WHERE username=:u FOR UPDATE"), {"u": username}
    ):
        raise HTTPException(404, "User not found")
    db.execute(
        text("""UPDATE workspace_users SET role=:r, active=:a, password_hash=coalesce(:p,password_hash)
        WHERE username=:u"""),
        {
            "u": username,
            "r": body.role,
            "a": body.active,
            "p": password_hash(body.password.get_secret_value()) if body.password is not None else None,
        },
    )
    if not db.scalar(text("SELECT count(*) FROM workspace_users WHERE role='admin' AND active")):
        raise HTTPException(409, "Keep one active administrator")
    cfg = get_settings()
    if cfg.AUTH_MODE == "sso" and not db.scalar(
        text("""SELECT 1 FROM workspace_users
            JOIN workspace_identities USING(username) WHERE role='admin' AND active AND issuer=:i"""),
        dict(i=cfg.OIDC_ISSUER),
    ):
        raise HTTPException(409, "Keep an active SSO administrator.")
    db.execute(text("DELETE FROM workspace_sessions WHERE username=:u"), {"u": username})
    action = f"user.{body.role}." + ("enabled" if body.active else "disabled")
    audit(db, actor, action + (".password_reset" if body.password else ""), username)
    db.commit()
    return {"revoked": True}


@router.get("/audit")
def history(request: Request, db: DBSession):
    principal(request, True)
    return db.execute(text("""SELECT id, happened_at, actor, action, subject, outcome
        FROM workspace_audit ORDER BY id DESC LIMIT 100""")).mappings().all()
