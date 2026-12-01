
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database and security
    database_url: str = Field(min_length=1)
    secret_key: str = Field(min_length=32)

    access_token_expire_minutes: int = Field(
        default=60,
        ge=1,
        le=1440,
    )

    # CORS
    cors_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000"
    )

    # Login protection
    login_rate_limit_attempts: int = Field(
        default=5,
        ge=1,
        le=20,
    )

    login_rate_limit_window_seconds: int = Field(
        default=900,
        ge=60,
        le=86400,
    )

    rate_limit_redis_url: str | None = None

    # Brevo API configuration
    brevo_api_key: str | None = None

    # SMTP configuration (legacy fallback)
    smtp_host: str | None = None

    smtp_port: int = Field(
        default=587,
        ge=1,
        le=65535,
    )

    smtp_username: str | None = None
    smtp_password: str | None = None

    smtp_from_email: str | None = None
    smtp_from_name: str = "NOVA Platform"

    smtp_use_tls: bool = True

    smtp_timeout_seconds: int = Field(
        default=15,
        ge=5,
        le=60,
    )

    # Frontend URL
    frontend_base_url: str = "http://localhost:3000"

    # Authentication action token validity
    email_verification_token_minutes: int = Field(
        default=30,
        ge=5,
        le=1440,
    )

    password_reset_token_minutes: int = Field(
        default=30,
        ge=5,
        le=120,
    )

    @field_validator("secret_key")
    @classmethod
    def reject_example_or_weak_secret(cls, value: str) -> str:
        if (
            len(set(value)) < 12
            or "replace-with" in value.lower()
            or "change-me" in value.lower()
        ):
            raise ValueError(
                "SECRET_KEY must be a unique, random secret of at least 32 characters"
            )

        return value

    @field_validator("frontend_base_url")
    @classmethod
    def validate_frontend_base_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")

        if not value.startswith(("https://", "http://")):
            raise ValueError(
                "FRONTEND_BASE_URL must start with http:// or https://"
            )

        return value

    @property
    def allowed_origins(self) -> list[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


settings = Settings()
