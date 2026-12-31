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


def test_witness_requires_independent_verified_hosts():
    settings=configuration()
    settings.REJOIN_URL=settings.DATABASE_URL.replace('routed:first','rejoin:fourth')
    with pytest.raises(ValueError):
        validate(settings)
    settings.WITNESS_URL=settings.WRITER_URL.replace('app:second','witness:fifth')
    with pytest.raises(ValueError):
        validate(settings)
    settings.WITNESS_URL=settings.WITNESS_URL.replace('reserve.invalid','third.invalid')
    validate(settings)
    for before,after in [('fifth','fourth'),('verify-full','require'),('aiops_witness','owner')]:
        with pytest.raises(ValueError):
            validate(settings.model_copy(update={'WITNESS_URL':settings.WITNESS_URL.replace(before,after)}))


def test_version_agreement():
    from app.services.failback import P,S,W,Version,latest
    a,b=Version(1,'a',True),Version(2,'b',True)
    assert latest({P:a,S:b,W:b})==S
    assert latest({P:b,W:b})==P
    assert latest({P:a,S:b})==S
    for group in ({S:a,W:b},{P:a},{P:b,S:Version(2,'conflict',True)},{W:b}):
        with pytest.raises(SQLAlchemyError):
            latest(group)
