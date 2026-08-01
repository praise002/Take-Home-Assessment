import secrets
import warnings
from typing import Annotated, Any, Literal

from pydantic import (
    AnyUrl,
    BeforeValidator,
    computed_field,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing_extensions import Self


def parse_cors(v: Any) -> list[str] | str:
    if isinstance(v, str) and not v.startswith("["):
        return [i.strip() for i in v.split(",") if i.strip()]
    elif isinstance(v, list | str):
        return v
    raise ValueError(v)


def empty_to_none(v: Any) -> Any:
    if v == "" or v is None:
        return None
    return v


class Settings(BaseSettings):
    # App
    PROJECT_NAME: str = "AscendX Leave Tracker"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["local", "test", "production"] = "local"
    SITE_DOMAIN: str = "localhost"
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = secrets.token_urlsafe(32)
    FRONTEND_HOST: str = "http://localhost:5173"
    LOG_LEVEL: str | None = None

    # Database & Redis
    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"

    # AI provider
    AI_BASE_URL: str = "https://openrouter.ai/api/v1"
    AI_API_KEY: str = ""
    AI_MODEL: str = "openai/gpt-4o-mini"

    # Seed users
    SEED_MANAGER_EMAIL: str = "manager@example.com"
    SEED_MANAGER_PASSWORD: str = "changeme123"
    SEED_EMPLOYEE_EMAIL: str = "employee@example.com"
    SEED_EMPLOYEE_PASSWORD: str = "changeme123"

    # CORS & Hosts
    BACKEND_CORS_ORIGINS: Annotated[
        list[AnyUrl] | str, BeforeValidator(parse_cors)
    ] = []
    CORS_ORIGINS_REGEX: str | None = None
    TRUSTED_HOSTS: Annotated[list[str] | str, BeforeValidator(parse_cors)] = [
        "localhost",
        "127.0.0.1",
        ".ngrok-free.app",
        "testserver",
    ]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def all_cors_origins(self) -> list[str]:
        return [str(origin).rstrip("/") for origin in self.BACKEND_CORS_ORIGINS] + [
            self.FRONTEND_HOST
        ]

    def _check_default_secret(self, var_name: str, value: str | None) -> None:
        if value == "changethis":
            message = (
                f'The value of {var_name} is "changethis", '
                "for security, please change it, at least for deployments."
            )
            if self.ENVIRONMENT == "local":
                warnings.warn(message, stacklevel=1)
            else:
                raise ValueError(message)

    @model_validator(mode="after")
    def _enforce_non_default_secrets(self) -> Self:
        self._check_default_secret("SECRET_KEY", self.SECRET_KEY)
        return self

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
