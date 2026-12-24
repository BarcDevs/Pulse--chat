from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.guardrail_check import GuardrailCheck


@dataclass(frozen=True)
class GuardrailCount:
    check_type: str
    outcome: str
    rule: str | None
    fallback_used: bool
    suspicion: int | None
    count: int


class GuardrailCheckRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, check: GuardrailCheck) -> None:
        self._session.add(check)

    async def counts_since(self, first_day: date) -> Sequence[GuardrailCount]:
        groups = (
            GuardrailCheck.check_type,
            GuardrailCheck.outcome,
            GuardrailCheck.rule,
            GuardrailCheck.fallback_used,
            GuardrailCheck.suspicion,
        )
        rows = await self._session.execute(
            select(*groups, func.count()).where(GuardrailCheck.day >= first_day).group_by(*groups)
        )
        return [GuardrailCount(*row) for row in rows]
