from collections import Counter
from collections.abc import Iterable
from datetime import timedelta

import structlog

from app.constants.guardrail_checks import (
    MAX_RULE_LENGTH,
    GuardrailCheckType,
    GuardrailOutcome,
)
from app.db.chat_store import ChatStoreFactory
from app.db.clock import utc_now
from app.guardrails.guardrail import GuardrailHit
from app.models.guardrail_check import GuardrailCheck
from app.repositories.guardrail_check_repository import GuardrailCount
from app.schemas.chat.guardrail_stats_schema import (
    GuardrailRuleCount,
    GuardrailStatsOut,
    GuardrailSuspicionCount,
    GuardrailTotals,
)

logger = structlog.get_logger()


class GuardrailLogService:
    """Records every guardrail result, and counts them for the monitoring routines."""

    def __init__(self, open_store: ChatStoreFactory) -> None:
        self._open_store = open_store

    async def record(
        self,
        check_type: GuardrailCheckType,
        hit: GuardrailHit | None,
        fallback_used: bool = False,
        suspicion: int | None = None,
    ) -> None:
        outcome = GuardrailOutcome.FAILED if hit else GuardrailOutcome.PASSED
        rule = hit.rule[:MAX_RULE_LENGTH] if hit else None
        logger.info(
            'guardrail_checked',
            check_type=check_type,
            outcome=outcome,
            rule=rule,
            fallback_used=fallback_used,
            suspicion=suspicion,
        )
        try:
            async with self._open_store() as store:
                store.guardrail_checks.add(
                    GuardrailCheck(
                        day=utc_now().date(),
                        check_type=check_type,
                        outcome=outcome,
                        rule=rule,
                        fallback_used=fallback_used,
                        suspicion=suspicion,
                    )
                )
                await store.commit()
        except Exception:
            # Counting must never cost the user a reply.
            logger.exception('guardrail_check_not_stored')

    async def stats(self, days: int) -> GuardrailStatsOut:
        """Counts of the last `days` days, today included."""
        since = utc_now().date() - timedelta(days=days - 1)
        async with self._open_store() as store:
            counts = await store.guardrail_checks.counts_since(since)
        replies = [item for item in counts if item.check_type == GuardrailCheckType.REPLY]
        return GuardrailStatsOut(
            since=since,
            user_text=self._totals(
                item for item in counts if item.check_type == GuardrailCheckType.USER_TEXT
            ),
            reply=self._totals(replies),
            fallback_reply=self._totals(item for item in replies if item.fallback_used),
            rules=self._rules(counts),
            passed_reply_suspicion=self._suspicion(replies),
        )

    def _totals(self, counts: Iterable[GuardrailCount]) -> GuardrailTotals:
        by_outcome: Counter[str] = Counter()
        for item in counts:
            by_outcome[item.outcome] += item.count
        return GuardrailTotals(
            passed=by_outcome[GuardrailOutcome.PASSED],
            failed=by_outcome[GuardrailOutcome.FAILED],
        )

    def _suspicion(self, replies: Iterable[GuardrailCount]) -> list[GuardrailSuspicionCount]:
        by_score: Counter[int] = Counter()
        for item in replies:
            if item.suspicion is not None:
                by_score[item.suspicion] += item.count
        return [
            GuardrailSuspicionCount(score=score, count=count)
            for score, count in sorted(by_score.items())
        ]

    def _rules(self, counts: Iterable[GuardrailCount]) -> list[GuardrailRuleCount]:
        by_rule: Counter[tuple[str, str]] = Counter()
        for item in counts:
            if item.rule:
                by_rule[(item.check_type, item.rule)] += item.count
        return [
            GuardrailRuleCount(check_type=check_type, rule=rule, count=count)
            for (check_type, rule), count in by_rule.most_common()
        ]
