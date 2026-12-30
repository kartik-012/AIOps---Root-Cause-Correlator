"""Offline identity binding. Run with the migration identity, never a web token."""

import argparse
import secrets
from sqlalchemy import text

from app.config import get_settings
from app.dependencies import get_session_factory
from app.identity import audit, bootstrap


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("username")
    parser.add_argument("subject", help="Exact client-specific OIDC sub from your issuer")
    parser.add_argument(
        "--initialize", action="store_true", help="Create first administrator in an empty database"
    )
    parser.add_argument("--unlink", action="store_true")
    args = parser.parse_args()
    issuer = get_settings().OIDC_ISSUER
    if (
        not issuer.startswith("https://")
        or not args.subject.isascii()
        or not args.subject.isprintable()
        or not 1 <= len(args.subject) <= 255
        or (args.initialize and args.unlink)
    ):
        parser.error("Check OIDC_ISSUER, subject and operation.")
    with get_session_factory()() as db:
        if args.initialize:
            bootstrap(db, args.username, secrets.token_urlsafe(40), commit=False)
        db.execute(text("SELECT pg_advisory_xact_lock(48593201)"))
        if not db.scalar(
            text("SELECT 1 FROM workspace_users WHERE username=:u FOR UPDATE"), dict(u=args.username)
        ):
            raise SystemExit("Provision a workspace user first.")
        values = dict(u=args.username, i=issuer, s=args.subject)
        if args.unlink:
            result = db.execute(
                text("""DELETE FROM workspace_identities
                WHERE username=:u AND issuer=:i AND subject=:s"""),
                values,
            )
            if not result.rowcount:
                raise SystemExit("No matching mapping.")
            if not db.scalar(
                text("""SELECT 1 FROM workspace_users JOIN workspace_identities USING(username)
                           WHERE role='admin' AND active AND issuer=:i"""),
                dict(i=issuer),
            ):
                raise SystemExit("Keep another active linked administrator.")
        else:
            db.execute(
                text("INSERT INTO workspace_identities(issuer,subject,username) VALUES(:i,:s,:u)"),
                values,
            )
        db.execute(text("DELETE FROM workspace_sessions WHERE username=:u"), dict(u=args.username))
        audit(db, "provisioner", "sso.unlinked" if args.unlink else "sso.linked", args.username)
        db.commit()
        print("Identity mapping updated. Existing sessions revoked.")


if __name__ == "__main__":
    main()
