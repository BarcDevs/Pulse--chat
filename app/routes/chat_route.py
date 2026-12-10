from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, Request, Response

from app.constants.idempotency import MAX_IDEMPOTENCY_KEY_LENGTH
from app.constants.pagination import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from app.dependencies.auth import get_user_id, require_internal_key
from app.dependencies.rate_limit import enforce_message_rate_limit
from app.dependencies.services import get_chat_service, get_reply_service
from app.providers.model_info import describe_models
from app.schemas.chat.conversation_schema import (
    ContinueConversationRequest,
    ConversationOut,
    RenameConversationRequest,
)
from app.schemas.chat.message_schema import MessageOut
from app.schemas.chat.model_schema import ModelInfoOut
from app.schemas.chat.page_schema import Page
from app.schemas.chat.send_message_schema import SendMessageRequest, SendMessageResponse
from app.services.chat_service import ChatService
from app.services.reply_service import ReplyService

router = APIRouter(dependencies=[Depends(require_internal_key)])

UserId = Annotated[UUID, Depends(get_user_id)]
Chat = Annotated[ChatService, Depends(get_chat_service)]
Replies = Annotated[ReplyService, Depends(get_reply_service)]
PageLimit = Annotated[int, Query(ge=1, le=MAX_PAGE_LIMIT)]
PageCursor = Annotated[str | None, Query()]
IdempotencyKey = Annotated[str | None, Header(max_length=MAX_IDEMPOTENCY_KEY_LENGTH)]


@router.get('/model')
async def get_model(request: Request) -> ModelInfoOut:
    return describe_models(request.app.state.settings)


@router.post(
    '/messages',
    status_code=HTTPStatus.ACCEPTED,
    dependencies=[Depends(enforce_message_rate_limit)],
)
async def send_message(
    body: SendMessageRequest,
    request: Request,
    background: BackgroundTasks,
    user_id: UserId,
    chat: Chat,
    replies: Replies,
    idempotency_key: IdempotencyKey = None,
) -> SendMessageResponse:
    response, job = await chat.accept_message(
        user_id,
        body,
        request.state.request_id,
        idempotency_key or None,
    )
    if job is not None:
        background.add_task(replies.generate, job)
    return response


@router.get('/conversations')
async def list_conversations(
    user_id: UserId,
    chat: Chat,
    limit: PageLimit = DEFAULT_PAGE_LIMIT,
    cursor: PageCursor = None,
) -> Page[ConversationOut]:
    return await chat.list_conversations(user_id, limit, cursor)


@router.get('/conversations/{conversation_id}/messages')
async def list_messages(
    conversation_id: UUID,
    user_id: UserId,
    chat: Chat,
    limit: PageLimit = DEFAULT_PAGE_LIMIT,
    cursor: PageCursor = None,
) -> Page[MessageOut]:
    return await chat.list_messages(user_id, conversation_id, limit, cursor)


@router.patch('/conversations/{conversation_id}')
async def rename_conversation(
    conversation_id: UUID,
    body: RenameConversationRequest,
    user_id: UserId,
    chat: Chat,
) -> ConversationOut:
    return await chat.rename_conversation(user_id, conversation_id, body.title)


@router.post(
    '/conversations/{conversation_id}/continue',
    status_code=HTTPStatus.CREATED,
    dependencies=[Depends(enforce_message_rate_limit)],
)
async def continue_conversation(
    conversation_id: UUID,
    body: ContinueConversationRequest,
    user_id: UserId,
    chat: Chat,
) -> ConversationOut:
    return await chat.continue_conversation(user_id, conversation_id, body.locale)


@router.delete('/conversations', status_code=HTTPStatus.NO_CONTENT)
async def delete_all_conversations(user_id: UserId, chat: Chat) -> Response:
    await chat.delete_all_conversations(user_id)
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.delete('/conversations/{conversation_id}', status_code=HTTPStatus.NO_CONTENT)
async def delete_conversation(
    conversation_id: UUID,
    user_id: UserId,
    chat: Chat,
) -> Response:
    await chat.delete_conversation(user_id, conversation_id)
    return Response(status_code=HTTPStatus.NO_CONTENT)
