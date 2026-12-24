import httpx
import pytest
from pydantic import SecretStr

from app.config.settings import Settings
from app.errors.llm_error import LlmError
from app.providers.echo_provider import EchoProvider
from app.providers.google_provider import GoogleProvider
from app.providers.openai_provider import OpenAiProvider
from app.providers.provider_factory import (
    build_fallback_provider,
    build_provider,
    google_api_key,
)


def make_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        'chat_internal_api_key': SecretStr('k' * 16),
        'database_url': 'sqlite+aiosqlite:///:memory:',
        'redis_url': 'redis://unused',
        'chat_api_version': 'test',
    }
    return Settings(_env_file=None, **{**values, **overrides})  # type: ignore[arg-type]


def test_dev_prefers_the_free_google_key() -> None:
    settings = make_settings(
        environment='development',
        google_free_api_key=SecretStr('free'),
        google_api_key=SecretStr('paid'),
    )
    assert google_api_key(settings) == 'free'


def test_production_never_uses_the_free_key() -> None:
    settings = make_settings(
        environment='production',
        google_free_api_key=SecretStr('free'),
        google_api_key=SecretStr('paid'),
    )
    assert google_api_key(settings) == 'paid'


def test_dev_falls_back_to_paid_key_when_no_free_key() -> None:
    assert google_api_key(make_settings(google_api_key=SecretStr('paid'))) == 'paid'


async def test_builds_each_provider_with_the_check_in_defaults() -> None:
    async with httpx.AsyncClient() as client:
        google = build_provider(make_settings(google_free_api_key=SecretStr('f')), client)
        openai = build_provider(
            make_settings(llm_provider='openai', openai_api_key=SecretStr('o')),
            client,
        )
        echo = build_provider(make_settings(llm_provider='echo'), client)
    assert isinstance(google, GoogleProvider)
    assert isinstance(openai, OpenAiProvider)
    assert isinstance(echo, EchoProvider)
    defaults = make_settings()
    assert defaults.openai_model == 'gpt-6.2-sol'
    assert defaults.google_free_model == 'gemini-3.1-flash-lite'


@pytest.mark.parametrize('provider', ['openai', 'google'])
async def test_missing_key_fails_at_startup(provider: str) -> None:
    async with httpx.AsyncClient() as client:
        with pytest.raises(LlmError):
            build_provider(make_settings(llm_provider=provider), client)


async def test_no_fallback_by_default() -> None:
    async with httpx.AsyncClient() as client:
        assert build_fallback_provider(make_settings(), client) is None


async def test_fallback_uses_the_paid_google_key_in_production() -> None:
    settings = make_settings(
        environment='production',
        llm_fallback_provider='google',
        google_free_api_key=SecretStr('free'),
        google_api_key=SecretStr('paid'),
    )
    async with httpx.AsyncClient() as client:
        provider = build_fallback_provider(settings, client)
    assert isinstance(provider, GoogleProvider)
    assert provider._api_key == 'paid'  # noqa: SLF001


async def test_fallback_model_is_separate_from_the_local_dev_model() -> None:
    settings = make_settings(
        llm_provider='google',
        llm_fallback_provider='google',
        google_api_key=SecretStr('paid'),
    )
    async with httpx.AsyncClient() as client:
        primary = build_provider(settings, client)
        fallback = build_fallback_provider(settings, client)
    assert isinstance(primary, GoogleProvider)
    assert isinstance(fallback, GoogleProvider)
    assert primary._model == 'gemini-3.1-flash-lite'  # noqa: SLF001
    assert fallback._model == 'gemini-4-hydrogen'  # noqa: SLF001


async def test_production_fallback_refuses_to_start_with_only_the_free_key() -> None:
    settings = make_settings(
        environment='production',
        llm_fallback_provider='google',
        google_free_api_key=SecretStr('free'),
    )
    async with httpx.AsyncClient() as client:
        with pytest.raises(LlmError):
            build_fallback_provider(settings, client)
