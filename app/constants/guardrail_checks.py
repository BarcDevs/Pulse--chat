from enum import StrEnum

MAX_RULE_LENGTH = 200
DEFAULT_STATS_DAYS = 7
MAX_STATS_DAYS = 365


class GuardrailCheckType(StrEnum):
    USER_TEXT = 'user_text'
    REPLY = 'reply'


class GuardrailOutcome(StrEnum):
    PASSED = 'passed'
    FAILED = 'failed'
