from secrets import token_urlsafe
from typing import Literal

from pydantic import Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True
    )
    database_url: str = Field(default="sqlite:///./okhreni.db", repr=False)
    app_env: Literal["production", "development", "test"] = "production"
    secret_key: str = Field(default="", repr=False, validate_default=True)
    access_token_expire_minutes: int = Field(default=60, ge=1, le=1440)
    dispatch_hold_hours: int = Field(default=24, ge=0, le=8760)
    reservation_seconds: int = Field(default=300, ge=30, le=3600)
    media_storage: Literal["local", "s3"] = "local"
    media_directory: str = ".okhreni-media"
    media_bucket: str = ""
    media_region: str = ""
    media_endpoint: str = ""
    cors_origins: str = "http://localhost:5173"

    @field_validator("secret_key")
    @classmethod
    def validate_key(cls, value: str, info: ValidationInfo):
        if not value and info.data.get("app_env") in ("development", "test"):
            return token_urlsafe(48)
        # Require space for 32 random bytes in unpadded base64url or hex.
        if (
            len(value) < 43
            or not value.isascii()
            or not value.isprintable()
            or " " in value
            or len(set(value)) < 12
            or value.lower().startswith(
                (
                    "replace",
                    "change",
                    "dev-only",
                    "example",
                    "your-",
                    "placeholder",
                    "secret",
                )
            )
            or (all(c in "0123456789abcdefABCDEF" for c in value) and len(value) < 64)
            or value in (value + value)[1:-1]
        ):
            raise ValueError("Configure a randomly generated signing key")
        return value

    @field_validator("cors_origins")
    @classmethod
    def explicit_origins(cls, value):
        if "*" in value or "null" in [origin.strip() for origin in value.split(",")]:
            raise ValueError("Use explicit trusted browser origins")
        return value

    @property
    def cors_origin_list(self):
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]


settings = Settings()
