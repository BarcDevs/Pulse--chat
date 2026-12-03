from uuid import uuid4

from httpx import AsyncClient

from app.constants.chat import TITLE_MAX_LENGTH
from app.constants.headers import API_KEY_HEADER, USER_ID_HEADER
from tests.conftest import API_KEY, API_PREFIX

MESSAGES = f'{API_PREFIX}/messages'
CONVERSATIONS = f'{API_PREFIX}/conversations'


async def _start(client: AsyncClient, headers: dict[str, str]) -> str:
    response = await client.post(MESSAGES, json={'content': 'first words'}, headers=headers)
    return str(response.json()['conversation_id'])


async def test_rename_changes_the_title_and_keeps_updated_at(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    url = f'{CONVERSATIONS}/{await _start(client, auth_headers)}'
    before = (await client.get(CONVERSATIONS, headers=auth_headers)).json()['items'][0]
    response = await client.patch(url, json={'title': '  Sleep  '}, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()['title'] == 'Sleep'
    after = (await client.get(CONVERSATIONS, headers=auth_headers)).json()['items'][0]
    assert after == {**before, 'title': 'Sleep'}


async def test_rename_rejects_an_empty_or_too_long_title(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    url = f'{CONVERSATIONS}/{await _start(client, auth_headers)}'
    for title in ('   ', 'x' * (TITLE_MAX_LENGTH + 1)):
        response = await client.patch(url, json={'title': title}, headers=auth_headers)
        assert response.status_code == 422


async def test_rename_of_another_users_chat_is_not_found(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    url = f'{CONVERSATIONS}/{await _start(client, auth_headers)}'
    stranger = {API_KEY_HEADER: API_KEY, USER_ID_HEADER: str(uuid4())}
    response = await client.patch(url, json={'title': 'mine now'}, headers=stranger)
    assert response.status_code == 404
