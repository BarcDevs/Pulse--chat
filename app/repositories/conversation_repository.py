from uuid import UUID

from sqlalchemy import delete, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.chat import Locale
from app.db.clock import utc_now
from app.models.conversation import Conversation
from app.models.message import Message
from app.pagination.cursor import Cursor


class ConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, user_id: UUID, title: str, locale: Locale) -> Conversation:
        conversation = Conversation(user_id=user_id, title=title, locale=locale)
        self._session.add(conversation)
        await self._session.flush()
        return conversation

    async def get_for_user(self, user_id: UUID, conversation_id: UUID) -> Conversation | None:
        query = select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
        return await self._session.scalar(query)

    async def list_for_user(
        self,
        user_id: UUID,
        limit: int,
        cursor: Cursor | None,
    ) -> list[Conversation]:
        query = select(Conversation).where(Conversation.user_id == user_id)
        if cursor:
            query = query.where(
                tuple_(Conversation.updated_at, Conversation.id)
                < tuple_(cursor.timestamp, cursor.id),
            )
        query = query.order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        return list(await self._session.scalars(query.limit(limit)))

    async def touch(self, conversation_id: UUID) -> None:
        statement = (
            update(Conversation)
            .where(Conversation.id == conversation_id)
            .values(updated_at=utc_now())
        )
        await self._session.execute(statement)

    async def delete_all_for_user(self, user_id: UUID) -> None:
        conversation_ids = select(Conversation.id).where(Conversation.user_id == user_id)
        await self._session.execute(
            delete(Message).where(Message.conversation_id.in_(conversation_ids)),
        )
        await self._session.execute(delete(Conversation).where(Conversation.user_id == user_id))

    async def delete(self, conversation: Conversation) -> None:
        await self._session.delete(conversation)
        await self._session.flush()
