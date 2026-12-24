from collections.abc import AsyncIterator, Sequence

import httpx
import structlog

from app.constants.chat import MessageRole
from app.errors.llm_error import LlmError
from app.providers.llm_provider import ProviderMessage
from app.providers.prompt_builder import build_system_prompt
from app.providers.sse_stream import iter_sse_json, raise_for_error_status
from app.schemas.chat.send_message_schema import ChatContext

logger = structlog.get_logger()

VENDOR = 'OpenAI'
FINISH_LENGTH = 'length'


class OpenAiProvider:
    def __init__(
        self,
        client: httpx.AsyncClient,
        api_key: str,
        model: str,
        base_url: str,
        max_output_tokens: int,
        reasoning_effort: str,
    ) -> None:
        self._client = client
        self._api_key = api_key
        self._model = model
        self._base_url = base_url
        self._max_output_tokens = max_output_tokens
        self._reasoning_effort = reasoning_effort

    def stream_reply(
        self,
        history: Sequence[ProviderMessage],
        context: ChatContext,
    ) -> AsyncIterator[str]:
        return self._stream(build_system_prompt(context), history)

    async def complete(self, system_prompt: str, user_text: str) -> str:
        history = [ProviderMessage(MessageRole.USER, user_text)]
        return ''.join([piece async for piece in self._stream(system_prompt, history)])

    async def _stream(
        self,
        system_prompt: str,
        history: Sequence[ProviderMessage],
    ) -> AsyncIterator[str]:
        messages = [{'role': 'system', 'content': system_prompt}]
        messages += [{'role': item.role, 'content': item.content} for item in history]
        body = {
            'model': self._model,
            'messages': messages,
            'stream': True,
            'max_completion_tokens': self._max_output_tokens,
            'reasoning_effort': self._reasoning_effort,
        }
        headers = {'Authorization': f'Bearer {self._api_key}'}
        url = f'{self._base_url}/chat/completions'
        async with self._client.stream('POST', url, json=body, headers=headers) as response:
            await raise_for_error_status(response, VENDOR)
            async for event in iter_sse_json(response):
                for choice in event.get('choices', []):
                    text = (choice.get('delta') or {}).get('content')
                    if text:
                        yield text
                    if choice.get('finish_reason') == FINISH_LENGTH:
                        logger.warning('llm_cut_off', vendor=VENDOR, model=self._model)
                        raise LlmError('OpenAI response was cut off at the token limit')
