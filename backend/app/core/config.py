from typing import Any
from pydantic import computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    PROJECT_NAME: str = "Data Trust API"
    VERSION: str = "0.1.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"

    # Server settings
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = False

    # Security & JWT
    SECRET_KEY: str = "datatrust-super-secret-key-32bytes-for-dev-change-in-prod"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    LOGIN_MAX_FAILED_ATTEMPTS: int = 5
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 60

    # CORS
    FRONTEND_URL: str | None = None
    BACKEND_CORS_ORIGINS: list[str] | str = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "https://datatrust.vercel.app",
    ]

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Any) -> list[str]:
        """Parse comma-separated origins or JSON list into a list of strings."""
        if isinstance(v, str):
            if v.startswith("["):
                import json

                return [str(item).strip().rstrip("/") for item in json.loads(v)]
            return [i.strip().rstrip("/") for i in v.split(",") if i.strip()]
        if isinstance(v, list):
            return [str(i).strip().rstrip("/") for i in v if str(i).strip()]
        return []

    # Database
    DATABASE_URL: str | None = None

    # PostgreSQL
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "datatrust"
    POSTGRES_PASSWORD: str = "datatrust_secret"
    POSTGRES_DB: str = "datatrust"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        """Construct database async connection URI, normalizing Render postgres:// URLs."""
        if self.DATABASE_URL:
            url = self.DATABASE_URL.strip()
            if url.startswith("postgres://"):
                url = url.replace("postgres://", "postgresql+asyncpg://", 1)
            elif url.startswith("postgresql://"):
                url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
            if "+asyncpg" in url and "sslmode=" in url:
                url = url.replace("sslmode=", "ssl=")
            return url
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@"
            f"{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def SYNC_DATABASE_URI(self) -> str:
        """Construct synchronous database URI for Alembic migrations and sync helpers."""
        uri = self.SQLALCHEMY_DATABASE_URI
        if "+asyncpg" in uri:
            uri = uri.replace("+asyncpg", "", 1)
            if "ssl=" in uri and "sslmode=" not in uri:
                uri = uri.replace("ssl=", "sslmode=")
            return uri
        if "+aiosqlite" in uri:
            return uri.replace("+aiosqlite", "", 1)
        return uri

    @computed_field  # type: ignore[prop-decorator]
    @property
    def EFFECTIVE_CORS_ORIGINS(self) -> list[str]:
        """Combine configured CORS origins with FRONTEND_URL if provided."""
        origins = list(self.BACKEND_CORS_ORIGINS) if isinstance(self.BACKEND_CORS_ORIGINS, list) else []
        if self.FRONTEND_URL:
            fe_url = self.FRONTEND_URL.strip().rstrip("/")
            if fe_url and fe_url not in origins:
                origins.append(fe_url)
        return origins


settings = Settings()
