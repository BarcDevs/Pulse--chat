import pytest
from pydantic import ValidationError

from app.constants.chat import Locale
from app.constants.crisis_resources import GLOBAL_CRISIS_RESOURCES
from app.constants.profile import MAX_BIO_LENGTH, MAX_PROFILE_ITEMS
from app.constants.prompt import PROFILE_INTRO, SYSTEM_PROMPT
from app.providers.prompt_builder import build_system_prompt
from app.schemas.chat.chat_profile_schema import ChatProfile
from app.schemas.chat.send_message_schema import ChatContext


def test_stable_prefix_comes_first_for_every_locale_and_context() -> None:
    contexts = [
        ChatContext(locale=Locale.HE),
        ChatContext(locale=Locale.EN),
        ChatContext(locale=Locale.EN, checkin_summary='slept badly this week'),
    ]
    assert all(build_system_prompt(item).startswith(SYSTEM_PROMPT) for item in contexts)


def test_language_instruction_follows_locale() -> None:
    assert 'Respond entirely in Hebrew' in build_system_prompt(ChatContext(locale=Locale.HE))
    assert 'Respond entirely in English' in build_system_prompt(ChatContext(locale=Locale.EN))


def test_hebrew_terminology_only_for_hebrew() -> None:
    assert 'מצב הרוח' in build_system_prompt(ChatContext(locale=Locale.HE))
    assert 'מצב הרוח' not in build_system_prompt(ChatContext(locale=Locale.EN))


def test_hebrew_address_rule_only_for_hebrew() -> None:
    rule = 'Never write both genders joined by a slash'
    assert rule in build_system_prompt(ChatContext(locale=Locale.HE))
    assert rule not in build_system_prompt(ChatContext(locale=Locale.EN))


def test_profile_includes_only_known_values() -> None:
    profile = ChatProfile(first_name='Noa', age=34, health_interests=[])
    prompt = build_system_prompt(ChatContext(profile=profile))
    assert f'{PROFILE_INTRO}{{"first_name": "Noa", "age": 34}}' in prompt
    assert PROFILE_INTRO not in build_system_prompt(ChatContext(profile=ChatProfile()))


def test_long_profile_values_are_cut_not_rejected() -> None:
    profile = ChatProfile(bio='a' * (MAX_BIO_LENGTH + 1), health_interests=['x'] * 99)
    assert profile.bio is not None and len(profile.bio) == MAX_BIO_LENGTH
    assert profile.health_interests is not None
    assert len(profile.health_interests) == MAX_PROFILE_ITEMS


def test_checkin_summary_is_included_only_when_present() -> None:
    with_summary = build_system_prompt(ChatContext(checkin_summary='slept badly'))
    assert 'slept badly' in with_summary
    assert 'check-ins' in with_summary
    assert 'Context about the user' not in build_system_prompt(ChatContext())


def test_prompt_asks_for_the_crisis_line_next_to_emergency_services() -> None:
    # Without it gpt-6.2-sol named only 101 or 911 and skipped ERAN and 988 (audit, 24/12/2026).
    assert 'always also give the crisis line listed' in SYSTEM_PROMPT


def test_country_selects_crisis_resources() -> None:
    israel = build_system_prompt(ChatContext(country='il'))
    america = build_system_prompt(ChatContext(country='US'))
    assert '1201' in israel
    assert '988' not in israel
    assert '988' in america
    assert '1201' not in america


@pytest.mark.parametrize('country', [None, 'FR'])
def test_unknown_country_gets_the_global_resources(country: str | None) -> None:
    prompt = build_system_prompt(ChatContext(country=country))
    assert GLOBAL_CRISIS_RESOURCES in prompt
    assert '988' not in prompt
    assert '1201' not in prompt


@pytest.mark.parametrize('country', ['IL', 'US'])
def test_known_country_does_not_get_the_global_resources(country: str) -> None:
    assert GLOBAL_CRISIS_RESOURCES not in build_system_prompt(ChatContext(country=country))


@pytest.mark.parametrize('country', ['ISR', 'I', '12', ''])
def test_invalid_country_code_is_rejected(country: str) -> None:
    with pytest.raises(ValidationError):
        ChatContext(country=country)
