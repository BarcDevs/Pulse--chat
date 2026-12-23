import re

from app.constants.events import BlockReason
from app.constants.guardrail_phrases import (
    DIAGNOSTIC_PHRASES,
    HARD_BLOCK_PHRASES,
    HEBREW_HARD_BLOCK_PHRASES,
    MEDICAL_ADVICE_PATTERNS,
    MEDICAL_REQUEST_PHRASES,
    MEDICAL_TERMS,
)


def contains_any(text: str, phrases: tuple[str, ...]) -> bool:
    return any(phrase in text for phrase in phrases)


COMPILED_ADVICE_PATTERNS = tuple(re.compile(pattern) for pattern in MEDICAL_ADVICE_PATTERNS)


class KeywordGuardrail:
    def check_user_text(self, text: str) -> BlockReason | None:
        if contains_any(text.casefold(), MEDICAL_REQUEST_PHRASES):
            return BlockReason.MEDICAL_ADVICE
        return None

    def check_reply(self, text: str) -> BlockReason | None:
        folded = text.casefold()
        if contains_any(folded, HARD_BLOCK_PHRASES + HEBREW_HARD_BLOCK_PHRASES):
            return BlockReason.MEDICAL_ADVICE
        if any(pattern.search(folded) for pattern in COMPILED_ADVICE_PATTERNS):
            return BlockReason.MEDICAL_ADVICE
        if contains_any(folded, MEDICAL_TERMS) and contains_any(folded, DIAGNOSTIC_PHRASES):
            return BlockReason.MEDICAL_ADVICE
        return None
