"""Runtime configuration loaded from environment / .env."""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    telegram_bot_token: str = Field(..., alias="TELEGRAM_BOT_TOKEN")
    allowed_user_ids: str = Field("", alias="ALLOWED_USER_IDS")

    username_concurrency: int = Field(50, alias="USERNAME_CONCURRENCY")
    http_timeout: float = Field(10.0, alias="HTTP_TIMEOUT")
    inline_result_limit: int = Field(30, alias="INLINE_RESULT_LIMIT")

    numverify_api_key: str = Field("", alias="NUMVERIFY_API_KEY")
    hibp_api_key: str = Field("", alias="HIBP_API_KEY")
    abuseipdb_api_key: str = Field("", alias="ABUSEIPDB_API_KEY")

    @property
    def allowed_ids(self) -> set[int]:
        if not self.allowed_user_ids.strip():
            return set()
        return {int(x) for x in self.allowed_user_ids.split(",") if x.strip().isdigit()}


def load_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
