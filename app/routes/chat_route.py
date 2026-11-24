from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response

from app.constants.pagination import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from app.dependencies.auth import get_user_id, require_internal_key
from app.dependencies.services import get_chat_service, get_reply_service
from app.schemas.chat.conversation_schema import ConversationOut
from app.schemas.chat.message_schema import MessageOut
from app.schemas.chat.page_schema import Page
from app.schemas.chat.send_message_schema import SendMessageRequest, SendMessageResponse
from app.services.chat_service import ChatService
from app.services.reply_service import ReplyService

router = APIRouter(
    prefix='/api/v1/chat',
    dependencies=[Depends(require_internal_key)],
)

UserId = Annotated[UUID, Depends(get_user_id)]
Chat = Annotated[ChatService, Depends(get_chat_service)]
Replies = Annotated[ReplyService, Depends(get_reply_service)]
PageLimit = Annotated[int, Query(ge=1, le=MAX_PAGE_LIMIT)]
PageCursor = Annotated[str | None, Query()]


@router.post('/messages', status_code=HTTPStatus.ACCEPTED)
async def send_message(
    body: SendMessageRequest,
    request: Request,
    background: BackgroundTasks,
    user_id: UserId,
    chat: Chat,
    replies: Replies,
) -> SendMessageResponse:
    response, job = await chat.accept_message(user_id, body, request.state.request_id)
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


@router.delete('/conversations/{conversation_id}', status_code=HTTPStatus.NO_CONTENT)
async def delete_conversation(
    conversation_id: UUID,
    user_id: UserId,
    chat: Chat,
) -> Response:
    await chat.delete_conversation(user_id, conversation_id)
    return Response(status_code=HTTPStatus.NO_CONTENT)
