"""Shared dependency injection for database sessions and Redis."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings


def postgres_options(settings: Settings) -> dict:
    """Let libpq choose a writable server. Never replay transactions after a disconnect."""
    if not settings.DATABASE_URL.startswith("postgresql"):
        return {}
    options = dict(connect_timeout=4, options="-c statement_timeout=15000 -c lock_timeout=5000")
    if settings.RECOVERY_ONLY:
        options["options"] += " -c search_path=recovery,public"
    if settings.protected or settings.DATABASE_STANDBY_HOST:
        options["target_session_attrs"] = "read-write"
    if settings.DATABASE_STANDBY_HOST:
        url = make_url(settings.DATABASE_URL)
        options["host"] = f"{url.host},{settings.DATABASE_STANDBY_HOST}"
    return options


def _build_engine(settings: Settings):
    """Create SQLAlchemy engine from settings."""
    # Match the eight active request slots on a single database. Keep the existing
    # smaller pools when multiple regional engines share a connection budget.
    size = 5 if settings.WRITER_URL or settings.MIRROR_URL or settings.WITNESS_URL else 8
    return create_engine(
        settings.DATABASE_URL,
        hide_parameters=True,
        pool_pre_ping=True,
        pool_size=size,
        max_overflow=10-size,
        pool_timeout=5,
        pool_recycle=900,
        connect_args=postgres_options(settings),
    )


def _build_session_factory(settings: Settings) -> sessionmaker[Session]:
    """Create session factory bound to the engine."""
    engine = _build_engine(settings)
    if settings.WRITER_URL or settings.MIRROR_URL or settings.WITNESS_URL or settings.REJOIN_URL:
        from app.services.writer import Writer, validate
        validate(settings)
        backup = _build_engine(settings.model_copy(update={"DATABASE_URL":settings.WRITER_URL}))
        mirror = _build_engine(settings.model_copy(update={"DATABASE_URL":settings.MIRROR_URL}))
        if settings.WITNESS_URL:
            from app.services.failback import Failback
            rejoin = _build_engine(settings.model_copy(update={"DATABASE_URL": settings.REJOIN_URL}))
            if settings.WITNESS_URL.startswith("firestore://"):
                from app.services.firestore_witness import FirestoreWitness
                witness = FirestoreWitness(settings.WITNESS_URL)
            else:
                witness = _build_engine(settings.model_copy(update={"DATABASE_URL": settings.WITNESS_URL}))
            return Failback(engine, backup, mirror, rejoin, witness).factory()
        return Writer(engine, backup, mirror).factory()
    return sessionmaker(bind=engine, autocommit=False, autoflush=False)


_session_factory: sessionmaker[Session] | None = None


def get_session_factory(settings: Settings = None) -> sessionmaker[Session]:
    """Get or create the session factory singleton."""
    global _session_factory
    if _session_factory is None:
        if settings is None:
            settings = get_settings()
        _session_factory = _build_session_factory(settings)
    return _session_factory


def get_db(settings: Annotated[Settings, Depends(get_settings)]) -> Session:
    """FastAPI dependency that yields a database session."""
    factory = get_session_factory(settings)
    session = factory()
    try:
        yield session
    finally:
        session.close()


# Type alias for use in route signatures
DBSession = Annotated[Session, Depends(get_db)]
