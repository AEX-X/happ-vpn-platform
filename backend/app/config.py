from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_JWT_SECRETS = {
    "",
    "change-me-in-production-use-long-random-string",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+asyncpg://happ:happ@localhost:5432/happ"
    jwt_secret: str = "change-me-in-production-use-long-random-string"
    jwt_expire_minutes: int = 60 * 24 * 7
    bot_token: str = ""
    cors_origins: str = "*"
    happ_dev_mode: bool = False
    public_bot_username: str = "happvpn_bot"

    @model_validator(mode="after")
    def _reject_insecure_prod_secret(self) -> "Settings":
        if not self.happ_dev_mode and (
            self.jwt_secret in _INSECURE_JWT_SECRETS or len(self.jwt_secret) < 32
        ):
            raise ValueError(
                "JWT_SECRET must be a strong random value of at least 32 chars "
                "when HAPP_DEV_MODE is off (the default placeholder is not allowed)."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
