from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).parent.parent.parent


ENV_FILE_PATH = BASE_DIR / ".env"


class AuthConfig(BaseSettings):
    AUTH_JWT_SECRET: str = Field(validation_alias="JWT_SECRET_KEY")
    AUTH_JWT_ALGORITHM: str = Field(default="HS256", validation_alias="JWT_ALGORITHM")
    AUTH_JWT_EXP_MINUTES: int = Field(
        default=60, validation_alias="ACCESS_TOKEN_EXPIRE_MINUTES"
    )
    AUTH_REFRESH_TOKEN_EXP_DAYS: int = Field(
        default=7, validation_alias="REFRESH_TOKEN_EXPIRE_DAYS"
    )

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


auth_settings = AuthConfig()
