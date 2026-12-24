import json

import httpx
import pytest

from app.constants.chat import MessageRole
from app.errors.llm_error import LlmError
from app.providers.llm_provider import ProviderMessage
from app.providers.openai_provider import OpenAiProvider
from app.schemas.chat.send_message_schema import ChatContext
from tests.providers.conftest import mock_client, sse_body

HISTORY = [
    ProviderMessage(MessageRole.USER, 'hi'),
    ProviderMessage(MessageRole.ASSISTANT, 'hello'),
    ProviderMessage(MessageRole.USER, 'how are you'),
]


def make_provider(client: httpx.AsyncClient) -> OpenAiProvider:
    return OpenAiProvider(client, 'sk-test', 'gpt-6.1-sol', 'https://api.test/v1', 1000, 'low')


def chunk(text: str | None = None, finish: str | None = None) -> dict[str, object]:
    delta = {'content': text} if text is not None else {}
    return {'choices': [{'delta': delta, 'finish_reason': finish}]}


async def collect(provider: OpenAiProvider) -> list[str]:
    return [piece async for piece in provider.stream_reply(HISTORY, ChatContext())]


async def test_streams_text_chunks_and_sends_expected_request() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        body = sse_body(chunk(''), chunk('Hel'), chunk('lo'), chunk(None, 'stop'), done=True)
        return httpx.Response(200, content=body)

    async with mock_client(handler) as client:
        assert await collect(make_provider(client)) == ['Hel', 'lo']
    request = seen[0]
    sent = json.loads(request.content)
    assert str(request.url) == 'https://api.test/v1/chat/completions'
    assert request.headers['Authorization'] == 'Bearer sk-test'
    assert sent['model'] == 'gpt-6.1-sol'
    assert sent['stream'] is True
    assert sent['max_completion_tokens'] == 1000
    assert sent['reasoning_effort'] == 'low'
    assert [item['role'] for item in sent['messages']] == ['system', 'user', 'assistant', 'user']
    assert sent['messages'][-1]['content'] == 'how are you'


async def test_cut_off_reply_raises_after_streamed_text() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=sse_body(chunk('part'), chunk(None, 'length')))

    pieces: list[str] = []
    async with mock_client(handler) as client:
        with pytest.raises(LlmError):
            async for piece in make_provider(client).stream_reply(HISTORY, ChatContext()):
                pieces.append(piece)
    assert pieces == ['part']


async def test_http_error_raises_llm_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={'error': {'message': 'bad key'}})

    async with mock_client(handler) as client:
        with pytest.raises(LlmError, match='401'):
            await collect(make_provider(client))


async def test_complete_joins_the_stream_with_the_given_system_prompt() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=sse_body(chunk('I'), chunk('L'), done=True))

    async with mock_client(handler) as client:
        assert await make_provider(client).complete('classify this', 'Tel Aviv') == 'IL'
    sent = json.loads(seen[0].content)
    assert sent['messages'] == [
        {'role': 'system', 'content': 'classify this'},
        {'role': 'user', 'content': 'Tel Aviv'},
    ]
