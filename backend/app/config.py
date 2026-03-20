"""Application configuration via pydantic-settings."""
from functools import lru_cache
from typing import List, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────
    APP_NAME: str = "modelforge"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "change-me"
    API_VERSION: str = "v1"
    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000"]

    # ── Database ─────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://modelforge:modelforge@localhost:5432/modelforge"
    DATABASE_SYNC_URL: str = "postgresql://modelforge:modelforge@localhost:5432/modelforge"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT: int = 30

    # ── Redis ────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # ── S3 / MinIO ───────────────────────────────────────────────
    S3_ENDPOINT: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_MODELS: str = "modelforge-models"
    S3_BUCKET_ARTIFACTS: str = "modelforge-artifacts"
    S3_BUCKET_DATASETS: str = "modelforge-datasets"
    S3_REGION: str = "us-east-1"
    S3_USE_SSL: bool = False

    # ── JWT Auth ─────────────────────────────────────────────────
    JWT_SECRET_KEY: str = "change-me-jwt"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── API Keys ─────────────────────────────────────────────────
    API_KEY_PREFIX: str = "mf_"
    API_KEY_LENGTH: int = 48

    # ── Model Serving ────────────────────────────────────────────
    MODEL_CACHE_MAX_SIZE_MB: int = 4096
    MODEL_CACHE_TTL_SECONDS: int = 3600
    MODEL_WARMUP_TIMEOUT_SECONDS: int = 30
    INFERENCE_TIMEOUT_SECONDS: int = 60
    MAX_BATCH_SIZE: int = 256

    # ── Monitoring ───────────────────────────────────────────────
    DRIFT_CHECK_INTERVAL_MINUTES: int = 60
    PERFORMANCE_WINDOW_SIZE: int = 1000
    ALERT_COOLDOWN_MINUTES: int = 30

    # ── Computed ─────────────────────────────────────────────────
    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def api_prefix(self) -> str:
        return f"/api/{self.API_VERSION}"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
