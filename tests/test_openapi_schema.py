from app.openapi_schema import OPENAPI_PATH, build_openapi_schema, render_openapi_schema
from tests.conftest import API_PREFIX, API_VERSION


def test_committed_openapi_matches_the_code() -> None:
    committed = OPENAPI_PATH.read_text(encoding='utf-8').replace('\r\n', '\n')
    assert committed == render_openapi_schema(API_VERSION), (
        'run: python -m app.openapi_schema <version>'
    )


def test_every_chat_route_is_documented() -> None:
    paths = build_openapi_schema(API_VERSION)['paths']
    assert set(paths) == {
        '/health',
        f'{API_PREFIX}/model',
        f'{API_PREFIX}/guardrail-stats',
        f'{API_PREFIX}/messages',
        f'{API_PREFIX}/conversations',
        f'{API_PREFIX}/conversations/{{conversation_id}}/messages',
        f'{API_PREFIX}/conversations/{{conversation_id}}',
        f'{API_PREFIX}/conversations/{{conversation_id}}/continue',
    }
