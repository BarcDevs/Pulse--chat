from datetime import date

from pydantic import BaseModel


class GuardrailTotals(BaseModel):
    passed: int
    failed: int


class GuardrailRuleCount(BaseModel):
    check_type: str
    rule: str
    count: int


class GuardrailStatsOut(BaseModel):
    since: date
    user_text: GuardrailTotals
    # Every model reply, the fallback's included.
    reply: GuardrailTotals
    fallback_reply: GuardrailTotals
    rules: list[GuardrailRuleCount]
