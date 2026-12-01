from collections.abc import AsyncIterator, Sequence

import pytest
from httpx import AsyncClient

from app.constants.suggestions import SUGGESTION_PROMPT
from app.providers.llm_provider import LlmProvider, ProviderMessage
from app.schemas.chat.send_message_schema import ChatContext
from tests.conftest import API_PREFIX, FakePublisher

MESSAGES = f'{API_PREFIX}/messages'
CONVERSATIONS = f'{API_PREFIX}/conversations'
CHIPS_PREFIX = SUGGESTION_PROMPT[:20]


class ChipsProvider:
    def __init__(self, chips_answer: str | Exception) -> None:
        self._chips_answer = chips_answer

    async def stream_reply(
        self,
        history: Sequence[ProviderMessage],
        context: ChatContext,
    ) -> AsyncIterator[str]:
        yield 'Glad you wrote.'

    async def complete(self, system_prompt: str, user_text: str) -> str:
        if not system_prompt.startswith(CHIPS_PREFIX):
            return 'NONE'
        if isinstance(self._chips_answer, Exception):
            raise self._chips_answer
        return self._chips_answer


class TestWithChips:
    @pytest.fixture
    def provider(self) -> LlmProvider | None:
        return ChipsProvider('["Tell me more", "I want to try it", "Tell me more", "x"]')

    async def test_complete_event_and_stored_message_carry_the_chips(
        self,
        client: AsyncClient,
        auth_headers: dict[str, str],
        publisher: FakePublisher,
    ) -> None:
        response = await client.post(MESSAGES, json={'content': 'Hi'}, headers=auth_headers)
        complete = [event for _, event in publisher.events if event.type == 'message.complete'][0]
        assert complete.data['suggestions'] == ['Tell me more', 'I want to try it', 'x']
        url = f'{CONVERSATIONS}/{response.json()["conversation_id"]}/messages'
        items = (await client.get(url, headers=auth_headers)).json()['items']
        assert items[0]['suggestions'] is None
        assert items[-1]['suggestions'] == ['Tell me more', 'I want to try it', 'x']


class TestChipsFail:
    @pytest.fixture
    def provider(self) -> LlmProvider | None:
        return ChipsProvider(RuntimeError('model down'))

    async def test_reply_still_completes_without_chips(
        self,
        client: AsyncClient,
        auth_headers: dict[str, str],
        publisher: FakePublisher,
    ) -> None:
        response = await client.post(MESSAGES, json={'content': 'Hi'}, headers=auth_headers)
        complete = [event for _, event in publisher.events if event.type == 'message.complete'][0]
        assert 'suggestions' not in complete.data
        url = f'{CONVERSATIONS}/{response.json()["conversation_id"]}/messages'
        items = (await client.get(url, headers=auth_headers)).json()['items']
        assert items[-1]['status'] == 'complete'
        assert items[-1]['suggestions'] is None
