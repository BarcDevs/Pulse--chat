import asyncio
from collections.abc import AsyncIterator, Sequence

import pytest

from app.constants.chat import Locale
from app.constants.events import BlockReason
from app.constants.suggestions import MAX_SUGGESTION_LENGTH, SUGGESTION_LANGUAGES
from app.providers.llm_provider import ProviderMessage
from app.schemas.chat.send_message_schema import ChatContext
from app.services import suggestion_service
from app.services.suggestion_service import SuggestionService


class Completer:
    def __init__(self, answer: str | Exception | None = None, slow: bool = False) -> None:
        self._answer = answer
        self._slow = slow
        self.prompts: list[str] = []

    def stream_reply(
        self,
        history: Sequence[ProviderMessage],
        context: ChatContext,
    ) -> AsyncIterator[str]:
        raise NotImplementedError

    async def complete(self, system_prompt: str, user_text: str) -> str:
        self.prompts.append(system_prompt)
        if self._slow:
            await asyncio.sleep(1)
        if isinstance(self._answer, Exception):
            raise self._answer
        return self._answer or ''


class BlockWord:
    def check_user_text(self, text: str) -> BlockReason | None:
        return None

    def check_reply(self, text: str) -> BlockReason | None:
        return BlockReason.MEDICAL_ADVICE if 'dosage' in text else None


async def suggest(answer: str | Exception, locale: Locale = Locale.EN) -> list[str]:
    return await SuggestionService(Completer(answer), BlockWord()).suggest('hi', 'hello', locale)


async def test_keeps_up_to_three_clean_unique_chips() -> None:
    assert await suggest('["a", " b ", "a", "c", "d"]') == ['a', 'b', 'c']


async def test_reads_the_array_out_of_a_fenced_answer() -> None:
    assert await suggest('```json\n["one", "two"]\n```') == ['one', 'two']


@pytest.mark.parametrize('answer', ['', 'no list here', '{"a": 1}', '[1, 2]', '["ok"', '[]'])
async def test_unusable_answers_give_no_chips(answer: str) -> None:
    assert await suggest(answer) == []


async def test_drops_empty_overlong_and_guardrailed_chips() -> None:
    too_long = 'x' * (MAX_SUGGESTION_LENGTH + 1)
    answer = f'["", "{too_long}", "what dosage?", "fine"]'
    assert await suggest(answer) == ['fine']


async def test_model_error_gives_no_chips() -> None:
    assert await suggest(RuntimeError('down')) == []


async def test_slow_model_times_out_to_no_chips(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(suggestion_service, 'SUGGESTION_TIMEOUT_SECONDS', 0.05)
    service = SuggestionService(Completer('["late"]', slow=True), BlockWord())
    assert await service.suggest('hi', 'hello', Locale.EN) == []


@pytest.mark.parametrize('locale', list(Locale))
async def test_prompt_names_the_reply_language(locale: Locale) -> None:
    completer = Completer('[]')
    await SuggestionService(completer, BlockWord()).suggest('hi', 'hello', locale)
    assert SUGGESTION_LANGUAGES[locale] in completer.prompts[0]
