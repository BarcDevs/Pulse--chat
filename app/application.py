import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from redis.asyncio import Redis

from app.config.logging import configure_logging
from app.config.settings import Settings
from app.db.chat_store import build_chat_store_factory
from app.db.engine import create_engine, create_session_factory
from app.errors.handlers import register_error_handlers
from app.guardrails.guardrail import Guardrail
from app.guardrails.keyword_guardrail import KeywordGuardrail
from app.middlewares.request_id import attach_request_id
from app.providers.llm_provider import LlmProvider
from app.providers.provider_factory import build_fallback_provider, build_provider
from app.publishers.event_publisher import EventPublisher
from app.publishers.redis_event_publisher import RedisEventPublisher
from app.ratelimit.rate_limiter import RateLimiter
from app.ratelimit.rate_limiter_factory import build_rate_limiter
from app.routes import chat_route, guardrail_route, health_route
from app.services.chat_service import ChatService
from app.services.guardrail_log_service import GuardrailLogService
from app.services.reply_service import ReplyService
from app.services.stale_reply_reaper import StaleReplyReaper
from app.services.summary_service import SummaryService


def create_application(
    settings: Settings,
    publisher: EventPublisher | None = None,
    provider: LlmProvider | None = None,
    fallback: LlmProvider | None = None,
    guardrail: Guardrail | None = None,
    rate_limiter: RateLimiter | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings.log_level)
        engine = create_engine(settings)
        session_factory = create_session_factory(engine)
        open_store = build_chat_store_factory(session_factory)
        redis_client: Redis | None = None
        event_publisher = publisher
        if event_publisher is None:
            redis_client = Redis.from_url(
                settings.redis_url,
                password=settings.redis_password.get_secret_value()
                if settings.redis_password
                else None,
                decode_responses=True,
            )
            event_publisher = RedisEventPublisher(redis_client)
        app.state.settings = settings
        app.state.engine = engine
        app.state.session_factory = session_factory
        llm_client = httpx.AsyncClient(timeout=settings.llm_timeout_seconds)
        main_provider = provider or build_provider(settings, llm_client)
        spare_provider = fallback or build_fallback_provider(settings, llm_client)
        reply_guardrail = guardrail or KeywordGuardrail()
        summaries = SummaryService(
            [item for item in (main_provider, spare_provider) if item],
            reply_guardrail,
        )
        app.state.chat_service = ChatService(open_store, summaries)
        app.state.guardrail_log = GuardrailLogService(open_store)
        app.state.rate_limiter = rate_limiter or build_rate_limiter(settings, redis_client)
        app.state.reply_service = ReplyService(
            open_store,
            main_provider,
            event_publisher,
            reply_guardrail,
            spare_provider,
            settings.llm_first_token_timeout_seconds,
        )
        reaper = asyncio.create_task(StaleReplyReaper(open_store).run())
        yield
        reaper.cancel()
        await asyncio.gather(reaper, return_exceptions=True)
        await llm_client.aclose()
        if redis_client is not None:
            await redis_client.aclose()
        await engine.dispose()

    is_production = settings.environment == 'production'
    app = FastAPI(
        title='Pulse Chat',
        lifespan=lifespan,
        docs_url=None if is_production else '/docs',
        openapi_url=None if is_production else '/openapi.json',
        redoc_url=None,
    )
    app.middleware('http')(attach_request_id)
    register_error_handlers(app)
    app.include_router(health_route.router)
    app.include_router(chat_route.router, prefix=settings.chat_api_prefix)
    app.include_router(guardrail_route.router, prefix=settings.chat_api_prefix)
    return app
