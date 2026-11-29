from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://nova:nova@localhost:5432/nova"
    # Deliberately required: never silently sign production tokens with a public default.
    secret_key: str = Field(min_length=32)
    access_token_expire_minutes: int = Field(default=60, ge=1, le=1440)
    # Comma-separated explicit origins; wildcard origins are not compatible with credentials.
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    login_rate_limit_attempts: int = Field(default=5, ge=1, le=20)
    login_rate_limit_window_seconds: int = Field(default=900, ge=60, le=86400)

    @field_validator("secret_key")
    @classmethod
    def reject_example_or_weak_secret(cls, value: str) -> str:
        if len(set(value)) < 12 or "replace-with" in value.lower() or "change-me" in value.lower():
            raise ValueError("SECRET_KEY must be a unique, random secret of at least 32 characters")
        return value

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
