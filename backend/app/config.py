from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    DATABASE_URL: str = "postgresql://travot:travot@localhost:5432/travot"
    LLM_PROVIDER: str = "deepseek"
    LLM_MODEL: str = "deepseek-v4-flash"
    DEEPSEEK_API_KEY: str | None = None
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    SERPAPI_API_KEY: str | None = None
    SERPAPI_MONTHLY_LIMIT: int = 250
    SERPAPI_HOURLY_LIMIT: int = 50
    QUOTA_DEGRADE_RATIO: float = 0.9
    TOOLS_MODE: Literal["fake", "real"] = "fake"
    RUNNER_MODE: Literal["stub", "graph"] = "stub"
    FRONTEND_ORIGIN: str = "http://localhost:5173"
    RATE_LIMIT_TRIPS_PER_HOUR: int = 10
    LOG_LEVEL: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
