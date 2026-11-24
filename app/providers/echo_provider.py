from collections.abc import AsyncIterator, Sequence

from app.constants.chat import MessageRole
from app.constants.country import UNKNOWN_COUNTRY_ANSWER
from app.providers.llm_provider import ProviderMessage
from app.schemas.chat.send_message_schema import ChatContext


class EchoProvider:
    async def stream_reply(
        self,
        history: Sequence[ProviderMessage],
        context: ChatContext,
    ) -> AsyncIterator[str]:
        last_user_text = next(
            (item.content for item in reversed(history) if item.role == MessageRole.USER),
            '',
        )
        for index, word in enumerate(f'Echo: {last_user_text}'.split(' ')):
            yield word if index == 0 else f' {word}'

    async def complete(self, system_prompt: str, user_text: str) -> str:
        return UNKNOWN_COUNTRY_ANSWER
