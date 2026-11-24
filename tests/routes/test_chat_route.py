from uuid import UUID, uuid4

from httpx import AsyncClient

from app.constants.chat import MAX_MESSAGE_LENGTH
from app.constants.headers import API_KEY_HEADER, USER_ID_HEADER
from tests.conftest import API_KEY, API_PREFIX, FakePublisher

MESSAGES = f'{API_PREFIX}/messages'
CONVERSATIONS = f'{API_PREFIX}/conversations'


async def send(client: AsyncClient, headers: dict[str, str], **body: object) -> dict[str, str]:
    response = await client.post(MESSAGES, json={'content': 'hi there', **body}, headers=headers)
    assert response.status_code == 202
    return dict(response.json())


async def test_send_returns_202_and_publishes_reply(
    client: AsyncClient,
    auth_headers: dict[str, str],
    publisher: FakePublisher,
    user_id: UUID,
) -> None:
    accepted = await send(client, auth_headers)
    assert accepted['status'] == 'accepted'
    types = [event.type for _, event in publisher.events]
    assert types[-1] == 'message.complete'
    assert set(types[:-1]) == {'message.delta'}
    assert all(target == user_id for target, _ in publisher.events)
    assert [event.seq for _, event in publisher.events] == list(range(len(types)))
    assert publisher.events[-1][1].data['text'] == 'Echo: hi there'
    assert publisher.events[-1][1].conversation_id == UUID(accepted['conversation_id'])


async def test_history_is_stored_in_order(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    accepted = await send(client, auth_headers)
    await send(client, auth_headers, conversation_id=accepted['conversation_id'], content='again')
    url = f'{CONVERSATIONS}/{accepted["conversation_id"]}/messages'
    items = (await client.get(url, headers=auth_headers)).json()['items']
    assert [(item['role'], item['content']) for item in items] == [
        ('user', 'hi there'),
        ('assistant', 'Echo: hi there'),
        ('user', 'again'),
        ('assistant', 'Echo: again'),
    ]
    assert all(item['status'] == 'complete' for item in items)


async def test_conversation_title_and_listing(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    await send(client, auth_headers, content='first topic')
    await send(client, auth_headers, content='second topic')
    items = (await client.get(CONVERSATIONS, headers=auth_headers)).json()['items']
    assert [item['title'] for item in items] == ['second topic', 'first topic']


async def test_pagination_walks_all_conversations(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    for index in range(3):
        await send(client, auth_headers, content=f'topic {index}')
    seen: list[str] = []
    cursor: str | None = None
    for _ in range(5):
        params: dict[str, str | int] = {'limit': 2}
        if cursor:
            params['cursor'] = cursor
        page = (await client.get(CONVERSATIONS, params=params, headers=auth_headers)).json()
        seen += [item['title'] for item in page['items']]
        cursor = page['next_cursor']
        if cursor is None:
            break
    assert seen == ['topic 2', 'topic 1', 'topic 0']


async def test_invalid_cursor_is_422(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    response = await client.get(CONVERSATIONS, params={'cursor': 'garbage'}, headers=auth_headers)
    assert response.status_code == 422
    assert response.json()['error']['code'] == 'validation_error'


async def test_other_users_conversation_is_404(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    accepted = await send(client, auth_headers)
    stranger = {API_KEY_HEADER: API_KEY, USER_ID_HEADER: str(uuid4())}
    url = f'{CONVERSATIONS}/{accepted["conversation_id"]}/messages'
    assert (await client.get(url, headers=stranger)).status_code == 404
    assert (
        await client.delete(f'{CONVERSATIONS}/{accepted["conversation_id"]}', headers=stranger)
    ).status_code == 404
    reply = await client.post(
        MESSAGES,
        json={'content': 'x', 'conversation_id': accepted['conversation_id']},
        headers=stranger,
    )
    assert reply.status_code == 404
    assert (await client.get(CONVERSATIONS, headers=stranger)).json()['items'] == []


async def test_delete_removes_conversation_and_messages(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    accepted = await send(client, auth_headers)
    url = f'{CONVERSATIONS}/{accepted["conversation_id"]}'
    assert (await client.delete(url, headers=auth_headers)).status_code == 204
    assert (await client.get(f'{url}/messages', headers=auth_headers)).status_code == 404
    assert (await client.get(CONVERSATIONS, headers=auth_headers)).json()['items'] == []


async def test_empty_and_too_long_content_is_422(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    for content in ('   ', 'x' * (MAX_MESSAGE_LENGTH + 1)):
        response = await client.post(MESSAGES, json={'content': content}, headers=auth_headers)
        assert response.status_code == 422
        assert response.json()['error']['request_id']


async def test_unknown_conversation_on_send_is_404(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    response = await client.post(
        MESSAGES,
        json={'content': 'x', 'conversation_id': str(uuid4())},
        headers=auth_headers,
    )
    assert response.status_code == 404
