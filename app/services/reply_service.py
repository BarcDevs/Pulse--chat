import json
from collections.abc import AsyncIterator, Iterator, Mapping
from itertools import count
from uuid import UUID, uuid4

import httpx
import structlog

from app.constants.chat import HISTORY_WINDOW, MessageRole, MessageStatus
from app.constants.events import (
    CODE_KEY,
    FALLBACK_USED_KEY,
    REASON_KEY,
    SUGGESTIONS_KEY,
    TEXT_KEY,
    BlockReason,
    EventType,
    FailureCode,
)
from app.constants.guardrail_texts import BLOCK_TEXTS
from app.db.chat_store import ChatStoreFactory
from app.errors.llm_error import LlmError
from app.guardrails.guardrail import Guardrail
from app.providers.first_token_deadline import with_first_token_deadline
from app.providers.llm_provider import LlmProvider, ProviderMessage
from app.publishers.event_publisher import EventPublisher
from app.schemas.chat.chat_event_schema import ChatEvent
from app.schemas.chat.send_message_schema import ChatContext
from app.services.chat_service import ReplyJob
from app.services.country_resolver import CountryResolver
from app.services.suggestion_service import SuggestionService

logger = structlog.get_logger()

MODEL_FAILURES = (LlmError, httpx.HTTPError, TimeoutError, json.JSONDecodeError)


def guardrail_outcome(blocked: BlockReason | None) -> str:
    return 'failed' if blocked else 'passed'


