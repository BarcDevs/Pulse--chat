import asyncio
from collections.abc import AsyncIterator, Sequence

import pytest
from httpx import AsyncClient

from app.errors.llm_error import LlmError
from app.providers.llm_provider import LlmProvider, ProviderMessage
from app.schemas.chat.send_message_schema import ChatContext
from tests.conftest import API_PREFIX, FakePublisher

MESSAGES = f'{API_PREFIX}/messages'
CONVERSATIONS = f'{API_PREFIX}/conversations'
FALLBACK_TEXT = 'Backup answer'


class ScriptedModel:
    def __init__(
        self,
        chunks: list[str],
        error: Exception | None = None,
        delay: float = 0.0,
    ) -> None:
        self._chunks = chunks
        self._error = error
        self._delay = delay
        self.calls = 0

    async def stream_reply(
        self,
        history: Sequence[ProviderMessage],
        context: ChatContext,
    ) -> AsyncIterator[str]:
        self.calls += 1
        await asyncio.sleep(self._delay)
        for chunk in self._chunks:
            yield chunk
        if self._error is not None:
            raise self._error

    async def complete(self, system_prompt: str, user_text: str) -> str:
        return 'NONE'


@pytest.fixture
def fallback_model() -> ScriptedModel:
    return ScriptedModel([FALLBACK_TEXT])


@pytest.fixture
def fallback(fallback_model: ScriptedModel) -> LlmProvider | None:
    return fallback_model


async def send(client: AsyncClient, headers: dict[str, str]) -> str:
    response = await client.post(MESSAGES, json={'content': 'Hi'}, headers=headers)
    return str(response.json()['conversation_id'])


def complete_event(publisher: FakePublisher) -> dict[str, object]:
    events = [event for _, event in publisher.events if event.type == 'message.complete']
    assert len(events) == 1
    return dict(events[0].data)


async def stored_reply(
    client: AsyncClient,
    headers: dict[str, str],
    conversation_id: str,
) -> dict[str, object]:
    url = f'{CONVERSATIONS}/{conversation_id}/messages'
    return dict((await client.get(url, headers=headers)).json()['items'][-1])


class TestPrimaryWorks:
    @pytest.fixture
    def provider(self) -> LlmProvider | None:
        return ScriptedModel(['Main answer'])

    async def test_fallback_is_not_called_and_the_flag_is_false(
        self,
        client: AsyncClient,
        auth_headers: dict[str, str],
        publisher: FakePublisher,
        fallback_model: ScriptedModel,
    ) -> None:
        conversation_id = await send(client, auth_headers)
        assert fallback_model.calls == 0
        assert complete_event(publisher)['fallback_used'] is False
        assert (await stored_reply(client, auth_headers, conversation_id))['fallback_used'] is False


class TestPrimaryFailsBeforeAnyText:
    @pytest.fixture
    def provider(self) -> LlmProvider | None:
        return ScriptedModel([], LlmError('boom'))

    async def test_fallback_answers_and_the_reply_is_flagged(
        self,
        client: AsyncClient,
        auth_headers: dict[str, str],
        publisher: FakePublisher,
    ) -> None:
        conversation_id = await send(client, auth_headers)
        data = complete_event(publisher)
        assert data['text'] == FALLBACK_TEXT
        assert data['fallback_used'] is True
        stored = await stored_reply(client, auth_headers, conversation_id)
        assert stored['status'] == 'complete'
        assert stored['content'] == FALLBACK_TEXT
        assert stored['fallback_used'] is True


class TestPrimaryFailsMidStream:
    @pytest.fixture
    def provider(self) -> LlmProvider | None:
        return ScriptedModel(['Half an ans'], LlmError('cut off'))

    async def test_fallback_restarts_and_the_complete_text_is_only_the_fallbacks(
        self,
        client: AsyncClient,
        auth_headers: dict[str, str],
        publisher: FakePublisher,
    ) -> None:
        await send(client, auth_headers)
        events = [event for _, event in publisher.events]
        deltas = [event.data['text'] for event in events if event.type == 'message.delta']
        assert deltas == ['Half an ans', FALLBACK_TEXT]
        assert [event.seq for event in events] == [0, 1, 2]
        data = complete_event(publisher)
        assert data['text'] == FALLBACK_TEXT
        assert data['fallback_used'] is True


class TestPrimaryTooSlowToStart:
    @pytest.fixture
    def provider(self) -> LlmProvider | None:
        return ScriptedModel(['Too late'], delay=1.0)

    async def test_fallback_answers_after_the_first_token_deadline(
        self,
        client: AsyncClient,
        auth_headers: dict[str, str],
        publisher: FakePublisher,
    ) -> None:
        await send(client, auth_headers)
        data = complete_event(publisher)
        assert data['text'] == FALLBACK_TEXT
        assert data['fallback_used'] is True


class TestPrimaryReturnsNothing:
    @pytest.fixture
    def provider(self) -> LlmProvider | None:
        return ScriptedModel([])

    async def test_an_empty_reply_counts_as_a_failure(
        self,
        client: AsyncClient,
        auth_headers: dict[str, str],
        publisher: FakePublisher,
    ) -> None:
        await send(client, auth_headers)
        assert complete_event(publisher)['fallback_used'] is True


class TestBothFail:
    @pytest.fixture
    def provider(self) -> LlmProvider | None:
        return ScriptedModel([], LlmError('main down'))

    @pytest.fixture
    def fallback(self) -> LlmProvider | None:
        return ScriptedModel([], LlmError('backup down'))

    async def test_the_reply_fails_like_it_does_without_a_fallback(
        self,
        client: AsyncClient,
        auth_headers: dict[str, str],
        publisher: FakePublisher,
    ) -> None:
        conversation_id = await send(client, auth_headers)
        assert [event.type for _, event in publisher.events] == ['message.failed']
        assert (await stored_reply(client, auth_headers, conversation_id))['status'] == 'failed'


class TestBlockedReplyIsNotRetried:
    @pytest.fixture
    def provider(self) -> LlmProvider | None:
        return ScriptedModel(['You may', ' have depression'])

    async def test_a_guardrail_block_never_goes_to_the_fallback(
        self,
        client: AsyncClient,
        auth_headers: dict[str, str],
        publisher: FakePublisher,
        fallback_model: ScriptedModel,
    ) -> None:
        await send(client, auth_headers)
        assert publisher.events[-1][1].type == 'message.blocked'
        assert fallback_model.calls == 0
