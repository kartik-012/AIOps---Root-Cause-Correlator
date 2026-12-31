from unittest.mock import Mock
import pytest
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from app.config import Settings
from app.services.writer import Writer, validate


def configuration():
    tls = "?sslmode=verify-full&channel_binding=require"
    return Settings(ENVIRONMENT='production', MULTI_USER=True,
                    DATABASE_URL="postgresql://aiops_routed:first@primary.invalid/db"+tls,
                    WRITER_URL="postgresql://aiops_app:second@reserve.invalid/db"+tls,
                    MIRROR_URL="postgresql://aiops_mirror:third@reserve.invalid/db"+tls)


def test_profile():
    validate(configuration())


@pytest.mark.parametrize("key,value", [
    ("RECOVERY_ONLY",True), ("SEED_TRAINING_DATA",True),
    ("DATABASE_STANDBY_HOST","other.invalid"), ("MULTI_USER",False),
    ("ENVIRONMENT","development"),
])
def test_reject_invalid_pairings(key,value):
    with pytest.raises(ValueError):
        validate(configuration().model_copy(update={key:value}))


@pytest.mark.parametrize("before,after", [
    ("third","second"),("reserve.invalid","elsewhere.invalid"),("aiops_mirror","aiops_app"),
    ("verify-full","require"),("require","disable"),("require","require&host=other"),
])
def test_reject_unsafe_mirror(before,after):
    settings=configuration()
    settings.MIRROR_URL=settings.MIRROR_URL.replace(before,after)
    with pytest.raises(ValueError):
        validate(settings)


def test_no_uncoordinated_fallback():
    router=Writer.__new__(Writer)
    router.primary=Mock()
    router.backup=Mock()
    router.mirror=Mock()
    router.mirror.connect.side_effect=OperationalError(None,None,Exception())
    with pytest.raises(SQLAlchemyError):
        router.route()
    router.primary.connect.assert_not_called()
    router.backup.connect.assert_not_called()
