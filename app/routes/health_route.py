from fastapi import APIRouter, Request
from sqlalchemy import text

from app.errors import error_factory

router = APIRouter()


@router.get('/health')
async def health(request: Request) -> dict[str, str]:
    try:
        async with request.app.state.session_factory() as session:
            await session.execute(text('SELECT 1'))
    except Exception as error:
        raise error_factory.unavailable() from error
    return {'status': 'ok'}
