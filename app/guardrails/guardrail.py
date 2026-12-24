from dataclasses import dataclass
from typing import Protocol

from app.constants.events import BlockReason


@dataclass(frozen=True)
class GuardrailHit:
    reason: BlockReason
    # The phrase or pattern of ours that matched, never the text it matched in.
    rule: str


class Guardrail(Protocol):
    def check_user_text(self, text: str) -> GuardrailHit | None: ...

    def check_reply(self, text: str) -> GuardrailHit | None: ...
