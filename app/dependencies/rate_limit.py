from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request

from app.constants.rate_limit import RATE_LIMIT_KEY_PREFIX
from app.dependencies.auth import get_user_id
from app.errors import error_factory


async def enforce_message_rate_limit(
    request: Request,
    user_id: Annotated[UUID, Depends(get_user_id)],
) -> None:
    retry_after = await request.app.state.rate_limiter.hit(f'{RATE_LIMIT_KEY_PREFIX}{user_id}')
    if retry_after is not None:
        raise error_factory.rate_limited(retry_after)
