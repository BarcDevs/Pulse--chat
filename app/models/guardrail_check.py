from datetime import date
from uuid import UUID, uuid4

from sqlalchemy import Boolean, Date, SmallInteger, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.guardrail_checks import MAX_RULE_LENGTH
from app.db.base import Base


class GuardrailCheck(Base):
    """One guardrail result. Anonymous on purpose: no user, no conversation, no text, and only the
    day, so a row cannot be matched to a message."""

    __tablename__ = 'guardrail_checks'

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    day: Mapped[date] = mapped_column(Date, index=True)
    check_type: Mapped[str] = mapped_column(String(16))
    outcome: Mapped[str] = mapped_column(String(16))
    rule: Mapped[str | None] = mapped_column(String(MAX_RULE_LENGTH), nullable=True)
    fallback_used: Mapped[bool] = mapped_column(Boolean)
    # 0 to 3, only for a reply that passed. See app/guardrails/suspicion_score.py.
    suspicion: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
