"""Application configuration.

All settings are read from environment variables (or a local ``.env`` file)
so that no credentials or environment-specific values are hard-coded.
"""

from functools import lru_cache

from pydantic import Field, PostgresDsn, computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed, validated application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application -----------------------------------------------------
    PROJECT_NAME: str = "URL Shortener API"
    PROJECT_DESCRIPTION: str = "A URL shortening service built with FastAPI."
    VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # --- Short links -----------------------------------------------------
    # Public origin used to build the short_url returned to clients. Set this
    # to the real domain in production.
    BASE_URL: str = "http://localhost:8000"

    # Length of a generated code. Must stay within 6-8 characters.
    SHORT_CODE_LENGTH: int = Field(default=7, ge=6, le=8)

    # How many times to retry generation if a code is already taken.
    SHORT_CODE_MAX_ATTEMPTS: int = Field(default=5, ge=1)

    # --- Database --------------------------------------------------------
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "url_shortener"

    # Escape hatch: if DATABASE_URL is set explicitly (e.g. by a hosting
    # provider such as Render/Heroku), it wins over the individual parts.
    DATABASE_URL: str | None = None

    # SQLAlchemy engine tuning
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_PRE_PING: bool = True

    @field_validator("BASE_URL")
    @classmethod
    def _strip_trailing_slash(cls, value: str) -> str:
        """Normalise once here so callers can always join with a single '/'."""
        return value.rstrip("/")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sqlalchemy_database_uri(self) -> str:
        """Final connection string handed to SQLAlchemy."""
        if self.DATABASE_URL:
            # Normalise the legacy "postgres://" scheme some providers emit.
            if self.DATABASE_URL.startswith("postgres://"):
                return self.DATABASE_URL.replace("postgres://", "postgresql+psycopg2://", 1)
            return self.DATABASE_URL

        return str(
            PostgresDsn.build(
                scheme="postgresql+psycopg2",
                username=self.POSTGRES_USER,
                password=self.POSTGRES_PASSWORD,
                host=self.POSTGRES_HOST,
                port=self.POSTGRES_PORT,
                path=self.POSTGRES_DB,
            )
        )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance.

    Caching means the ``.env`` file is parsed once per process, and the same
    object can be injected as a FastAPI dependency without re-validation.
    """
    return Settings()


settings: Settings = get_settings()
