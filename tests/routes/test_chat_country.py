from collections.abc import AsyncIterator, Sequence

import pytest
from httpx import AsyncClient

from app.providers.llm_provider import LlmProvider, ProviderMessage
from app.schemas.chat.send_message_schema import ChatContext
from tests.conftest import API_PREFIX

MESSAGES = f'{API_PREFIX}/messages'
CONTEXTS: list[ChatContext] = []


class RecordingProvider:
    def __init__(self) -> None:
        self.located: list[str] = []

    async def stream_reply(
        self,
        history: Sequence[ProviderMessage],
        context: ChatContext,
    ) -> AsyncIterator[str]:
        CONTEXTS.append(context)
        yield 'ok'

    async def complete(self, system_prompt: str, user_text: str) -> str:
        self.located.append(user_text)
        return 'US' if 'IL' in user_text else 'IL'


@pytest.fixture
def provider() -> LlmProvider | None:
    CONTEXTS.clear()
    return RecordingProvider()


async def test_location_is_resolved_into_the_prompt_context(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    body = {'content': 'hi', 'context': {'location': 'Chicago, IL'}}
    assert (await client.post(MESSAGES, json=body, headers=auth_headers)).status_code == 202
    assert CONTEXTS[-1].country == 'US'


async def test_no_location_defaults_to_israel(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    await client.post(MESSAGES, json={'content': 'hi'}, headers=auth_headers)
    assert CONTEXTS[-1].country == 'IL'


async def test_country_override_wins_over_location(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    body = {'content': 'hi', 'context': {'location': 'Tel Aviv', 'country': 'fr'}}
    await client.post(MESSAGES, json=body, headers=auth_headers)
    assert CONTEXTS[-1].country == 'FR'


async def test_too_long_location_is_422(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    body = {'content': 'hi', 'context': {'location': 'x' * 201}}
    assert (await client.post(MESSAGES, json=body, headers=auth_headers)).status_code == 422
