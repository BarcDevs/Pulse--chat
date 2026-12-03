from collections.abc import AsyncIterator, Sequence
from uuid import uuid4

import pytest
from httpx import AsyncClient

from app.constants.headers import API_KEY_HEADER, USER_ID_HEADER
from app.constants.summary import TITLE_PROMPT
from app.errors.llm_error import LlmError
from app.providers.llm_provider import LlmProvider, ProviderMessage
from app.schemas.chat.send_message_schema import ChatContext
from tests.conftest import API_KEY, API_PREFIX

MESSAGES = f'{API_PREFIX}/messages'
CONVERSATIONS = f'{API_PREFIX}/conversations'
SUMMARY = 'You talked about sleep.'
TITLE = 'Trouble sleeping'


class SummaryProvider:
    def __init__(self) -> None:
        self.locales: list[str] = []
        self.broken = False
        self.title_broken = False

    async def stream_reply(
        self,
        history: Sequence[ProviderMessage],
        context: ChatContext,
    ) -> AsyncIterator[str]:
        self.locales.append(context.locale)
        yield 'ok'

    async def complete(self, system_prompt: str, user_text: str) -> str:
        if self.broken:
            raise LlmError('down')
        if not system_prompt.startswith(TITLE_PROMPT):
            return SUMMARY
        if self.title_broken:
            raise LlmError('down')
        return TITLE


@pytest.fixture
def provider() -> LlmProvider:
    return SummaryProvider()


async def _start(client: AsyncClient, headers: dict[str, str], locale: str) -> str:
    body = {'content': 'I cannot sleep', 'context': {'locale': locale}}
    response = await client.post(MESSAGES, json=body, headers=headers)
    return str(response.json()['conversation_id'])


async def test_replies_keep_the_starting_locale(
    client: AsyncClient,
    auth_headers: dict[str, str],
    provider: SummaryProvider,
) -> None:
    conversation_id = await _start(client, auth_headers, 'en')
    body = {'conversation_id': conversation_id, 'content': 'more', 'context': {'locale': 'he'}}
    await client.post(MESSAGES, json=body, headers=auth_headers)
    assert provider.locales == ['en', 'en']
    listed = (await client.get(CONVERSATIONS, headers=auth_headers)).json()['items'][0]
    assert listed['locale'] == 'en'


async def test_continue_opens_a_new_chat_with_a_summary(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    url = f'{CONVERSATIONS}/{await _start(client, auth_headers, "en")}/continue'
    response = await client.post(url, json={'locale': 'he'}, headers=auth_headers)
    assert response.status_code == 201
    assert response.json()['locale'] == 'he'
    assert response.json()['title'] == TITLE
    messages_url = f'{CONVERSATIONS}/{response.json()["id"]}/messages'
    items = (await client.get(messages_url, headers=auth_headers)).json()['items']
    assert [(item['role'], item['content'], item['is_summary']) for item in items] == [
        ('assistant', SUMMARY, True),
    ]


async def test_continue_keeps_the_old_title_when_translating_it_fails(
    client: AsyncClient,
    auth_headers: dict[str, str],
    provider: SummaryProvider,
) -> None:
    url = f'{CONVERSATIONS}/{await _start(client, auth_headers, "en")}/continue'
    provider.title_broken = True
    response = await client.post(url, json={'locale': 'he'}, headers=auth_headers)
    assert response.status_code == 201
    assert response.json()['title'] == 'I cannot sleep'


async def test_continue_creates_nothing_when_the_model_fails(
    client: AsyncClient,
    auth_headers: dict[str, str],
    provider: SummaryProvider,
) -> None:
    url = f'{CONVERSATIONS}/{await _start(client, auth_headers, "en")}/continue'
    provider.broken = True
    response = await client.post(url, json={'locale': 'he'}, headers=auth_headers)
    assert response.status_code == 502
    listed = (await client.get(CONVERSATIONS, headers=auth_headers)).json()['items']
    assert len(listed) == 1


async def test_continue_of_another_users_chat_is_not_found(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    url = f'{CONVERSATIONS}/{await _start(client, auth_headers, "en")}/continue'
    stranger = {API_KEY_HEADER: API_KEY, USER_ID_HEADER: str(uuid4())}
    response = await client.post(url, json={'locale': 'he'}, headers=stranger)
    assert response.status_code == 404
