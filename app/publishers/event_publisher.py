from typing import Protocol
from uuid import UUID

from app.schemas.chat.chat_event_schema import ChatEvent


class EventPublisher(Protocol):
    async def publish(self, user_id: UUID, event: ChatEvent) -> None: ...
