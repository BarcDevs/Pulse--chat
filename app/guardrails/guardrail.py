from typing import Protocol

from app.constants.events import BlockReason


class Guardrail(Protocol):
    def check_user_text(self, text: str) -> BlockReason | None: ...

    def check_reply(self, text: str) -> BlockReason | None: ...
