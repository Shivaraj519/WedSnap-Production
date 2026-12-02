from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """All configuration comes from environment variables (or backend/.env)."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"

    public_app_url: str = "http://localhost:5173"
    allowed_origins: str = "http://localhost:5173"

    supabase_url: str
    supabase_secret_key: str
    supabase_storage_bucket: str = "wedding-photos"

    database_url: str

    jwt_secret: str
    jwt_expire_minutes: int = 480

    max_upload_mb: int = 50
    signed_url_expire_seconds: int = 300
    bcrypt_rounds: int = Field(default=12, ge=4, le=15)
    preview_url_expire_seconds: int = Field(default=3600, ge=60, le=86400)

    @field_validator("jwt_secret")
    @classmethod
    def jwt_secret_must_be_long(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters long")
        return value

    @field_validator("supabase_url")
    @classmethod
    def supabase_url_origin_only(cls, value: str) -> str:
        """Keep only https://host, dropping any path like /rest/v1."""
        parsed = urlparse(value.strip())
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError(
                "SUPABASE_URL must look like https://YOUR-PROJECT-REF.supabase.co"
            )
        return f"{parsed.scheme}://{parsed.netloc}"

    @field_validator("public_app_url")
    @classmethod
    def strip_trailing_slash(cls, value: str) -> str:
        return value.strip().rstrip("/")

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def sqlalchemy_database_url(self) -> str:
        """Make sure SQLAlchemy uses the modern psycopg (v3) driver."""
        url = self.database_url.strip()
        if url.startswith("postgresql+psycopg://"):
            return url
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://"):]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()