"""Task 4.1: DocFlow application settings, read from environment variables.

One Pydantic settings class holds the LLM settings. Values come from real
environment variables first, then from a local .env file (never committed).
"""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from guardrails import DEFAULT_MIN_SCORE


class Settings(BaseSettings):
    # extra="ignore": .env also holds POSTGRES_* values that this class does not use.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # SecretStr prints ********** instead of the key.
    llm_api_key: SecretStr | None = None
    # LLM_MODEL and LLM_BASE_URL: Groq's OpenAI-compatible API by default.
    llm_model: str = "qwen/qwen3.8-27b"
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_timeout_seconds: float = Field(default=30.0, gt=0)
    # Extra attempts after the first, for temporary errors only.
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    # Task 4.3: refuse when the best search score is below this (GUARDRAIL_MIN_SCORE).
    guardrail_min_score: float = Field(default=DEFAULT_MIN_SCORE, ge=0)


@lru_cache
def get_settings():
    """Read the settings once and reuse them (also used as a FastAPI dependency)."""
    return Settings()