class ReplyService:
    def __init__(
        self,
        open_store: ChatStoreFactory,
        provider: LlmProvider,
        publisher: EventPublisher,
        guardrail: Guardrail,
        fallback: LlmProvider | None = None,
        first_token_timeout_seconds: float = 20.0,
    ) -> None:
        self._open_store = open_store
        self._provider = provider
        self._publisher = publisher
        self._guardrail = guardrail
        self._country_resolver = CountryResolver(provider)
        self._suggestions = SuggestionService(provider, guardrail)
        self._fallback = fallback
        self._fallback_suggestions = SuggestionService(fallback, guardrail) if fallback else None
        self._first_token_timeout = first_token_timeout_seconds

    async def generate(self, job: ReplyJob) -> None:
        message_id = uuid4()
        sequence = count()
        parts: list[str] = []
        try:
            message_id, history = await self._begin(job)
            blocked = self._guardrail.check_user_text(self._last_user_text(history))
            logger.info('guardrail_user_text', outcome=guardrail_outcome(blocked), reason=blocked)
            used_fallback = False
            if blocked is None:
                country = await self._country_resolver.country_for(job.context)
                context = job.context.model_copy(update={'country': country})
                blocked, used_fallback = await self._answer(
                    job, context, message_id, history, sequence, parts
                )
            if blocked is not None:
                await self._block(job, message_id, sequence, blocked)
                return
            text = ''.join(parts)
            suggester = self._fallback_suggestions if used_fallback else self._suggestions
            suggestions = await (suggester or self._suggestions).suggest(
                self._last_user_text(history),
                text,
                job.context.locale,
            )
            await self._finish(message_id, text, MessageStatus.COMPLETE, suggestions, used_fallback)
            data: dict[str, str | list[str] | bool] = {
                TEXT_KEY: text,
                FALLBACK_USED_KEY: used_fallback,
            }
            if suggestions:
                data[SUGGESTIONS_KEY] = suggestions
            await self._publish(job, message_id, sequence, EventType.COMPLETE, data)
        except Exception:
            logger.exception('reply_failed', conversation_id=str(job.conversation_id))
            await self._fail(job, message_id, sequence, ''.join(parts))

    async def _answer(
        self,
        job: ReplyJob,
        context: ChatContext,
        message_id: UUID,
        history: list[ProviderMessage],
        sequence: Iterator[int],
        parts: list[str],
    ) -> tuple[BlockReason | None, bool]:
        if self._fallback is None:
            stream = self._provider.stream_reply(history, context)
            return await self._checked(job, message_id, stream, sequence, parts, False), False
        try:
            primary = with_first_token_deadline(
                self._provider.stream_reply(history, context),
                self._first_token_timeout,
            )
            return await self._checked(job, message_id, primary, sequence, parts, False), False
        except MODEL_FAILURES as error:
            logger.warning(
                'reply_fallback',
                conversation_id=str(job.conversation_id),
                error=type(error).__name__,
                chunks_already_sent=len(parts),
            )
        # Chunks of the failed model may already be out: the fallback starts over, and the final
        # `message.complete.text` replaces whatever the client showed.
        parts.clear()
        stream = self._fallback.stream_reply(history, context)
        return await self._checked(job, message_id, stream, sequence, parts, True), True

    async def _checked(
        self,
        job: ReplyJob,
        message_id: UUID,
        stream: AsyncIterator[str],
        sequence: Iterator[int],
        parts: list[str],
        fallback_used: bool,
    ) -> BlockReason | None:
        """One log line per finished model reply, so blocked replies can be counted."""
        blocked = await self._stream(job, message_id, stream, sequence, parts)
        logger.info(
            'guardrail_reply',
            outcome=guardrail_outcome(blocked),
            reason=blocked,
            fallback_used=fallback_used,
            chunks=len(parts),
        )
        return blocked

    async def _stream(
        self,
        job: ReplyJob,
        message_id: UUID,
        stream: AsyncIterator[str],
        sequence: Iterator[int],
        parts: list[str],
    ) -> BlockReason | None:
        async for chunk in stream:
            parts.append(chunk)
            blocked = self._guardrail.check_reply(''.join(parts))
            if blocked is not None:
                return blocked
            await self._publish(job, message_id, sequence, EventType.DELTA, {TEXT_KEY: chunk})
        if not ''.join(parts).strip():
            raise LlmError('The model returned an empty reply')
        return None

    def _last_user_text(self, history: list[ProviderMessage]) -> str:
        return next(
            (item.content for item in reversed(history) if item.role == MessageRole.USER),
            '',
        )

    async def _begin(self, job: ReplyJob) -> tuple[UUID, list[ProviderMessage]]:
        async with self._open_store() as store:
            recent = await store.messages.recent(job.conversation_id, HISTORY_WINDOW)
            history = [ProviderMessage(MessageRole(item.role), item.content) for item in recent]
            reply = await store.messages.add(
                job.conversation_id,
                MessageRole.ASSISTANT,
                '',
                MessageStatus.STREAMING,
            )
            await store.commit()
            return reply.id, history

    async def _finish(
        self,
        message_id: UUID,
        text: str,
        status: MessageStatus,
        suggestions: list[str] | None = None,
        fallback_used: bool = False,
    ) -> None:
        async with self._open_store() as store:
            message = await store.messages.get(message_id)
            if message is None:
                return
            await store.messages.finish(message, text, status, suggestions, fallback_used)
            await store.conversations.touch(message.conversation_id)
            await store.commit()

    async def _block(
        self,
        job: ReplyJob,
        message_id: UUID,
        sequence: Iterator[int],
        reason: BlockReason,
    ) -> None:
        text = BLOCK_TEXTS[reason][job.context.locale]
        await self._finish(message_id, text, MessageStatus.BLOCKED)
        data = {REASON_KEY: reason, TEXT_KEY: text}
        await self._publish(job, message_id, sequence, EventType.BLOCKED, data)

    async def _fail(
        self,
        job: ReplyJob,
        message_id: UUID,
        sequence: Iterator[int],
        partial: str,
    ) -> None:
        try:
            await self._finish(message_id, partial, MessageStatus.FAILED)
        except Exception:
            logger.exception('reply_failure_not_stored', message_id=str(message_id))
        data: dict[str, str] = {CODE_KEY: FailureCode.LLM_ERROR}
        await self._publish(job, message_id, sequence, EventType.FAILED, data)

    async def _publish(
        self,
        job: ReplyJob,
        message_id: UUID,
        sequence: Iterator[int],
        event_type: EventType,
        data: Mapping[str, str | list[str] | bool],
    ) -> None:
        event = ChatEvent(
            type=event_type,
            conversation_id=job.conversation_id,
            message_id=message_id,
            request_id=job.request_id,
            seq=next(sequence),
            data=data,
        )
        await self._publisher.publish(job.user_id, event)
