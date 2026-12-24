import httpx

from app.config.settings import Settings
from app.errors.llm_error import LlmError
from app.providers.echo_provider import EchoProvider
from app.providers.google_provider import GoogleProvider
from app.providers.llm_provider import LlmProvider
from app.providers.openai_provider import OpenAiProvider


def google_api_key(settings: Settings) -> str:
    # Same rule as the server: outside production the free-tier key is preferred, so dev never
    # competes with production's paid quota.
    free_key = settings.google_free_api_key
    paid_key = settings.google_api_key
    if settings.environment != 'production' and free_key:
        return free_key.get_secret_value()
    return paid_key.get_secret_value() if paid_key else ''


def build_fallback_provider(settings: Settings, client: httpx.AsyncClient) -> LlmProvider | None:
    if not settings.llm_fallback_provider:
        return None
    paid_key = settings.google_api_key.get_secret_value() if settings.google_api_key else ''
    if settings.environment == 'production' and not paid_key:
        # The free key must never run in production, so the fallback needs the regular one.
        raise LlmError('GOOGLE_API_KEY is not configured for the fallback model')
    api_key = google_api_key(settings)
    if not api_key:
        raise LlmError('GOOGLE_FREE_API_KEY or GOOGLE_API_KEY is not configured')
    return GoogleProvider(
        client,
        api_key,
        settings.google_fallback_model,
        settings.llm_fallback_max_output_tokens,
        settings.llm_temperature,
        settings.google_fallback_thinking_level,
    )


def build_provider(settings: Settings, client: httpx.AsyncClient) -> LlmProvider:
    if settings.llm_provider == 'echo':
        return EchoProvider()
    if settings.llm_provider == 'openai':
        api_key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else ''
        if not api_key:
            raise LlmError('OPENAI_API_KEY is not configured')
        return OpenAiProvider(
            client,
            api_key,
            settings.openai_model,
            settings.openai_base_url,
            settings.llm_max_output_tokens,
            settings.openai_reasoning_effort,
        )
    api_key = google_api_key(settings)
    if not api_key:
        raise LlmError('GOOGLE_FREE_API_KEY or GOOGLE_API_KEY is not configured')
    return GoogleProvider(
        client,
        api_key,
        settings.google_free_model,
        settings.llm_max_output_tokens,
        settings.llm_temperature,
    )
