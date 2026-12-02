from uuid import UUID

from pydantic import BaseModel

from app.constants.events import EventType


class ChatEvent(BaseModel):
    type: EventType
    conversation_id: UUID
    message_id: UUID
    request_id: str
    seq: int
    data: dict[str, str | list[str] | bool]
