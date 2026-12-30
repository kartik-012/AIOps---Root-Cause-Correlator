"""Initialize a protected workspace from a private interactive terminal."""
from getpass import getpass

from app.config import get_settings
from app.dependencies import get_session_factory
from app.identity import bootstrap
from app.runtime import validate_release


def main():
    import os
    os.environ["MULTI_USER"] = "true"
    os.environ.setdefault("REQUIRE_AUTH_FOR_MUTATIONS", "true")
    settings = get_settings()
    if not settings.protected:
        raise SystemExit("Use the production or staging profile.")
    validate_release(settings)
    if settings.AUTH_MODE == "sso":
        raise SystemExit("Use python -m app.provision USER SUBJECT --initialize for organization login.")
    username = input("Administrator username: ").strip()
    password = getpass("New password (15 to 128 characters): ")
    if getpass("Confirm password: ") != password:
        raise SystemExit("Passwords did not match")
    with get_session_factory()() as db:
        bootstrap(db, username, password)
    print("Workspace initialized")


if __name__ == "__main__":
    main()
