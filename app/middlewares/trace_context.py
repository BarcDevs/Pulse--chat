import re

TRACEPARENT_PATTERN = re.compile(r'^[0-9a-f]{2}-([0-9a-f]{32})-[0-9a-f]{16}-[0-9a-f]{2}$')
EMPTY_TRACE_ID = '0' * 32


def parse_trace_id(traceparent: str | None) -> str | None:
    """Returns the trace id of a valid W3C traceparent header, else None."""
    if traceparent is None:
        return None
    match = TRACEPARENT_PATTERN.match(traceparent.strip().lower())
    if match is None or match.group(1) == EMPTY_TRACE_ID:
        return None
    return match.group(1)
