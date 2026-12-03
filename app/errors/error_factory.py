from http import HTTPStatus

from app.constants.error_codes import ErrorCode
from app.errors.app_error import AppError


def missing_user() -> AppError:
    return AppError(HTTPStatus.BAD_REQUEST, ErrorCode.MISSING_USER, 'Missing or invalid user id')


def unauthorized() -> AppError:
    return AppError(HTTPStatus.UNAUTHORIZED, ErrorCode.UNAUTHORIZED, 'Unauthorized')


def not_found(resource: str) -> AppError:
    return AppError(HTTPStatus.NOT_FOUND, ErrorCode.NOT_FOUND, f'{resource} not found')


def validation(message: str) -> AppError:
    return AppError(HTTPStatus.UNPROCESSABLE_ENTITY, ErrorCode.VALIDATION_ERROR, message)


def rate_limited(retry_after_seconds: int) -> AppError:
    return AppError(
        HTTPStatus.TOO_MANY_REQUESTS,
        ErrorCode.RATE_LIMITED,
        'Too many requests',
        {'Retry-After': str(retry_after_seconds)},
    )


def unavailable() -> AppError:
    return AppError(HTTPStatus.SERVICE_UNAVAILABLE, ErrorCode.UNAVAILABLE, 'Service unavailable')


def summary_failed() -> AppError:
    return AppError(HTTPStatus.BAD_GATEWAY, ErrorCode.UNAVAILABLE, 'Could not summarize the chat')
