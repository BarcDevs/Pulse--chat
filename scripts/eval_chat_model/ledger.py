"""Real spend, kept on disk so generation and judging share one limit."""

import json
from pathlib import Path

from scripts.eval_chat_model.models import CallResult, Candidate

TOKENS_PER_PRICE_UNIT = 1_000_000
TOTAL = 'total'


class BudgetExceededError(Exception):
    pass


def call_cost(candidate: Candidate, call: CallResult) -> float:
    spent = call.input_tokens * candidate.in_per_m + call.output_tokens * candidate.out_per_m
    return spent / TOKENS_PER_PRICE_UNIT


class Ledger:
    def __init__(self, path: Path, limits: dict[str, float]) -> None:
        self._path = path
        self._limits = limits
        self.spent: dict[str, float] = (
            json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        )

    def check(self, vendor: str) -> None:
        for name in (TOTAL, vendor):
            limit = self._limits.get(name)
            if limit is not None and self.spent.get(name, 0.0) >= limit:
                raise BudgetExceededError(f'{name} budget of {limit} USD is used up')

    def add(self, vendor: str, cost: float) -> None:
        for name in (TOTAL, vendor):
            self.spent[name] = self.spent.get(name, 0.0) + cost
        self._path.write_text(json.dumps(self.spent, indent=2), encoding='utf-8')
