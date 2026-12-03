from enum import StrEnum

MAX_MESSAGE_LENGTH = 4000
MAX_FIRST_NAME_LENGTH = 100
TITLE_MAX_LENGTH = 60
HISTORY_WINDOW = 20


class MessageRole(StrEnum):
    USER = 'user'
    ASSISTANT = 'assistant'


class MessageStatus(StrEnum):
    COMPLETE = 'complete'
    STREAMING = 'streaming'
    FAILED = 'failed'
    BLOCKED = 'blocked'


class Locale(StrEnum):
    HE = 'he'
    EN = 'en'
