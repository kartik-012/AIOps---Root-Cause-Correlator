"""Connection policy for a verified writer pair."""

import pytest

from app.config import Settings
from app.dependencies import postgres_options
from app.runtime import validate_release


def profile(standby="db-b.example.org"):
    return Settings(
        _env_file=None,
        ENVIRONMENT="production",
        MULTI_USER=True,
        DEBUG=False,
        REQUIRE_AUTH_FOR_MUTATIONS=True,
        PUBLIC_ORIGIN="https://workspace.example.org",
        SECRET_KEY="x" * 48,
        DATABASE_STANDBY_HOST=standby,
        DATABASE_URL="postgresql://app@db-a.example.org:5432/workspace?sslmode=verify-full",
    )


def test_writer_pair():
    settings = profile()
    validate_release(settings)
    options = postgres_options(settings)
    assert options["host"] == "db-a.example.org,db-b.example.org"
    assert options["target_session_attrs"] == "read-write"
    assert "host" not in postgres_options(profile(""))


@pytest.mark.parametrize("standby", ["db-A.example.org.", "host:5678", "a,b", "/tmp", "db?x=y", "db@host"])
def test_invalid_host(standby):
    with pytest.raises(RuntimeError):
        validate_release(profile(standby))


@pytest.mark.parametrize(
    "parameter", ["host=a", "hostaddr=127.0.0.1", "service=x", "target_session_attrs=any"]
)
def test_ambiguous_endpoint(parameter):
    settings = profile()
    settings.DATABASE_URL += "&" + parameter
    with pytest.raises(RuntimeError):
        validate_release(settings)


def test_interview_database_independent():
    settings = profile()
    settings.ENVIRONMENT = "interview"
    with pytest.raises(RuntimeError):
        validate_release(settings)
    settings.DATABASE_STANDBY_HOST = ""
    assert "target_session_attrs" not in postgres_options(settings)
    settings.DATABASE_URL = "sqlite://"
    assert postgres_options(settings) == {}
