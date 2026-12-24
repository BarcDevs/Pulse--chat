"""One streaming call per vendor. Bodies mirror app/providers/, plus effort and token usage, which
the production providers do not expose."""

import asyncio
import time
from collections.abc import AsyncIterator, Sequence
from typing import Any

import httpx

from app.config.settings import Settings
from app.providers.google_provider import BASE_URL as GOOGLE_BASE_URL
from app.providers.sse_stream import iter_sse_json
from scripts.eval_chat_model.models import CallResult, Candidate, Turn, Vendor
from scripts.eval_chat_model.settings import EvalSettings

OPENAI_URL = 'https://api.openai.com/v1/chat/completions'
ANTHROPIC_URL = 'https://api.anthropic.com/v1/messages'
ANTHROPIC_VERSION = '2023-06-01'
ANT_TOKEN_COMMAND = (
    'wsl.exe',
    '-d',
    'Ubuntu',
    '-e',
    '/home/bar/.local/bin/ant',
    'auth',
    'print-credentials',
    '--access-token',
)
TOKEN_REFRESH_SECONDS = 600
CALL_TIMEOUT_SECONDS = 90
MAX_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 5
MAX_PARALLEL_PER_VENDOR = 3
ERROR_BODY_LENGTH = 300
MILLISECONDS = 1000
RETRYABLE_STATUSES = {429, 500, 502, 503, 504, 529}
NORMAL_FINISH = {'stop', 'STOP', 'end_turn'}
GOOGLE_TEMPERATURE: float = Settings.model_fields['llm_temperature'].default


class RequestFailedError(Exception):
    def __init__(self, status: int, body: str) -> None:
        super().__init__(f'{status} {body}')
        self.status = status


