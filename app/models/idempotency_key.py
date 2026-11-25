from datetime import datetime
from uuid import UUID

from sqlalchemy import ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.idempotency import MAX_IDEMPOTENCY_KEY_LENGTH
from app.db.base import Base
from app.db.clock import utc_now
from app.db.utc_datetime import UtcDateTime


class IdempotencyKey(Base):
    __tablename__ = 'idempotency_keys'

    user_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    key: Mapped[str] = mapped_column(String(MAX_IDEMPOTENCY_KEY_LENGTH), primary_key=True)
    conversation_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey('conversations.id', ondelete='CASCADE'),
    )
    message_id: Mapped[UUID] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now, index=True)
