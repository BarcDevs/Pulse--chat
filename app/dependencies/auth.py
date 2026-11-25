from hmac import compare_digest
from typing import Annotated
from uuid import UUID

from fastapi import Header, Request

from app.errors import error_factory


def require_internal_key(
    request: Request,
    x_internal_api_key: Annotated[str | None, Header()] = None,
) -> None:
    expected = request.app.state.settings.chat_internal_api_key.get_secret_value()
    if x_internal_api_key is None or not compare_digest(
        x_internal_api_key.encode(),
        expected.encode(),
    ):
        raise error_factory.unauthorized()


def get_user_id(x_user_id: Annotated[str | None, Header()] = None) -> UUID:
    if x_user_id is None:
        raise error_factory.missing_user()
    try:
        return UUID(x_user_id)
    except ValueError as error:
        raise error_factory.missing_user() from error
