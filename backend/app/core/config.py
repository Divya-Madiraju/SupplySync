"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the SupplySync API service."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "SupplySync Enterprise SCM"
    app_version: str = "0.1.0"
    environment: str = Field(default="development", pattern="^(development|staging|production|test)$")
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # Primary PostgreSQL connection; SQLite is supported as a local dev/test fallback
    database_url: str = "sqlite:///./supplysync_local.db"
    database_echo: bool = False
    database_pool_size: int = 10
    database_max_overflow: int = 20

    # Redis cache and background queue
    redis_url: str = "redis://localhost:6379/0"
    cache_default_ttl_seconds: int = 300

    # Security & JWT settings
    jwt_secret_key: str = "dev-only-change-in-production-supplysync-key-min-32-chars"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # CORS & Rate limiting
    cors_origins: List[str] = Field(default_factory=lambda: ["http://localhost:5173", "http://localhost:3000"])
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = 180

    # Logging
    log_level: str = "INFO"

    # Optional SMTP email transport defaults (external paid service never mandatory)
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_from_address: str = "alerts@supplysync.local"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> List[str]:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        if isinstance(value, list):
            return [str(item) for item in value]
        return ["http://localhost:5173"]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
