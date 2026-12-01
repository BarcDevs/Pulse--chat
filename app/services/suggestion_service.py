import asyncio
import json
import time

import structlog

from app.constants.chat import Locale
from app.constants.suggestions import (
    MAX_SUGGESTION_LENGTH,
    MAX_SUGGESTIONS,
    MILLISECONDS_PER_SECOND,
    SUGGESTION_INPUT,
    SUGGESTION_LANGUAGES,
    SUGGESTION_PROMPT,
    SUGGESTION_TIMEOUT_SECONDS,
)
from app.guardrails.guardrail import Guardrail
from app.providers.llm_provider import LlmProvider

logger = structlog.get_logger()


class SuggestionService:
    """Quick-reply chips for an assistant message. Optional by design: any failure, timeout or
    unusable answer means no suggestions, never a failed reply."""

    def __init__(self, provider: LlmProvider, guardrail: Guardrail) -> None:
        self._provider = provider
        self._guardrail = guardrail

    async def suggest(self, user_text: str, reply_text: str, locale: Locale) -> list[str]:
        prompt = SUGGESTION_PROMPT.format(
            count=MAX_SUGGESTIONS,
            language=SUGGESTION_LANGUAGES[locale],
            length=MAX_SUGGESTION_LENGTH,
        )
        started = time.perf_counter()
        try:
            async with asyncio.timeout(SUGGESTION_TIMEOUT_SECONDS):
                answer = await self._provider.complete(
                    prompt,
                    SUGGESTION_INPUT.format(user=user_text, reply=reply_text),
                )
        except TimeoutError:
            self._log_done(started, locale, 0, 'timeout')
            return []
        except Exception:
            logger.warning('suggestions_failed')
            self._log_done(started, locale, 0, 'error')
            return []
        suggestions = self._clean(answer)
        self._log_done(started, locale, len(suggestions), 'ok' if suggestions else 'empty')
        return suggestions

    def _log_done(self, started: float, locale: Locale, count: int, outcome: str) -> None:
        duration_ms = round((time.perf_counter() - started) * MILLISECONDS_PER_SECOND)
        logger.info(
            'suggestions_done',
            duration_ms=duration_ms,
            count=count,
            outcome=outcome,
            locale=locale,
        )

    def _clean(self, answer: str) -> list[str]:
        start, end = answer.find('['), answer.rfind(']')
        if start == -1 or end < start:
            return []
        try:
            items = json.loads(answer[start : end + 1])
        except ValueError:
            return []
        if not isinstance(items, list):
            return []
        cleaned: list[str] = []
        for item in items:
            text = item.strip() if isinstance(item, str) else ''
            if not text or len(text) > MAX_SUGGESTION_LENGTH or text in cleaned:
                continue
            if self._guardrail.check_reply(text) is not None:
                continue
            cleaned.append(text)
        return cleaned[:MAX_SUGGESTIONS]
