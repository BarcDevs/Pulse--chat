from enum import StrEnum


class EventType(StrEnum):
    DELTA = 'message.delta'
    COMPLETE = 'message.complete'
    FAILED = 'message.failed'
    BLOCKED = 'message.blocked'


class FailureCode(StrEnum):
    LLM_ERROR = 'llm_error'


class BlockReason(StrEnum):
    OFF_TOPIC = 'off_topic'
    MEDICAL_ADVICE = 'medical_advice'


TEXT_KEY = 'text'
CODE_KEY = 'code'
REASON_KEY = 'reason'
SUGGESTIONS_KEY = 'suggestions'
FALLBACK_USED_KEY = 'fallback_used'
