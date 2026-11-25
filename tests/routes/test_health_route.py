from httpx import AsyncClient


async def test_health_needs_no_auth(client: AsyncClient) -> None:
    response = await client.get('/health')
    assert response.status_code == 200
    assert response.json() == {'status': 'ok'}


async def test_health_echoes_request_id(client: AsyncClient) -> None:
    response = await client.get('/health', headers={'X-Request-ID': 'abc'})
    assert response.headers['X-Request-ID'] == 'abc'
