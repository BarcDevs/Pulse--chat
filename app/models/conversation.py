from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.constants.chat import TITLE_MAX_LENGTH, Locale
from app.db.base import Base
from app.db.clock import utc_now
from app.db.utc_datetime import UtcDateTime
from app.models.message import Message


class Conversation(Base):
    __tablename__ = 'conversations'

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    title: Mapped[str] = mapped_column(String(TITLE_MAX_LENGTH))
    locale: Mapped[str] = mapped_column(
        String(2),
        default=Locale.HE,
        server_default=Locale.HE.value,
    )
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now, index=True)
    messages: Mapped[list[Message]] = relationship(
        cascade='all, delete-orphan',
        order_by='Message.created_at',
    )
