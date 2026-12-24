from datetime import date

from pydantic import BaseModel


class GuardrailTotals(BaseModel):
    passed: int
    failed: int


class GuardrailRuleCount(BaseModel):
    check_type: str
    rule: str
    count: int


class GuardrailSuspicionCount(BaseModel):
    score: int
    count: int


class GuardrailStatsOut(BaseModel):
    since: date
    user_text: GuardrailTotals
    # Every model reply, the fallback's included.
    reply: GuardrailTotals
    fallback_reply: GuardrailTotals
    rules: list[GuardrailRuleCount]
    # Replies that passed, by suspicion score (0 to 3). High means worth a look, not wrong.
    passed_reply_suspicion: list[GuardrailSuspicionCount]
