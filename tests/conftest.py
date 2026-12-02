from collections.abc import AsyncIterator
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from app.application import create_application
from app.config.settings import Settings
from app.constants.headers import API_KEY_HEADER, USER_ID_HEADER
from app.db.base import Base
from app.models import conversation, idempotency_key, message  # noqa: F401
from app.providers.llm_provider import LlmProvider
from app.schemas.chat.chat_event_schema import ChatEvent

API_KEY = 'test-key-0123456789'
API_VERSION = 'version'
API_PREFIX = f'/api/{API_VERSION}/chat'


class FakePublisher:
    def __init__(self) -> None:
        self.events: list[tuple[UUID, ChatEvent]] = []

    async def publish(self, user_id: UUID, event: ChatEvent) -> None:
        self.events.append((user_id, event))


@pytest.fixture
def publisher() -> FakePublisher:
    return FakePublisher()


@pytest.fixture
def provider() -> LlmProvider | None:
    return None


@pytest.fixture
def fallback() -> LlmProvider | None:
    return None


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        environment='test',
        chat_internal_api_key=SecretStr(API_KEY),
        database_url='sqlite+aiosqlite:///:memory:',
        redis_url='redis://unused',
        chat_api_version=API_VERSION,
        llm_provider='echo',
        llm_first_token_timeout_seconds=0.05,
    )


@pytest.fixture
async def app(
    settings: Settings,
    publisher: FakePublisher,
    provider: LlmProvider | None,
    fallback: LlmProvider | None,
) -> AsyncIterator[FastAPI]:
    application = create_application(
        settings,
        publisher=publisher,
        provider=provider,
        fallback=fallback,
    )
    async with application.router.lifespan_context(application):
        async with application.state.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        yield application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as http:
        yield http


@pytest.fixture
def user_id() -> UUID:
    return uuid4()


@pytest.fixture
def auth_headers(user_id: UUID) -> dict[str, str]:
    return {API_KEY_HEADER: API_KEY, USER_ID_HEADER: str(user_id)}
