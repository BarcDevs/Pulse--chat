from fastapi import Request

from app.services.chat_service import ChatService
from app.services.reply_service import ReplyService


def get_chat_service(request: Request) -> ChatService:
    service: ChatService = request.app.state.chat_service
    return service


def get_reply_service(request: Request) -> ReplyService:
    service: ReplyService = request.app.state.reply_service
    return service
