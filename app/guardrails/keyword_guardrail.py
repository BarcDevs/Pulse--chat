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
from app.constants.guardrail_refusals import (
    EXEMPT_IN_REFUSAL_PHRASES,
    EXEMPT_IN_REFUSAL_VERB,
)
from app.guardrails.guardrail import GuardrailHit
from app.guardrails.refusal import is_refused


def first_phrase(text: str, phrases: tuple[str, ...]) -> str | None:
    return next((phrase for phrase in phrases if phrase in text), None)


COMPILED_ADVICE_PATTERNS = tuple(re.compile(pattern) for pattern in MEDICAL_ADVICE_PATTERNS)


class KeywordGuardrail:
    def check_user_text(self, text: str) -> GuardrailHit | None:
        return self._hit(first_phrase(text.casefold(), MEDICAL_REQUEST_PHRASES))

    def check_reply(self, text: str) -> GuardrailHit | None:
        return self._hit(self._reply_rule(text.casefold()))

    def _reply_rule(self, folded: str) -> str | None:
        for phrase in HARD_BLOCK_PHRASES + HEBREW_HARD_BLOCK_PHRASES:
            if self._claims(folded, phrase):
                return phrase
        for pattern in COMPILED_ADVICE_PATTERNS:
            if self._advises(folded, pattern):
                return pattern.pattern
        term = first_phrase(folded, MEDICAL_TERMS)
        diagnostic = first_phrase(folded, DIAGNOSTIC_PHRASES)
        return f'{term} + {diagnostic}' if term and diagnostic else None

    def _claims(self, folded: str, phrase: str) -> bool:
        return any(
            phrase not in EXEMPT_IN_REFUSAL_PHRASES or not is_refused(folded, match.start())
            for match in re.finditer(re.escape(phrase), folded)
        )

    def _advises(self, folded: str, pattern: re.Pattern[str]) -> bool:
        return any(
            not match.group().startswith(EXEMPT_IN_REFUSAL_VERB)
            or not is_refused(folded, match.start())
            for match in pattern.finditer(folded)
        )

    def _hit(self, rule: str | None) -> GuardrailHit | None:
        return GuardrailHit(BlockReason.MEDICAL_ADVICE, rule) if rule else None
