from app.config.settings import Settings
from app.providers.model_info import describe_models


def test_openai_primary_with_google_fallback(settings: Settings) -> None:
    configured = settings.model_copy(
        update={
            'llm_provider': 'openai',
            'openai_model': 'gpt-6.2-sol',
            'llm_fallback_provider': 'google',
        }
    )
    info = describe_models(configured)
    assert (info.primary.provider, info.primary.model) == ('openai', 'gpt-6.2-sol')
    assert info.fallback is not None
    assert (info.fallback.provider, info.fallback.model) == ('google', configured.google_free_model)


def test_google_primary_without_fallback(settings: Settings) -> None:
    configured = settings.model_copy(update={'llm_provider': 'google'})
    info = describe_models(configured)
    assert info.primary.provider == 'google'
    assert info.fallback is None
