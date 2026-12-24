from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.constants.api import CHAT_API_PREFIX_TEMPLATE
from app.constants.rate_limit import (
    DEFAULT_RATE_LIMIT_MESSAGES,
    DEFAULT_RATE_LIMIT_WINDOW_SECONDS,
)

LlmProviderName = Literal['openai', 'google', 'echo']
LlmFallbackName = Literal['', 'google']

# An empty or short shared key would let any caller in, so the service refuses to start with one.
MIN_INTERNAL_KEY_LENGTH = 16
# One path segment, set per environment (the value is never written in code).
API_VERSION_PATTERN = r'^[A-Za-z0-9][A-Za-z0-9._-]*$'


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=('.env', '.env.local'), extra='ignore')

    port: int = 8080
    log_level: str = 'INFO'
    environment: Literal['development', 'production', 'test'] = 'development'
    chat_internal_api_key: SecretStr = Field(min_length=MIN_INTERNAL_KEY_LENGTH)
    # API version segment of the chat routes, from env with no default (no API version lives in
    # code). The Node server reads the same value as CHAT_SERVICE_API_VERSION.
    chat_api_version: str = Field(pattern=API_VERSION_PATTERN)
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
    openai_model: str = 'gpt-6.2-sol'
    # Same quality as the default effort, cheaper and with fewer slow starts
    # (docs/CHAT-MODEL-AUDIT.md).
    openai_reasoning_effort: str = 'low'
    openai_base_url: str = 'https://api.openai.com/v1'
    google_api_key: SecretStr | None = None
    google_free_api_key: SecretStr | None = None
    google_free_model: str = 'gemini-3.1-flash-lite'
    llm_max_output_tokens: int = 1000
    llm_temperature: float = 0.7
    llm_timeout_seconds: float = 60.0
    # Empty means no fallback. In production it is 'google' with the regular key. The first-token
    # timeout only applies with a fallback.
    llm_fallback_provider: LlmFallbackName = ''
    google_fallback_model: str = 'gemini-4-hydrogen'
    google_fallback_thinking_level: str = 'low'
    # Thinking counts against the cap: this model used up to 1430 tokens for one short reply
    # (docs/CHAT-MODEL-AUDIT.md).
    llm_fallback_max_output_tokens: int = 2000
    llm_first_token_timeout_seconds: float = 20.0

    rate_limit_messages: int = DEFAULT_RATE_LIMIT_MESSAGES
    rate_limit_window_seconds: int = DEFAULT_RATE_LIMIT_WINDOW_SECONDS

    @property
    def chat_api_prefix(self) -> str:
        return CHAT_API_PREFIX_TEMPLATE.format(version=self.chat_api_version)


@lru_cache
def get_settings() -> Settings:
    return Settings()
