"""Entrypoint for the multi-user, same-origin release."""
import os
from pathlib import Path

os.environ["ENVIRONMENT"] = "production"
os.environ["MULTI_USER"] = "true"
if os.environ.get("RENDER_EXTERNAL_URL"):
    os.environ.setdefault("PUBLIC_ORIGIN", os.environ["RENDER_EXTERNAL_URL"].rstrip("/"))
os.environ.setdefault("REQUIRE_AUTH_FOR_MUTATIONS", "true")

from app.config import get_settings
from app.runtime import mount_ui, validate_release

validate_release(get_settings())

from app.main import app

mount_ui(app, Path(__file__).resolve().parent / "dist")
