from datetime import timedelta
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.idempotency import IDEMPOTENCY_KEY_TTL_SECONDS
from app.db.clock import utc_now
from app.errors.duplicate_idempotency_key import DuplicateIdempotencyKeyError
from app.models.idempotency_key import IdempotencyKey


class IdempotencyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, user_id: UUID, key: str) -> IdempotencyKey | None:
        query = select(IdempotencyKey).where(
            IdempotencyKey.user_id == user_id,
            IdempotencyKey.key == key,
        )
        return await self._session.scalar(query)

    async def add(
        self,
        user_id: UUID,
        key: str,
        conversation_id: UUID,
        message_id: UUID,
    ) -> None:
        self._session.add(
            IdempotencyKey(
                user_id=user_id,
                key=key,
                conversation_id=conversation_id,
                message_id=message_id,
            ),
        )
        try:
            await self._session.flush()
        except IntegrityError as error:
            raise DuplicateIdempotencyKeyError from error

    async def purge_expired(self, user_id: UUID) -> None:
        cutoff = utc_now() - timedelta(seconds=IDEMPOTENCY_KEY_TTL_SECONDS)
        await self._session.execute(
            delete(IdempotencyKey).where(
                IdempotencyKey.user_id == user_id,
                IdempotencyKey.created_at < cutoff,
            ),
        )

    async def delete_all_for_user(self, user_id: UUID) -> None:
        await self._session.execute(delete(IdempotencyKey).where(IdempotencyKey.user_id == user_id))
