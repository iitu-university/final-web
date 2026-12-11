import os
from functools import lru_cache
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, ValidationError, field_validator


class Settings(BaseModel):
    database_url: str = Field(min_length=1)
    secret_key: str = Field(min_length=32, repr=False)
    access_token_minutes: int = Field(default=15, ge=1)
    env: str = Field(default="development", pattern=r"^(development|production)$")
    frontend_origin: str = "http://localhost:3000"
    graphql_introspection: bool = True
    admin_email: str = ""
    admin_password: str = Field(default="", repr=False)
    video_dir: str = Field(default="/data/videos", min_length=1)
    max_video_mb: int = Field(default=50, ge=1)

    @field_validator("frontend_origin")
    @classmethod
    def validate_origin(cls, value: str):
        origin = urlsplit(value)
        if (
            origin.scheme not in ("http", "https")
            or not origin.hostname
            or "*" in value
        ):
            raise ValueError("Set FRONTEND_ORIGIN to an exact HTTP or HTTPS origin")
        if (
            origin.path
            or origin.query
            or origin.fragment
            or origin.username is not None
        ):
            raise ValueError(
                "FRONTEND_ORIGIN must contain only scheme, host and optional port"
            )
        return value

    @property
    def production(self):
        return self.env == "production"


@lru_cache
def get_settings():
    try:
        return Settings.model_validate(
            {
                name: os.environ[name.upper()]
                for name in Settings.model_fields
                if name.upper() in os.environ
            }
        )
    except ValidationError as error:
        fields = ", ".join(
            item["loc"][0].upper() for item in error.errors(include_input=False)
        )
        raise SystemExit(f"Check required environment settings: {fields}") from None
