from httpx import AsyncClient

from app.constants.headers import API_KEY_HEADER
from tests.conftest import API_KEY, API_PREFIX

MODEL = f'{API_PREFIX}/model'


async def test_model_needs_the_internal_key(client: AsyncClient) -> None:
    response = await client.get(MODEL)
    assert response.status_code == 401


async def test_model_needs_no_user(client: AsyncClient) -> None:
    response = await client.get(MODEL, headers={API_KEY_HEADER: API_KEY})
    assert response.status_code == 200
    assert response.json() == {
        'primary': {'provider': 'echo', 'model': 'echo'},
        'fallback': None,
    }
