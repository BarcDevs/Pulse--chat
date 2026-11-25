from http import HTTPStatus

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.constants.error_codes import ErrorCode
from app.errors.app_error import AppError

logger = structlog.get_logger()


def build_error_response(
    request: Request,
    status_code: int,
    code: ErrorCode,
    message: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = {
        'error': {
            'code': code,
            'message': message,
            'request_id': getattr(request.state, 'request_id', None),
        },
    }
    return JSONResponse(body, status_code=status_code, headers=headers)


async def handle_app_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    return build_error_response(request, exc.status_code, exc.code, exc.message, exc.headers)


async def handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    message = '; '.join(
        f'{".".join(str(part) for part in error["loc"])}: {error["msg"]}' for error in exc.errors()
    )
    return build_error_response(
        request,
        HTTPStatus.UNPROCESSABLE_ENTITY,
        ErrorCode.VALIDATION_ERROR,
        message,
    )


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error('unhandled_error', exc_info=exc)
    return build_error_response(
        request,
        HTTPStatus.INTERNAL_SERVER_ERROR,
        ErrorCode.INTERNAL,
        'Internal error',
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
