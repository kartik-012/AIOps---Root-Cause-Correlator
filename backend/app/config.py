"""Application configuration via Pydantic BaseSettings."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    DATABASE_URL: str = "postgresql://aiops:aiops_secret@localhost:5433/aiops_db"
    WRITER_URL: str = ""
    MIRROR_URL: str = ""
    REJOIN_URL: str = ""
    WITNESS_URL: str = ""
    DATABASE_STANDBY_HOST: str = ""
    REDIS_URL: str = "redis://localhost:6380/0"
    CELERY_BROKER_URL: str = "redis://localhost:6380/1"
    SECRET_KEY: str = "change-me-in-production"
    DEBUG: bool = True
    KAFKA_ENABLED: bool = True
    KAFKA_EMBEDDED: bool = False
    KAFKA_JOURNAL: bool = False
    GENERATION_URL: str = ''
    GENERATION_KEY: str = ''

    # Detection engine defaults
    EWMA_ALPHA: float = 0.3
    Z_SCORE_THRESHOLD: float = 2.0

    # Suppression engine defaults
    SUPPRESSION_SIMILARITY_THRESHOLD: float = 0.85

    # Grounded Post-Mortem & LLM settings (optional; falls back to deterministic synthesizer)
    LLM_API_KEY: str | None = None
    LLM_PROVIDER: str = "openai"  # 'openai', 'groq', or 'gemini'
    LLM_MODEL: str = "gpt-4o-mini"
    # Estimated revenue exposure ($) per service revenue-weight unit per outage minute
    REVENUE_PER_WEIGHT_MINUTE: float = 150.0

    # API & Security settings
    API_V1_PREFIX: str = "/api/v1"
    PROJECT_NAME: str = "AIOps Root Cause Correlator"
    VERSION: str = "1.2.0"
    ENVIRONMENT: Literal["development", "demo", "interview", "test", "staging", "production"] = "development"
    COPILOT_PROVIDER: Literal["off", "local", "semantic", "openai", "groq"] = "off"
    PUBLIC_ORIGIN: str | None = None
    SEED_TRAINING_DATA: bool = False
    ALLOW_CHAOS: bool = False
    MULTI_USER: bool = False
    LEGACY_OPERATOR: bool = False
    REPLICA_MODE: bool = False
    OIDC_CA_FILE: str = ""
    ARCHIVE_URL: str = ''
    ARCHIVE_VIEW: bool = False
    ROUTER_ORIGIN: str = ''
    RECOVERY_ONLY: bool = False
    RECOVERY_ORIGIN: str = ''
    HARDEN_LOGIN: bool = False
    AUTH_MODE: Literal["password", "hybrid", "sso"] = "password"
    OIDC_END_SESSION: str = ''
    OIDC_ISSUER: str = ""
    OIDC_BACKUP_ISSUER: str = ""
    OIDC_BACKUP_SECRET: str = ""
    OIDC_BACKUP_SUBJECT: str = ""
    OIDC_VIEWER_SUBJECT: str = ""
    WEST_ORIGIN: str = ""
    OIDC_CLIENT_ID: str = ""
    OIDC_CLIENT_SECRET: str = ""
    OIDC_MFA_ACR: str = ""
    MFA_ENCRYPTION_KEY: str = ""

    @property
    def protected(self) -> bool:
        return self.ENVIRONMENT in {"production", "staging"}

    CORS_ALLOWED_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "https://aiops-root-cause-correlator.vercel.app",
    ]
    API_AUTH_TOKEN: str | None = None
    REQUIRE_AUTH_FOR_MUTATIONS: bool = False

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
