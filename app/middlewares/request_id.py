from collections.abc import Awaitable, Callable
from uuid import uuid4

import structlog
from fastapi import Request, Response

from app.constants.headers import REQUEST_ID_HEADER, TRACEPARENT_HEADER
from app.middlewares.trace_context import parse_trace_id


async def attach_request_id(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    request_id = request.headers.get(REQUEST_ID_HEADER) or str(uuid4())
    request.state.request_id = request_id
    traceparent = request.headers.get(TRACEPARENT_HEADER)
    trace_id = parse_trace_id(traceparent)
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id)
    if trace_id:
        structlog.contextvars.bind_contextvars(trace_id=trace_id)
    response = await call_next(request)
    response.headers[REQUEST_ID_HEADER] = request_id
    if trace_id and traceparent:
        response.headers[TRACEPARENT_HEADER] = traceparent
    return response
