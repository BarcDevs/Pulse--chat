import base64
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

CURSOR_SEPARATOR = '|'


@dataclass(frozen=True)
class Cursor:
    timestamp: datetime
    id: UUID


def encode_cursor(cursor: Cursor) -> str:
    raw = f'{cursor.timestamp.isoformat()}{CURSOR_SEPARATOR}{cursor.id}'
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(value: str) -> Cursor:
    raw = base64.urlsafe_b64decode(value.encode()).decode()
    timestamp, cursor_id = raw.split(CURSOR_SEPARATOR)
    return Cursor(datetime.fromisoformat(timestamp), UUID(cursor_id))
