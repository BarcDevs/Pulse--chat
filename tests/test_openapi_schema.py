from app.openapi_schema import OPENAPI_PATH, build_openapi_schema, render_openapi_schema
from tests.conftest import API_PREFIX


def test_committed_openapi_matches_the_code() -> None:
    committed = OPENAPI_PATH.read_text(encoding='utf-8').replace('\r\n', '\n')
    assert committed == render_openapi_schema(API_PREFIX), (
        'run: python -m app.openapi_schema /api/v1/chat'
    )


def test_every_chat_route_is_documented() -> None:
    paths = build_openapi_schema(API_PREFIX)['paths']
    assert set(paths) == {
        '/health',
        f'{API_PREFIX}/messages',
        f'{API_PREFIX}/conversations',
        f'{API_PREFIX}/conversations/{{conversation_id}}/messages',
        f'{API_PREFIX}/conversations/{{conversation_id}}',
    }
