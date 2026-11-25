from enum import StrEnum


class ErrorCode(StrEnum):
    MISSING_USER = 'missing_user'
    UNAUTHORIZED = 'unauthorized'
    NOT_FOUND = 'not_found'
    VALIDATION_ERROR = 'validation_error'
    RATE_LIMITED = 'rate_limited'
    UNAVAILABLE = 'unavailable'
    INTERNAL = 'internal'
