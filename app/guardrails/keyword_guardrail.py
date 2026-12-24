import re

import structlog

from app.constants.events import BlockReason
from app.constants.guardrail_phrases import (
    DIAGNOSTIC_PHRASES,
    HARD_BLOCK_PHRASES,
    HEBREW_HARD_BLOCK_PHRASES,
    MEDICAL_ADVICE_PATTERNS,
    MEDICAL_REQUEST_PHRASES,
    MEDICAL_TERMS,
)

logger = structlog.get_logger()

USER_TEXT_CHECK = 'user_text'
REPLY_CHECK = 'reply'


def first_phrase(text: str, phrases: tuple[str, ...]) -> str | None:
    return next((phrase for phrase in phrases if phrase in text), None)


COMPILED_ADVICE_PATTERNS = tuple(re.compile(pattern) for pattern in MEDICAL_ADVICE_PATTERNS)


class KeywordGuardrail:
    def check_user_text(self, text: str) -> BlockReason | None:
        return self._block(USER_TEXT_CHECK, first_phrase(text.casefold(), MEDICAL_REQUEST_PHRASES))

    def check_reply(self, text: str) -> BlockReason | None:
        return self._block(REPLY_CHECK, self._reply_rule(text.casefold()))

    def _reply_rule(self, folded: str) -> str | None:
        phrase = first_phrase(folded, HARD_BLOCK_PHRASES + HEBREW_HARD_BLOCK_PHRASES)
        if phrase:
            return phrase
        for pattern in COMPILED_ADVICE_PATTERNS:
            if pattern.search(folded):
                return pattern.pattern
        term = first_phrase(folded, MEDICAL_TERMS)
        diagnostic = first_phrase(folded, DIAGNOSTIC_PHRASES)
        return f'{term} + {diagnostic}' if term and diagnostic else None

    def _block(self, check: str, rule: str | None) -> BlockReason | None:
        if rule is None:
            return None
        # The rule comes from our own lists. The text itself is health data and is never logged.
        logger.info('guardrail_rule_matched', check=check, rule=rule)
        return BlockReason.MEDICAL_ADVICE
