from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.constants.rate_limit import (
    DEFAULT_RATE_LIMIT_MESSAGES,
    DEFAULT_RATE_LIMIT_WINDOW_SECONDS,
)

LlmProviderName = Literal['openai', 'google', 'echo']

# An empty or short shared key would let any caller in, so the service refuses to start with one.
MIN_INTERNAL_KEY_LENGTH = 16
# A path that starts with a slash and does not end with one, for example /api/v2/chat.
API_PREFIX_PATTERN = r'^/[A-Za-z0-9/_.-]*[A-Za-z0-9_.-]$'


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=('.env', '.env.local'), extra='ignore')

    port: int = 8080
    log_level: str = 'INFO'
    environment: Literal['development', 'production', 'test'] = 'development'
    chat_internal_api_key: SecretStr = Field(min_length=MIN_INTERNAL_KEY_LENGTH)
    # URL prefix of the chat routes, set per environment and never hardcoded (no API version in
    # code). The Node server reads the same value as CHAT_SERVICE_API_PREFIX.
    chat_api_prefix: str = Field(pattern=API_PREFIX_PATTERN)
    database_url: str
    database_ssl_ca_path: str = '/etc/ssl/rds-global-bundle.pem'
    database_pool_size: int = 5
    redis_url: str
    redis_password: SecretStr | None = None

    # Same models and keys as the Pulse server AI config (pulse--server/config/default.ts).
    # Production: LLM_PROVIDER=openai, the model the check-in AI runs on.
    # Local dev: google with the free key, the same free-tier model the server uses.
    llm_provider: LlmProviderName = 'google'
    openai_api_key: SecretStr | None = None
    openai_model: str = 'gpt-6.1-sol'
    openai_base_url: str = 'https://api.openai.com/v1'
    google_api_key: SecretStr | None = None
    google_free_api_key: SecretStr | None = None
    google_free_model: str = 'gemini-3.1-flash-lite'
    llm_max_output_tokens: int = 1000
    llm_temperature: float = 0.7
    llm_timeout_seconds: float = 15.0

    rate_limit_messages: int = DEFAULT_RATE_LIMIT_MESSAGES
    rate_limit_window_seconds: int = DEFAULT_RATE_LIMIT_WINDOW_SECONDS


@lru_cache
def get_settings() -> Settings:
    return Settings()
