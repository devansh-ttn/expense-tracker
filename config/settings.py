"""Environment-driven settings for Spendly (FastAPI + PostgreSQL)."""

from __future__ import annotations

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(
        default="postgresql://spendly:spendly@127.0.0.1:5432/spendly",
        validation_alias=AliasChoices("DATABASE_URL", "database_url"),
    )
    secret_key: str = Field(
        default="dev-insecure-change-me",
        validation_alias=AliasChoices("SECRET_KEY", "FLASK_SECRET_KEY", "secret_key"),
    )
    skip_csrf: bool = Field(
        default=False,
        validation_alias=AliasChoices("SKIP_CSRF", "skip_csrf"),
    )
    testing: bool = Field(default=False, validation_alias=AliasChoices("TESTING", "testing"))
