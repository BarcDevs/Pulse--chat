from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.constants.chat import MessageRole, MessageStatus


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: MessageRole
    content: str
    status: MessageStatus
    suggestions: list[str] | None = None
    fallback_used: bool = False
    is_summary: bool = False
    created_at: datetime
