import json

import httpx
import pytest

from app.constants.chat import MessageRole
from app.errors.llm_error import LlmError
from app.providers.google_provider import GoogleProvider
from app.providers.llm_provider import ProviderMessage
from app.schemas.chat.send_message_schema import ChatContext
from tests.providers.conftest import mock_client, sse_body

HISTORY = [
    ProviderMessage(MessageRole.USER, 'hi'),
    ProviderMessage(MessageRole.ASSISTANT, 'hello'),
    ProviderMessage(MessageRole.USER, 'how are you'),
]


def make_provider(client: httpx.AsyncClient) -> GoogleProvider:
    return GoogleProvider(client, 'g-key', 'gemini-3.1-flash-lite', 1000, 0.7)


def candidate(text: str, finish: str | None = None) -> dict[str, object]:
    body: dict[str, object] = {'content': {'parts': [{'text': text}]}}
    if finish:
        body['finishReason'] = finish
    return {'candidates': [body]}


async def test_streams_text_and_sends_expected_request() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=sse_body(candidate('Hel'), candidate('lo', 'STOP')))

    async with mock_client(handler) as client:
        pieces = [p async for p in make_provider(client).stream_reply(HISTORY, ChatContext())]
    assert pieces == ['Hel', 'lo']
    request = seen[0]
    sent = json.loads(request.content)
    assert request.url.path == '/v1beta/models/gemini-3.1-flash-lite:streamGenerateContent'
    assert request.url.params['alt'] == 'sse'
    assert request.headers['x-goog-api-key'] == 'g-key'
    assert 'key=' not in str(request.url)
    assert [item['role'] for item in sent['contents']] == ['user', 'model', 'user']
    assert sent['generationConfig'] == {'maxOutputTokens': 1000, 'temperature': 0.7}
    assert 'Pulse' in sent['systemInstruction']['parts'][0]['text']


async def test_sends_the_thinking_level_when_set() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=sse_body(candidate('ok', 'STOP')))

    async with mock_client(handler) as client:
        provider = GoogleProvider(client, 'g-key', 'gemini-4-hydrogen', 2000, 0.7, 'low')
        await provider.complete('system', 'hi')
    assert json.loads(seen[0].content)['generationConfig'] == {
        'maxOutputTokens': 2000,
        'temperature': 0.7,
        'thinkingConfig': {'thinkingLevel': 'low'},
    }


async def test_max_tokens_raises() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=sse_body(candidate('cut', 'MAX_TOKENS')))

    async with mock_client(handler) as client:
        with pytest.raises(LlmError):
            _ = [p async for p in make_provider(client).stream_reply(HISTORY, ChatContext())]


async def test_http_error_raises_llm_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={'error': {'message': 'quota'}})

    async with mock_client(handler) as client:
        with pytest.raises(LlmError, match='429'):
            _ = [p async for p in make_provider(client).stream_reply(HISTORY, ChatContext())]


async def test_complete_joins_the_stream_with_the_given_system_prompt() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=sse_body(candidate('I'), candidate('L', 'STOP')))

    async with mock_client(handler) as client:
        assert await make_provider(client).complete('classify this', 'Tel Aviv') == 'IL'
    sent = json.loads(seen[0].content)
    assert sent['systemInstruction']['parts'][0]['text'] == 'classify this'
    assert sent['contents'] == [{'role': 'user', 'parts': [{'text': 'Tel Aviv'}]}]
