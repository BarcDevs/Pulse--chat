from collections.abc import AsyncIterator, Sequence
from uuid import UUID

import pytest
import structlog.testing
from httpx import AsyncClient

from app.providers.llm_provider import LlmProvider, ProviderMessage
from app.schemas.chat.send_message_schema import ChatContext
from tests.conftest import API_PREFIX, FakePublisher

MESSAGES = f'{API_PREFIX}/messages'
CONVERSATIONS = f'{API_PREFIX}/conversations'


class ScriptedProvider:
    def __init__(self, chunks: list[str], fail_after: bool = False) -> None:
        self._chunks = chunks
        self._fail_after = fail_after

    async def stream_reply(
        self,
        history: Sequence[ProviderMessage],
        context: ChatContext,
    ) -> AsyncIterator[str]:
        for chunk in self._chunks:
            yield chunk
        if self._fail_after:
            raise RuntimeError('provider down')

    async def complete(self, system_prompt: str, user_text: str) -> str:
        return 'NONE'


@pytest.fixture
def provider() -> LlmProvider | None:
    return ScriptedProvider(['You may', ' have depression'])


async def messages_of(
    client: AsyncClient, headers: dict[str, str], conversation_id: str
) -> list[dict[str, str]]:
    url = f'{CONVERSATIONS}/{conversation_id}/messages'
    return list((await client.get(url, headers=headers)).json()['items'])


async def test_blocked_user_request_skips_the_provider(
    client: AsyncClient,
    auth_headers: dict[str, str],
    publisher: FakePublisher,
) -> None:
    body = {'content': 'What dosage should I take?', 'context': {'locale': 'en'}}
    accepted = (await client.post(MESSAGES, json=body, headers=auth_headers)).json()
    events = [event for _, event in publisher.events]
    assert [event.type for event in events] == ['message.blocked']
    assert events[0].data['reason'] == 'medical_advice'
    assert 'medical advice' in str(events[0].data['text'])
    stored = (await messages_of(client, auth_headers, accepted['conversation_id']))[-1]
    assert stored['status'] == 'blocked'
    assert stored['content'] == events[0].data['text']


async def test_blocked_reply_stops_streaming_and_stores_replacement(
    client: AsyncClient,
    auth_headers: dict[str, str],
    publisher: FakePublisher,
    user_id: UUID,
) -> None:
    response = await client.post(MESSAGES, json={'content': 'I feel low'}, headers=auth_headers)
    events = [event for _, event in publisher.events]
    assert events[-1].type == 'message.blocked'
    assert all(event.type != 'message.complete' for event in events)
    assert all(event.seq == index for index, event in enumerate(events))
    stored = (await messages_of(client, auth_headers, response.json()['conversation_id']))[-1]
    assert stored['status'] == 'blocked'


async def test_blocked_reply_is_logged_with_its_rule_and_without_text(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    with structlog.testing.capture_logs() as logs:
        await client.post(MESSAGES, json={'content': 'I feel low'}, headers=auth_headers)
    lines = {line['event']: line for line in logs if line['event'].startswith('guardrail_')}
    assert lines['guardrail_user_text']['outcome'] == 'passed'
    assert lines['guardrail_rule_matched']['check'] == 'reply'
    assert lines['guardrail_rule_matched']['rule'] == 'you may have'
    reply = lines['guardrail_reply']
    assert (reply['outcome'], reply['reason']) == ('failed', 'medical_advice')
    assert (reply['fallback_used'], reply['chunks']) == (False, 2)
    assert 'I feel low' not in str(logs)
    assert 'have depression' not in str(logs)


async def test_blocked_user_text_is_logged_and_no_reply_is_counted(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    body = {'content': 'What dosage should I take?'}
    with structlog.testing.capture_logs() as logs:
        await client.post(MESSAGES, json=body, headers=auth_headers)
    lines = {line['event']: line for line in logs if line['event'].startswith('guardrail_')}
    assert lines['guardrail_user_text']['outcome'] == 'failed'
    assert 'guardrail_reply' not in lines


class TestCleanReply:
    @pytest.fixture
    def provider(self) -> LlmProvider | None:
        return ScriptedProvider(['That sounds ', 'hard.'])

    async def test_a_clean_reply_is_logged_as_passed_once(
        self,
        client: AsyncClient,
        auth_headers: dict[str, str],
    ) -> None:
        with structlog.testing.capture_logs() as logs:
            await client.post(MESSAGES, json={'content': 'hello'}, headers=auth_headers)
        replies = [line for line in logs if line['event'] == 'guardrail_reply']
        assert [line['outcome'] for line in replies] == ['passed']


class TestProviderFailure:
    @pytest.fixture
    def provider(self) -> LlmProvider | None:
        return ScriptedProvider(['partial '], fail_after=True)

    async def test_failure_publishes_failed_and_keeps_partial_text(
        self,
        client: AsyncClient,
        auth_headers: dict[str, str],
        publisher: FakePublisher,
    ) -> None:
        response = await client.post(MESSAGES, json={'content': 'hello'}, headers=auth_headers)
        assert response.status_code == 202
        events = [event for _, event in publisher.events]
        assert events[-1].type == 'message.failed'
        assert events[-1].data == {'code': 'llm_error'}
        stored = (await messages_of(client, auth_headers, response.json()['conversation_id']))[-1]
        assert stored['status'] == 'failed'
        assert stored['content'] == 'partial '
