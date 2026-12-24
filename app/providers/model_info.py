from app.config.settings import Settings
from app.schemas.chat.model_schema import ModelInfoOut, ModelRef

ECHO_MODEL = 'echo'


def primary_model(settings: Settings) -> ModelRef:
    # Mirrors build_provider: which model the primary provider calls.
    if settings.llm_provider == 'openai':
        return ModelRef(provider='openai', model=settings.openai_model)
    if settings.llm_provider == 'echo':
        return ModelRef(provider='echo', model=ECHO_MODEL)
    return ModelRef(provider='google', model=settings.google_free_model)


def describe_models(settings: Settings) -> ModelInfoOut:
    # Mirrors build_fallback_provider: the only fallback is Google, or none.
    fallback = (
        ModelRef(provider=settings.llm_fallback_provider, model=settings.google_fallback_model)
        if settings.llm_fallback_provider
        else None
    )
    return ModelInfoOut(primary=primary_model(settings), fallback=fallback)
