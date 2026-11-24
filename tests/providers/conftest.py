import json
from collections.abc import Callable
from typing import Any

import httpx

Handler = Callable[[httpx.Request], httpx.Response]


def sse_body(*events: dict[str, Any], done: bool = False) -> bytes:
    lines = [f'data: {json.dumps(event)}\n\n' for event in events]
    if done:
        lines.append('data: [DONE]\n\n')
    return ''.join(lines).encode()


def mock_client(handler: Handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))
