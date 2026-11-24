from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository


@dataclass
class ChatStore:
    conversations: ConversationRepository
    messages: MessageRepository
    commit: Callable[[], Awaitable[None]]


ChatStoreFactory = Callable[[], AbstractAsyncContextManager[ChatStore]]


def build_chat_store_factory(
    session_factory: Callable[[], AsyncSession],
) -> ChatStoreFactory:
    @asynccontextmanager
    async def open_store() -> AsyncIterator[ChatStore]:
        async with session_factory() as session:
            yield ChatStore(
                conversations=ConversationRepository(session),
                messages=MessageRepository(session),
                commit=session.commit,
            )

    return open_store
