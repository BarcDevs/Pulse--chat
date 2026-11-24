from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Protocol

from app.constants.chat import MessageRole
from app.schemas.chat.send_message_schema import ChatContext


@dataclass(frozen=True)
class ProviderMessage:
    role: MessageRole
    content: str


class LlmProvider(Protocol):
    def stream_reply(
        self,
        history: Sequence[ProviderMessage],
        context: ChatContext,
    ) -> AsyncIterator[str]: ...

    async def complete(self, system_prompt: str, user_text: str) -> str: ...
