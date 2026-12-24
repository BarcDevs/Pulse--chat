import re

from app.constants.guardrail_suspicion import MEDICAL_TERM_PATTERN, MEDICATION_PATTERN

MEDICAL_TERM = re.compile(MEDICAL_TERM_PATTERN)
MEDICATION = re.compile(MEDICATION_PATTERN)


def suspicion_score(user_text: str, reply: str) -> int:
    """0 to 3 for a reply that passed: one point each for a medical term in it, a medication or dose
    in it, and a user message about either. High means worth a look, not wrong."""
    asked = user_text.casefold()
    answered = reply.casefold()
    return sum(
        (
            bool(MEDICAL_TERM.search(answered)),
            bool(MEDICATION.search(answered)),
            bool(MEDICAL_TERM.search(asked) or MEDICATION.search(asked)),
        )
    )
