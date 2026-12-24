from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.constants.guardrail_checks import DEFAULT_STATS_DAYS, MAX_STATS_DAYS
from app.dependencies.auth import require_internal_key
from app.schemas.chat.guardrail_stats_schema import GuardrailStatsOut
from app.services.guardrail_log_service import GuardrailLogService

# No user id: the numbers are anonymous. The Node server exposes them to the monitoring routines.
router = APIRouter(dependencies=[Depends(require_internal_key)])


def get_guardrail_log(request: Request) -> GuardrailLogService:
    service: GuardrailLogService = request.app.state.guardrail_log
    return service


@router.get('/guardrail-stats')
async def get_guardrail_stats(
    guardrail_log: Annotated[GuardrailLogService, Depends(get_guardrail_log)],
    days: Annotated[int, Query(ge=1, le=MAX_STATS_DAYS)] = DEFAULT_STATS_DAYS,
) -> GuardrailStatsOut:
    return await guardrail_log.stats(days)
