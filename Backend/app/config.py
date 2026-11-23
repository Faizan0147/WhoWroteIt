from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    database_url: str
    # Separate database for integration tests; they wipe it. Optional: tests skip without it.
    test_database_url: str | None = None

    # Signs login tokens. Required: the app refuses to start without a long random value.
    jwt_secret: str = Field(min_length=32)
    jwt_expire_minutes: int = Field(default=480, ge=5, le=1440)  # 8 hours
    # SR-03: this many wrong passwords in a row lock the account for this many seconds
    lockout_threshold: int = Field(default=5, ge=1, le=20)
    lockout_seconds: int = Field(default=30, ge=1, le=86400)
    # SR-02: only institutional addresses may register. Comma-separated; subdomains are allowed.
    allowed_email_domains: str = "neduet.edu.pk"

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8-sig",
        extra="ignore",
    )

    @field_validator("jwt_secret")
    @classmethod
    def secret_is_not_the_example(cls, value: str) -> str:
        if "CHANGE_ME" in value:
            raise ValueError("JWT_SECRET is still the .env.example placeholder; generate a real one")
        return value

    @property
    def email_domains(self) -> list[str]:
        return [d.strip().lower() for d in self.allowed_email_domains.split(",") if d.strip()]

settings = Settings()
