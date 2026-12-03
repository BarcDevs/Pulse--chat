import asyncio
from dataclasses import dataclass
from uuid import UUID

from app.constants.chat import TITLE_MAX_LENGTH, Locale, MessageRole, MessageStatus
from app.constants.summary import SUMMARY_HISTORY_WINDOW
from app.db.chat_store import ChatStore, ChatStoreFactory
from app.errors import error_factory
from app.errors.duplicate_idempotency_key import DuplicateIdempotencyKeyError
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
from app.services.summary_service import SummaryService

CONVERSATION_RESOURCE = 'Conversation'


@dataclass(frozen=True)
class ReplyJob:
    user_id: UUID
    conversation_id: UUID
    request_id: str
    context: ChatContext


class ChatService:
    def __init__(self, open_store: ChatStoreFactory, summaries: SummaryService) -> None:
        self._open_store = open_store
        self._summaries = summaries

    async def continue_conversation(
        self,
        user_id: UUID,
        conversation_id: UUID,
        locale: Locale,
    ) -> ConversationOut:
        async with self._open_store() as store:
            source = await self._require_conversation(store, user_id, conversation_id)
            source_title = source.title
            recent = await store.messages.recent(conversation_id, SUMMARY_HISTORY_WINDOW)
        # The store is closed here so no database connection waits on the model
        said = [item for item in recent if item.status == MessageStatus.COMPLETE]
        summary, title = await asyncio.gather(
            self._summaries.summarize(said, locale),
            self._summaries.translate_title(source_title, locale),
        )
        async with self._open_store() as store:
            conversation = await store.conversations.create(user_id, title, locale)
            await store.messages.add(
                conversation.id,
                MessageRole.ASSISTANT,
                summary,
                MessageStatus.COMPLETE,
                is_summary=True,
            )
            await store.commit()
            return ConversationOut.model_validate(conversation)

    async def accept_message(
        self,
        user_id: UUID,
        request: SendMessageRequest,
        request_id: str,
        idempotency_key: str | None = None,
    ) -> tuple[SendMessageResponse, ReplyJob | None]:
        """Stores the user message. The job is None when the key was already used: the first
        response is returned again and no second reply is generated."""
        if idempotency_key:
            replay = await self._replay(user_id, idempotency_key)
            if replay:
                return replay, None
        try:
            return await self._accept(user_id, request, request_id, idempotency_key)
        except DuplicateIdempotencyKeyError:
            replay = await self._replay(user_id, idempotency_key or '')
            if replay is None:
                raise
            return replay, None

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

    async def rename_conversation(
        self,
        user_id: UUID,
        conversation_id: UUID,
        title: str,
    ) -> ConversationOut:
        # updated_at stays: a rename must not move the chat to the top of the history
        async with self._open_store() as store:
            conversation = await self._require_conversation(store, user_id, conversation_id)
            conversation.title = title
            await store.commit()
            return ConversationOut.model_validate(conversation)

    async def delete_conversation(self, user_id: UUID, conversation_id: UUID) -> None:
        async with self._open_store() as store:
            conversation = await self._require_conversation(store, user_id, conversation_id)
            await store.conversations.delete(conversation)
            await store.commit()

    async def delete_all_conversations(self, user_id: UUID) -> None:
        async with self._open_store() as store:
            await store.idempotency.delete_all_for_user(user_id)
            await store.conversations.delete_all_for_user(user_id)
            await store.commit()

    async def _accept(
        self,
        user_id: UUID,
        request: SendMessageRequest,
        request_id: str,
        idempotency_key: str | None,
    ) -> tuple[SendMessageResponse, ReplyJob]:
        async with self._open_store() as store:
            await store.idempotency.purge_expired(user_id)
            conversation = await self._get_or_create(store, user_id, request)
            message = await store.messages.add(
                conversation.id,
                MessageRole.USER,
                request.content,
                MessageStatus.COMPLETE,
            )
            if idempotency_key:
                await store.idempotency.add(user_id, idempotency_key, conversation.id, message.id)
            await store.conversations.touch(conversation.id)
            await store.commit()
            response = SendMessageResponse(
                conversation_id=conversation.id,
                message_id=message.id,
            )
        # A conversation keeps the language it started in
        context = request.context.model_copy(update={'locale': Locale(conversation.locale)})
        return response, ReplyJob(user_id, conversation.id, request_id, context)

    async def _replay(self, user_id: UUID, idempotency_key: str) -> SendMessageResponse | None:
        async with self._open_store() as store:
            stored = await store.idempotency.get(user_id, idempotency_key)
        if stored is None:
            return None
        return SendMessageResponse(
            conversation_id=stored.conversation_id,
            message_id=stored.message_id,
        )

    async def _get_or_create(
        self,
        store: ChatStore,
        user_id: UUID,
        request: SendMessageRequest,
    ) -> Conversation:
        if request.conversation_id is None:
            return await store.conversations.create(
                user_id,
                request.content[:TITLE_MAX_LENGTH],
                request.context.locale,
            )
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
