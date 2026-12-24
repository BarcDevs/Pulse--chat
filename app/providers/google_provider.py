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

VENDOR = 'Google AI'
BASE_URL = 'https://generativelanguage.googleapis.com'
FINISH_MAX_TOKENS = 'MAX_TOKENS'
GOOGLE_ROLES = {
    MessageRole.USER: 'user',
    MessageRole.ASSISTANT: 'model',
}


class GoogleProvider:
    def __init__(
        self,
        client: httpx.AsyncClient,
        api_key: str,
        model: str,
        max_output_tokens: int,
        temperature: float,
        thinking_level: str | None = None,
    ) -> None:
        self._client = client
        self._api_key = api_key
        self._model = model
        self._generation_config: dict[str, object] = {
            'maxOutputTokens': max_output_tokens,
            'temperature': temperature,
        }
        # Without a level the model thinks at its own default.
        if thinking_level:
            self._generation_config['thinkingConfig'] = {'thinkingLevel': thinking_level}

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
        body = {
            'systemInstruction': {'parts': [{'text': system_prompt}]},
            'contents': [
                {'role': GOOGLE_ROLES[item.role], 'parts': [{'text': item.content}]}
                for item in history
            ],
            'generationConfig': self._generation_config,
        }
        # The key goes in a header, not the URL, so it cannot end up in access logs.
        headers = {'x-goog-api-key': self._api_key}
        url = f'{BASE_URL}/v1beta/models/{self._model}:streamGenerateContent?alt=sse'
        async with self._client.stream('POST', url, json=body, headers=headers) as response:
            await raise_for_error_status(response, VENDOR)
            async for event in iter_sse_json(response):
                for candidate in event.get('candidates', []):
                    for part in (candidate.get('content') or {}).get('parts', []):
                        if part.get('text'):
                            yield part['text']
                    if candidate.get('finishReason') == FINISH_MAX_TOKENS:
                        logger.warning('llm_cut_off', vendor=VENDOR, model=self._model)
                        raise LlmError('Google AI response was cut off at the token limit')
