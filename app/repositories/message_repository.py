from datetime import datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import CursorResult, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.chat import MessageRole, MessageStatus
from app.models.message import Message
from app.pagination.cursor import Cursor


class MessageRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(
        self,
        conversation_id: UUID,
        role: MessageRole,
        content: str,
        status: MessageStatus,
        is_summary: bool = False,
    ) -> Message:
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            status=status,
            is_summary=is_summary,
        )
        self._session.add(message)
        await self._session.flush()
        return message

    async def get(self, message_id: UUID) -> Message | None:
        return await self._session.get(Message, message_id)

    async def list_page(
        self,
        conversation_id: UUID,
        limit: int,
        cursor: Cursor | None,
    ) -> list[Message]:
        query = select(Message).where(Message.conversation_id == conversation_id)
        if cursor:
            query = query.where(
                tuple_(Message.created_at, Message.id) > tuple_(cursor.timestamp, cursor.id),
            )
        query = query.order_by(Message.created_at, Message.id)
        return list(await self._session.scalars(query.limit(limit)))

    async def recent(self, conversation_id: UUID, limit: int) -> list[Message]:
        query = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(limit)
        )
        return list(reversed(list(await self._session.scalars(query))))

    async def fail_streaming_before(self, cutoff: datetime) -> int:
        result = await self._session.execute(
            update(Message)
            .where(Message.status == MessageStatus.STREAMING, Message.created_at < cutoff)
            .values(status=MessageStatus.FAILED),
        )
        await self._session.flush()
        return cast(CursorResult[Any], result).rowcount

    async def finish(
        self,
        message: Message,
        content: str,
        status: MessageStatus,
        suggestions: list[str] | None = None,
        fallback_used: bool = False,
    ) -> None:
        message.content = content
        message.status = status
        message.suggestions = suggestions or None
        message.fallback_used = fallback_used
        await self._session.flush()
