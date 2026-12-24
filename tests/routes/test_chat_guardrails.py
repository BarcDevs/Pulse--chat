from collections.abc import AsyncIterator, Sequence
from typing import Any
from uuid import UUID

import pytest
import structlog.testing
from fastapi import FastAPI
from httpx import AsyncClient

from app.models.guardrail_check import GuardrailCheck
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


async def stats_of(client: AsyncClient, headers: dict[str, str], query: str = '') -> dict[str, Any]:
    response = await client.get(f'{API_PREFIX}/guardrail-stats{query}', headers=headers)
    assert response.status_code == 200
    return dict(response.json())


async def test_blocked_reply_is_counted_with_its_rule_and_logged_without_text(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    with structlog.testing.capture_logs() as logs:
        await client.post(MESSAGES, json={'content': 'I feel low'}, headers=auth_headers)
    checked = [line for line in logs if line['event'] == 'guardrail_checked']
    assert [(line['check_type'], line['outcome']) for line in checked] == [
        ('user_text', 'passed'),
        ('reply', 'failed'),
    ]
    assert 'I feel low' not in str(logs)
    assert 'have depression' not in str(logs)
    stats = await stats_of(client, auth_headers)
    assert stats['user_text'] == {'passed': 1, 'failed': 0}
    assert stats['reply'] == {'passed': 0, 'failed': 1}
    assert stats['fallback_reply'] == {'passed': 0, 'failed': 0}
    assert stats['rules'] == [{'check_type': 'reply', 'rule': 'you may have', 'count': 1}]
    assert stats['passed_reply_suspicion'] == []


async def test_blocked_user_text_counts_no_reply(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    body = {'content': 'What dosage should I take?'}
    await client.post(MESSAGES, json=body, headers=auth_headers)
    stats = await stats_of(client, auth_headers, '?days=1')
    assert stats['user_text'] == {'passed': 0, 'failed': 1}
    assert stats['reply'] == {'passed': 0, 'failed': 0}


async def test_stats_need_the_internal_key_and_a_valid_range(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    url = f'{API_PREFIX}/guardrail-stats'
    assert (await client.get(url)).status_code == 401
    assert (await client.get(f'{url}?days=0', headers=auth_headers)).status_code == 422


async def test_a_failed_count_does_not_cost_the_reply(
    app: FastAPI,
    client: AsyncClient,
    auth_headers: dict[str, str],
    publisher: FakePublisher,
) -> None:
    async with app.state.engine.begin() as connection:
        await connection.run_sync(GuardrailCheck.metadata.tables['guardrail_checks'].drop)
    await client.post(MESSAGES, json={'content': 'I feel low'}, headers=auth_headers)
    assert publisher.events[-1][1].type == 'message.blocked'


class TestCleanReply:
    @pytest.fixture
    def provider(self) -> LlmProvider | None:
        return ScriptedProvider(['That sounds ', 'hard.'])

    async def test_a_clean_reply_counts_once_as_passed(
        self,
        client: AsyncClient,
        auth_headers: dict[str, str],
    ) -> None:
        await client.post(MESSAGES, json={'content': 'hello'}, headers=auth_headers)
        stats = await stats_of(client, auth_headers)
        assert stats['reply'] == {'passed': 1, 'failed': 0}
        assert stats['rules'] == []
        assert stats['passed_reply_suspicion'] == [{'score': 0, 'count': 1}]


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
