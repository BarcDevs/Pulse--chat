from datetime import timedelta
from uuid import uuid4

from fastapi import FastAPI

from app.constants.chat import MessageRole, MessageStatus
from app.constants.reaper import STALE_REPLY_SECONDS
from app.db.chat_store import build_chat_store_factory
from app.db.clock import utc_now
from app.models.conversation import Conversation
from app.models.message import Message
from app.services.stale_reply_reaper import StaleReplyReaper

OLD = timedelta(seconds=STALE_REPLY_SECONDS + 60)
FRESH = timedelta(seconds=10)


async def _add(app: FastAPI, status: MessageStatus, age: timedelta) -> Message:
    open_store = build_chat_store_factory(app.state.session_factory)
    async with app.state.session_factory() as session:
        conversation = Conversation(user_id=uuid4(), title='t')
        session.add(conversation)
        await session.flush()
        message = Message(
            conversation_id=conversation.id,
            role=MessageRole.ASSISTANT,
            content='',
            status=status,
            created_at=utc_now() - age,
        )
        session.add(message)
        await session.commit()
        message_id = message.id
    async with open_store() as store:
        loaded = await store.messages.get(message_id)
    assert loaded is not None
    return loaded


async def _status(app: FastAPI, message: Message) -> str:
    open_store = build_chat_store_factory(app.state.session_factory)
    async with open_store() as store:
        loaded = await store.messages.get(message.id)
    assert loaded is not None
    return loaded.status


async def test_old_streaming_reply_is_failed(app: FastAPI) -> None:
    message = await _add(app, MessageStatus.STREAMING, OLD)
    reaper = StaleReplyReaper(build_chat_store_factory(app.state.session_factory))
    assert await reaper.reap() == 1
    assert await _status(app, message) == MessageStatus.FAILED


async def test_fresh_streaming_reply_is_left_alone(app: FastAPI) -> None:
    message = await _add(app, MessageStatus.STREAMING, FRESH)
    reaper = StaleReplyReaper(build_chat_store_factory(app.state.session_factory))
    assert await reaper.reap() == 0
    assert await _status(app, message) == MessageStatus.STREAMING


async def test_old_finished_reply_is_left_alone(app: FastAPI) -> None:
    message = await _add(app, MessageStatus.COMPLETE, OLD)
    reaper = StaleReplyReaper(build_chat_store_factory(app.state.session_factory))
    assert await reaper.reap() == 0
    assert await _status(app, message) == MessageStatus.COMPLETE
