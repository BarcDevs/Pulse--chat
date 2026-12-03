import asyncio
from collections.abc import Sequence

import structlog

from app.constants.chat import Locale
from app.constants.summary import (
    MAX_SUMMARY_LENGTH,
    SUMMARY_LINE,
    SUMMARY_PROMPT,
    SUMMARY_TIMEOUT_SECONDS,
)
from app.errors import error_factory
from app.guardrails.guardrail import Guardrail
from app.models.message import Message
from app.providers.llm_provider import LlmProvider
from app.providers.prompt_builder import build_language_instruction

logger = structlog.get_logger()


class SummaryService:
    """A short summary of a conversation in a given language, from the first provider that
    gives a usable one."""

    def __init__(self, providers: Sequence[LlmProvider], guardrail: Guardrail) -> None:
        self._providers = providers
        self._guardrail = guardrail

    async def summarize(self, messages: Sequence[Message], locale: Locale) -> str:
        prompt = f'{SUMMARY_PROMPT}\n\n{build_language_instruction(locale)}'
        transcript = '\n'.join(
            SUMMARY_LINE.format(role=item.role, content=item.content) for item in messages
        )
        for provider in self._providers:
            try:
                async with asyncio.timeout(SUMMARY_TIMEOUT_SECONDS):
                    answer = (await provider.complete(prompt, transcript)).strip()
            except Exception:
                logger.warning('summary_failed')
                continue
            if answer and self._guardrail.check_reply(answer) is None:
                return answer[:MAX_SUMMARY_LENGTH]
        raise error_factory.summary_failed()
