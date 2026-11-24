import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
import structlog

from app.errors.llm_error import LlmError

logger = structlog.get_logger()

DATA_PREFIX = 'data:'
DONE_MARKER = '[DONE]'


async def raise_for_error_status(response: httpx.Response, vendor: str) -> None:
    if response.status_code < httpx.codes.BAD_REQUEST:
        return
    body = (await response.aread()).decode(errors='replace')[:300]
    logger.error('llm_request_failed', vendor=vendor, status=response.status_code, body=body)
    raise LlmError(f'{vendor} request failed: {response.status_code}')


async def iter_sse_json(response: httpx.Response) -> AsyncIterator[dict[str, Any]]:
    async for line in response.aiter_lines():
        if not line.startswith(DATA_PREFIX):
            continue
        payload = line[len(DATA_PREFIX) :].strip()
        if not payload or payload == DONE_MARKER:
            continue
        yield json.loads(payload)
