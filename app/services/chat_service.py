from dataclasses import dataclass
from uuid import UUID

from app.constants.chat import TITLE_MAX_LENGTH, MessageRole, MessageStatus
from app.db.chat_store import ChatStore, ChatStoreFactory
from app.errors import error_factory
from app.models.conversation import Conversation
from app.pagination.cursor import Cursor
from app.pagination.page_builder import build_page, parse_cursor
from app.schemas.chat.conversation_schema import ConversationOut
from app.schemas.chat.message_schema import MessageOut
from app.schemas.chat.page_schema import Page
from app.schemas.chat.send_message_schema import (
    ChatContext,
    SendMessageRequest,
    SendMessageResponse,
)

CONVERSATION_RESOURCE = 'Conversation'


@dataclass(frozen=True)
class ReplyJob:
    user_id: UUID
    conversation_id: UUID
    request_id: str
    context: ChatContext


class ChatService:
    def __init__(self, open_store: ChatStoreFactory) -> None:
        self._open_store = open_store

    async def accept_message(
        self,
        user_id: UUID,
        request: SendMessageRequest,
        request_id: str,
    ) -> tuple[SendMessageResponse, ReplyJob]:
        async with self._open_store() as store:
            conversation = await self._get_or_create(store, user_id, request)
            message = await store.messages.add(
                conversation.id,
                MessageRole.USER,
                request.content,
                MessageStatus.COMPLETE,
            )
            await store.conversations.touch(conversation.id)
            await store.commit()
            response = SendMessageResponse(
                conversation_id=conversation.id,
                message_id=message.id,
            )
        job = ReplyJob(user_id, conversation.id, request_id, request.context)
        return response, job

    async def list_conversations(
        self,
        user_id: UUID,
        limit: int,
        cursor: str | None,
    ) -> Page[ConversationOut]:
        parsed = parse_cursor(cursor)
        async with self._open_store() as store:
            rows = await store.conversations.list_for_user(user_id, limit + 1, parsed)
        return build_page(
            rows,
            limit,
            ConversationOut.model_validate,
            lambda row: Cursor(row.updated_at, row.id),
        )

    async def list_messages(
        self,
        user_id: UUID,
        conversation_id: UUID,
        limit: int,
        cursor: str | None,
    ) -> Page[MessageOut]:
        parsed = parse_cursor(cursor)
        async with self._open_store() as store:
            await self._require_conversation(store, user_id, conversation_id)
            rows = await store.messages.list_page(conversation_id, limit + 1, parsed)
        return build_page(
            rows,
            limit,
            MessageOut.model_validate,
            lambda row: Cursor(row.created_at, row.id),
        )

    async def delete_conversation(self, user_id: UUID, conversation_id: UUID) -> None:
        async with self._open_store() as store:
            conversation = await self._require_conversation(store, user_id, conversation_id)
            await store.conversations.delete(conversation)
            await store.commit()

    async def _get_or_create(
        self,
        store: ChatStore,
        user_id: UUID,
        request: SendMessageRequest,
    ) -> Conversation:
        if request.conversation_id is None:
            return await store.conversations.create(user_id, request.content[:TITLE_MAX_LENGTH])
        return await self._require_conversation(store, user_id, request.conversation_id)

    async def _require_conversation(
        self,
        store: ChatStore,
        user_id: UUID,
        conversation_id: UUID,
    ) -> Conversation:
        conversation = await store.conversations.get_for_user(user_id, conversation_id)
        if conversation is None:
            raise error_factory.not_found(CONVERSATION_RESOURCE)
        return conversation
