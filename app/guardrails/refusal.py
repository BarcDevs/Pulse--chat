import re

from app.constants.guardrail_refusals import (
    CLAUSE_BREAK_PATTERN,
    REFUSAL_PATTERN,
    REFUSAL_UNDONE_PATTERN,
)

CLAUSE_BREAK = re.compile(CLAUSE_BREAK_PATTERN)
REFUSAL = re.compile(REFUSAL_PATTERN)
REFUSAL_UNDONE = re.compile(REFUSAL_UNDONE_PATTERN)


def is_refused(text: str, position: int) -> bool:
    """Whether the words at `position` are what the clause refuses to give."""
    clause = CLAUSE_BREAK.split(text[:position])[-1]
    refusal = REFUSAL.search(clause)
    return refusal is not None and not REFUSAL_UNDONE.search(clause, refusal.end())
