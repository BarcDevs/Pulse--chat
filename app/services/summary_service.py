import asyncio
from collections.abc import Sequence

import structlog

from app.constants.chat import TITLE_MAX_LENGTH, Locale
from app.constants.summary import (
    MAX_SUMMARY_LENGTH,
    SUMMARY_LINE,
    SUMMARY_PROMPT,
    SUMMARY_TIMEOUT_SECONDS,
    TITLE_PROMPT,
)
from app.errors import error_factory
from app.guardrails.guardrail import Guardrail
from app.models.message import Message
from app.providers.llm_provider import LlmProvider
from app.providers.prompt_builder import build_language_instruction

logger = structlog.get_logger()


class SummaryService:
    """The summary and title that carry a conversation into a given language, each from the
    first provider that gives a usable one."""

    def __init__(self, providers: Sequence[LlmProvider], guardrail: Guardrail) -> None:
        self._providers = providers
        self._guardrail = guardrail

    async def summarize(self, messages: Sequence[Message], locale: Locale) -> str:
        transcript = '\n'.join(
            SUMMARY_LINE.format(role=item.role, content=item.content) for item in messages
        )
        summary = await self._complete(SUMMARY_PROMPT, transcript, locale)
        if summary is None:
            raise error_factory.summary_failed()
        return summary[:MAX_SUMMARY_LENGTH]

    async def translate_title(self, title: str, locale: Locale) -> str:
        """The original title is kept when no provider answers: it never blocks the chat."""
        translated = await self._complete(TITLE_PROMPT, title, locale)
        return translated[:TITLE_MAX_LENGTH].strip() if translated else title

    async def _complete(self, instructions: str, text: str, locale: Locale) -> str | None:
        prompt = f'{instructions}\n\n{build_language_instruction(locale)}'
        for provider in self._providers:
            try:
                async with asyncio.timeout(SUMMARY_TIMEOUT_SECONDS):
                    answer = (await provider.complete(prompt, text)).strip()
            except Exception:
                logger.warning('summary_failed')
                continue
            if answer and self._guardrail.check_reply(answer) is None:
                return answer
        return None
