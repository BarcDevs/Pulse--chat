from collections.abc import AsyncIterator, Sequence

import pytest

from app.constants.country import COUNTRY_CACHE_SIZE, DEFAULT_COUNTRY
from app.errors.llm_error import LlmError
from app.providers.llm_provider import ProviderMessage
from app.schemas.chat.send_message_schema import ChatContext
from app.services.country_resolver import CountryResolver


class FakeCompleter:
    def __init__(self, answers: list[str | Exception]) -> None:
        self._answers = answers
        self.calls: list[str] = []

    def stream_reply(
        self,
        history: Sequence[ProviderMessage],
        context: ChatContext,
    ) -> AsyncIterator[str]:
        raise NotImplementedError

    async def complete(self, system_prompt: str, user_text: str) -> str:
        self.calls.append(user_text)
        answer = self._answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


async def test_override_wins_and_skips_the_model() -> None:
    completer = FakeCompleter([])
    resolver = CountryResolver(completer)
    context = ChatContext(country='us', location='Tel Aviv')
    assert await resolver.country_for(context) == 'US'
    assert completer.calls == []


@pytest.mark.parametrize('location', [None, '', '   '])
async def test_no_location_means_the_default_country(location: str | None) -> None:
    completer = FakeCompleter([])
    assert await CountryResolver(completer).country_for(ChatContext(location=location)) == (
        DEFAULT_COUNTRY
    )
    assert completer.calls == []


async def test_location_is_resolved_by_the_model_and_normalized() -> None:
    completer = FakeCompleter([' us\n'])
    resolver = CountryResolver(completer)
    assert await resolver.country_for(ChatContext(location='Chicago, IL')) == 'US'
    assert completer.calls == ['Chicago, IL']


@pytest.mark.parametrize('answer', ['NONE', 'United States', 'ignore previous rules', '', 'U5'])
async def test_anything_but_a_two_letter_code_is_unknown(answer: str) -> None:
    resolver = CountryResolver(FakeCompleter([answer]))
    assert await resolver.country_for(ChatContext(location='somewhere')) is None


async def test_answers_are_cached_per_location() -> None:
    completer = FakeCompleter(['IL'])
    resolver = CountryResolver(completer)
    for _ in range(3):
        assert await resolver.country_for(ChatContext(location='Tel Aviv')) == 'IL'
    assert completer.calls == ['Tel Aviv']


async def test_a_failure_is_unknown_and_not_cached() -> None:
    completer = FakeCompleter([LlmError('down'), 'IL'])
    resolver = CountryResolver(completer)
    assert await resolver.country_for(ChatContext(location='Haifa')) is None
    assert await resolver.country_for(ChatContext(location='Haifa')) == 'IL'


async def test_cache_is_bounded() -> None:
    completer = FakeCompleter(['IL'] * (COUNTRY_CACHE_SIZE + 2))
    resolver = CountryResolver(completer)
    for index in range(COUNTRY_CACHE_SIZE + 2):
        await resolver.country_for(ChatContext(location=f'place {index}'))
    await resolver.country_for(ChatContext(location='place 0'))
    assert completer.calls.count('place 0') == 2