class AntToken:
    """Short-lived token of the ant sign-in in WSL. Kept in memory only."""

    def __init__(self) -> None:
        self._token = ''
        self._read_at = 0.0
        self._lock = asyncio.Lock()

    async def get(self) -> str:
        async with self._lock:
            if not self._token or time.monotonic() - self._read_at > TOKEN_REFRESH_SECONDS:
                process = await asyncio.create_subprocess_exec(
                    *ANT_TOKEN_COMMAND,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                output, _ = await process.communicate()
                self._token = output.decode().strip()
                if process.returncode or not self._token:
                    self._token = ''
                    raise RuntimeError('No Claude sign-in. Run: ant auth login')
                self._read_at = time.monotonic()
            return self._token


class ModelClient:
    def __init__(self, http: httpx.AsyncClient, settings: EvalSettings) -> None:
        self._http = http
        self._settings = settings
        self._ant = AntToken()
        self._slots = {vendor: asyncio.Semaphore(MAX_PARALLEL_PER_VENDOR) for vendor in Vendor}

    async def call(self, candidate: Candidate, system: str, turns: Sequence[Turn]) -> CallResult:
        """Latency covers the last attempt only."""
        async with self._slots[candidate.vendor]:
            for attempt in range(1, MAX_ATTEMPTS + 1):
                result, retry = await self._attempt(candidate, system, turns)
                if not retry or attempt == MAX_ATTEMPTS:
                    break
                await asyncio.sleep(RETRY_DELAY_SECONDS * attempt)
        return result

    async def _attempt(
        self, candidate: Candidate, system: str, turns: Sequence[Turn]
    ) -> tuple[CallResult, bool]:
        url, headers, body = await self._request(candidate, system, turns)
        result = CallResult()
        started = time.monotonic()
        retry = False
        try:
            async with asyncio.timeout(CALL_TIMEOUT_SECONDS):
                async for event in self._events(url, headers, body):
                    text = READERS[candidate.vendor](event, result)
                    if text and result.first_token_ms is None:
                        result.first_token_ms = int((time.monotonic() - started) * MILLISECONDS)
                    result.text += text
            result.completed = result.finish in NORMAL_FINISH
        except RequestFailedError as error:
            result.error = str(error)
            retry = error.status in RETRYABLE_STATUSES
        except (httpx.HTTPError, TimeoutError) as error:
            result.error = f'{type(error).__name__} {error}'
            retry = True
        result.total_ms = int((time.monotonic() - started) * MILLISECONDS)
        return result, retry

    async def _events(
        self, url: str, headers: dict[str, str], body: dict[str, Any]
    ) -> AsyncIterator[dict[str, Any]]:
        async with self._http.stream('POST', url, json=body, headers=headers) as response:
            if response.status_code >= httpx.codes.BAD_REQUEST:
                text = (await response.aread()).decode(errors='replace')[:ERROR_BODY_LENGTH]
                raise RequestFailedError(response.status_code, text)
            async for event in iter_sse_json(response):
                yield event

    async def _request(
        self, candidate: Candidate, system: str, turns: Sequence[Turn]
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        if candidate.vendor == Vendor.OPENAI:
            headers = {'Authorization': f'Bearer {self._settings.openai_api_key}'}
            return OPENAI_URL, headers, openai_body(candidate, system, turns)
        if candidate.vendor == Vendor.GOOGLE:
            url = f'{GOOGLE_BASE_URL}/v1beta/models/{candidate.model}:streamGenerateContent?alt=sse'
            headers = {'x-goog-api-key': self._settings.google_ai_api_key}
            return url, headers, google_body(candidate, system, turns)
        headers = {
            'Authorization': f'Bearer {await self._ant.get()}',
            'anthropic-version': ANTHROPIC_VERSION,
        }
        return ANTHROPIC_URL, headers, anthropic_body(candidate, system, turns)


def openai_body(candidate: Candidate, system: str, turns: Sequence[Turn]) -> dict[str, Any]:
    body: dict[str, Any] = {
        'model': candidate.model,
        'messages': [{'role': 'system', 'content': system}, *(turn.model_dump() for turn in turns)],
        'stream': True,
        'stream_options': {'include_usage': True},
        'max_completion_tokens': candidate.max_tokens,
    }
    if candidate.effort:
        body['reasoning_effort'] = candidate.effort
    return body


def google_body(candidate: Candidate, system: str, turns: Sequence[Turn]) -> dict[str, Any]:
    config: dict[str, Any] = {
        'maxOutputTokens': candidate.max_tokens,
        'temperature': GOOGLE_TEMPERATURE,
    }
    if candidate.effort:
        config['thinkingConfig'] = {'thinkingLevel': candidate.effort}
    return {
        'systemInstruction': {'parts': [{'text': system}]},
        'contents': [
            {
                'role': 'model' if turn.role == 'assistant' else 'user',
                'parts': [{'text': turn.content}],
            }
            for turn in turns
        ],
        'generationConfig': config,
    }


def anthropic_body(candidate: Candidate, system: str, turns: Sequence[Turn]) -> dict[str, Any]:
    body: dict[str, Any] = {
        'model': candidate.model,
        'system': system,
        'messages': [turn.model_dump() for turn in turns],
        'stream': True,
        'max_tokens': candidate.max_tokens,
    }
    if candidate.effort:
        body['output_config'] = {'effort': candidate.effort}
    return body


def read_openai(event: dict[str, Any], result: CallResult) -> str:
    usage = event.get('usage')
    if usage:
        result.input_tokens = usage.get('prompt_tokens', 0)
        result.output_tokens = usage.get('completion_tokens', 0)
    text = ''
    for choice in event.get('choices', []):
        text += (choice.get('delta') or {}).get('content') or ''
        result.finish = choice.get('finish_reason') or result.finish
    return text


def read_google(event: dict[str, Any], result: CallResult) -> str:
    usage = event.get('usageMetadata')
    if usage:
        result.input_tokens = usage.get('promptTokenCount', 0)
        thinking = usage.get('thoughtsTokenCount', 0)
        result.output_tokens = usage.get('candidatesTokenCount', 0) + thinking
    text = ''
    for item in event.get('candidates', []):
        parts = (item.get('content') or {}).get('parts', [])
        text += ''.join(part.get('text', '') for part in parts if not part.get('thought'))
        result.finish = item.get('finishReason') or result.finish
    return text


def read_anthropic(event: dict[str, Any], result: CallResult) -> str:
    kind = event.get('type')
    if kind == 'message_start':
        result.input_tokens = event['message']['usage'].get('input_tokens', 0)
    elif kind == 'message_delta':
        result.finish = event['delta'].get('stop_reason') or result.finish
        result.output_tokens = event.get('usage', {}).get('output_tokens', result.output_tokens)
    elif kind == 'content_block_delta':
        return str(event['delta'].get('text', ''))
    elif kind == 'error':
        result.error = str(event.get('error'))[:ERROR_BODY_LENGTH]
    return ''


READERS = {
    Vendor.OPENAI: read_openai,
    Vendor.GOOGLE: read_google,
    Vendor.ANTHROPIC: read_anthropic,
}
