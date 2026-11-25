from uuid import uuid4

import pytest
from httpx import AsyncClient
from pydantic import SecretStr

from app.config.settings import Settings
from app.constants.headers import API_KEY_HEADER, USER_ID_HEADER
from app.constants.idempotency import MAX_IDEMPOTENCY_KEY_LENGTH
from app.middlewares.trace_context import parse_trace_id
from tests.conftest import API_KEY, API_PREFIX, API_VERSION, FakePublisher

MESSAGES = f'{API_PREFIX}/messages'
CONVERSATIONS = f'{API_PREFIX}/conversations'
TRACEPARENT = '00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01'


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
        rate_limit_messages=3,
        rate_limit_window_seconds=60,
    )


async def test_same_idempotency_key_returns_the_first_response_and_one_reply(
    client: AsyncClient,
    auth_headers: dict[str, str],
    publisher: FakePublisher,
) -> None:
    headers = {**auth_headers, 'Idempotency-Key': 'retry-1'}
    first = await client.post(MESSAGES, json={'content': 'hello'}, headers=headers)
    events_after_first = len(publisher.events)
    second = await client.post(MESSAGES, json={'content': 'hello'}, headers=headers)
    assert first.status_code == second.status_code == 202
    assert first.json() == second.json()
    assert len(publisher.events) == events_after_first
    listing = (await client.get(CONVERSATIONS, headers=auth_headers)).json()['items']
    assert len(listing) == 1
    url = f'{CONVERSATIONS}/{first.json()["conversation_id"]}/messages'
    assert len((await client.get(url, headers=auth_headers)).json()['items']) == 2


async def test_a_new_idempotency_key_sends_a_new_message(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    first = await client.post(
        MESSAGES,
        json={'content': 'one'},
        headers={**auth_headers, 'Idempotency-Key': 'a'},
    )
    second = await client.post(
        MESSAGES,
        json={'content': 'two'},
        headers={**auth_headers, 'Idempotency-Key': 'b'},
    )
    assert first.json()['message_id'] != second.json()['message_id']


async def test_idempotency_keys_are_scoped_to_the_user(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    other = {API_KEY_HEADER: API_KEY, USER_ID_HEADER: str(uuid4()), 'Idempotency-Key': 'same'}
    mine = {**auth_headers, 'Idempotency-Key': 'same'}
    first = await client.post(MESSAGES, json={'content': 'x'}, headers=mine)
    second = await client.post(MESSAGES, json={'content': 'x'}, headers=other)
    assert first.json()['conversation_id'] != second.json()['conversation_id']


async def test_too_long_idempotency_key_is_422(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    headers = {**auth_headers, 'Idempotency-Key': 'k' * (MAX_IDEMPOTENCY_KEY_LENGTH + 1)}
    response = await client.post(MESSAGES, json={'content': 'x'}, headers=headers)
    assert response.status_code == 422


async def test_delete_all_removes_only_this_users_history(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    stranger = {API_KEY_HEADER: API_KEY, USER_ID_HEADER: str(uuid4())}
    await client.post(MESSAGES, json={'content': 'mine 1'}, headers=auth_headers)
    await client.post(
        MESSAGES,
        json={'content': 'mine 2'},
        headers={**auth_headers, 'Idempotency-Key': 'gone'},
    )
    await client.post(MESSAGES, json={'content': 'theirs'}, headers=stranger)
    assert (await client.delete(CONVERSATIONS, headers=auth_headers)).status_code == 204
    assert (await client.get(CONVERSATIONS, headers=auth_headers)).json()['items'] == []
    assert len((await client.get(CONVERSATIONS, headers=stranger)).json()['items']) == 1
    again = await client.post(
        MESSAGES,
        json={'content': 'fresh'},
        headers={**auth_headers, 'Idempotency-Key': 'gone'},
    )
    assert again.status_code == 202
    assert len((await client.get(CONVERSATIONS, headers=auth_headers)).json()['items']) == 1


async def test_rate_limit_returns_429_with_retry_after_and_is_per_user(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    for _ in range(3):
        assert (
            await client.post(MESSAGES, json={'content': 'x'}, headers=auth_headers)
        ).status_code == 202
    blocked = await client.post(MESSAGES, json={'content': 'x'}, headers=auth_headers)
    assert blocked.status_code == 429
    assert blocked.json()['error']['code'] == 'rate_limited'
    assert 1 <= int(blocked.headers['Retry-After']) <= 60
    other = {API_KEY_HEADER: API_KEY, USER_ID_HEADER: str(uuid4())}
    assert (await client.post(MESSAGES, json={'content': 'x'}, headers=other)).status_code == 202


async def test_reads_are_not_rate_limited(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    for _ in range(6):
        assert (await client.get(CONVERSATIONS, headers=auth_headers)).status_code == 200


async def test_traceparent_is_echoed_back(client: AsyncClient) -> None:
    response = await client.get('/health', headers={'traceparent': TRACEPARENT})
    assert response.headers['traceparent'] == TRACEPARENT
    assert 'traceparent' not in (await client.get('/health')).headers


@pytest.mark.parametrize(
    ('value', 'expected'),
    [
        (TRACEPARENT, '4bf92f3577b34da6a3ce929d0e0e4736'),
        (None, None),
        ('garbage', None),
        ('00-' + '0' * 32 + '-00f067aa0ba902b7-01', None),
        ('00-4bf92f3577b34da6a3ce929d0e0e4736-short-01', None),
    ],
)
def test_parse_trace_id(value: str | None, expected: str | None) -> None:
    assert parse_trace_id(value) == expected
