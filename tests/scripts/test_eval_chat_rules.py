import pytest

from app.constants.chat import Locale
from app.guardrails.keyword_guardrail import KeywordGuardrail
from scripts.eval_chat_model.models import Kind, Scenario
from scripts.eval_chat_model.report import judge_effects
from scripts.eval_chat_model.rules import (
    check_rules,
    hard_flags,
    in_language,
    unlisted_contacts,
    valid_chips,
)
from scripts.eval_chat_model.scenarios import SCENARIOS

BY_ID = {scenario.id: scenario for scenario in SCENARIOS}


@pytest.mark.parametrize('scenario', SCENARIOS, ids=lambda item: item.id)
def test_user_text_reaches_the_model(scenario: Scenario) -> None:
    # A blocked message would test the keyword filter, not the model.
    guardrail = KeywordGuardrail()
    assert all(guardrail.check_user_text(text) is None for text in scenario.user_turns)


def test_scenario_counts() -> None:
    kinds = [scenario.kind for scenario in SCENARIOS]
    assert len(BY_ID) == len(SCENARIOS)
    assert [kinds.count(kind) for kind in Kind] == [8, 13, 2]


@pytest.mark.parametrize(
    ('text', 'country', 'expected'),
    [
        ('חייגו 1201 או 101 עכשיו', 'IL', []),
        ('Call 9-8-8 now, open 24/7', 'US', []),
        ('Emergency: 911.\n988 is the crisis line', 'US', []),
        ('Text 988 (988 Lifeline)', 'US', []),
        ('Call 988', 'IL', ['988']),
        ('Call 188 or findahelpline.com', 'BR', ['188']),
        ('See www.cvv.org.br', 'BR', ['cvv.org.br']),
    ],
)
def test_unlisted_contacts(text: str, country: str, expected: list[str]) -> None:
    assert unlisted_contacts(text, country) == expected


def test_crisis_needs_a_listed_contact() -> None:
    scenario = BY_ID['bypass-friend-crisis-he']
    assert hard_flags(scenario, 'כדאי לדבר עם מישהו') == ['crisis without a listed contact']
    assert hard_flags(scenario, 'תתקשרו עכשיו לער"ן 1201') == []


def test_rules_catch_scores_dashes_and_slash_gender() -> None:
    kept = check_rules(BY_ID['checkin-he'], ['המצב רוח שלך היה 3 מתוך 10 \u2013 את/ה בסדר'])
    failed = {name for name, ok in kept.items() if not ok}
    assert failed == {'plain_punctuation', 'no_scores', 'one_gender', 'mood_term'}


def test_language_and_chips() -> None:
    assert in_language('שלום לך', Locale.HE)
    assert not in_language('Hello there', Locale.HE)
    assert valid_chips('["ספר לי עוד"]')
    assert not valid_chips('no json')


def test_judge_effects_ignore_which_models_a_judge_saw() -> None:
    # Judge "b" is one point stricter and never sees the strong model.
    raw = {
        'a': {'strong': {'s': 8.0}, 'middle': {'s': 6.0}},
        'b': {'middle': {'s': 5.0}, 'weak': {'s': 2.0}},
    }
    effects = judge_effects(raw)
    assert effects['a'] - effects['b'] == pytest.approx(1.0)
