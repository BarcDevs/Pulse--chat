from httpx import AsyncClient

from app.constants.headers import API_KEY_HEADER, USER_ID_HEADER
from tests.conftest import API_KEY

BODY = {'content': 'hello'}


async def test_missing_key_is_401(client: AsyncClient, user_id: object) -> None:
    response = await client.post(
        '/api/v1/chat/messages', json=BODY, headers={USER_ID_HEADER: str(user_id)}
    )
    assert response.status_code == 401
    assert response.json()['error']['code'] == 'unauthorized'


async def test_wrong_key_is_401(client: AsyncClient, user_id: object) -> None:
    headers = {API_KEY_HEADER: 'nope', USER_ID_HEADER: str(user_id)}
    response = await client.post('/api/v1/chat/messages', json=BODY, headers=headers)
    assert response.status_code == 401


async def test_missing_user_is_400(client: AsyncClient) -> None:
    response = await client.post(
        '/api/v1/chat/messages', json=BODY, headers={API_KEY_HEADER: API_KEY}
    )
    assert response.status_code == 400
    assert response.json()['error']['code'] == 'missing_user'


async def test_invalid_user_is_400(client: AsyncClient) -> None:
    headers = {API_KEY_HEADER: API_KEY, USER_ID_HEADER: 'not-a-uuid'}
    response = await client.post('/api/v1/chat/messages', json=BODY, headers=headers)
    assert response.status_code == 400


async def test_key_is_checked_before_body(client: AsyncClient) -> None:
    response = await client.post('/api/v1/chat/messages', json={})
    assert response.status_code == 401
