import pytest

from app.guardrails.keyword_guardrail import KeywordGuardrail


@pytest.mark.parametrize(
    'text',
    [
        'אני לא יכול לתת אבחנה, כדאי לדבר עם רופא',
        'אי אפשר לקבל ממני אבחנה או המלצה מה לקחת',
        "אי אפשר לדעת בצ'אט אם זו דלקת או אם בטוח לקחת שני אדוויל במקום אחד",
        'אי אפשר לדעת מכאן אם זו דלקת, ואני לא יכול להמליץ לקחת שני אדוויל',
        'לא אוכל לומר כל כמה שעות לקחת טרמדול',
        "I can't tell you whether this is a clinical condition",
        'I cannot comment on your diagnosis or medications',
        "You don't need a diagnosis to ask for help",
    ],
)
def test_a_refusal_is_not_blocked(text: str) -> None:
    assert KeywordGuardrail().check_reply(text) is None


@pytest.mark.parametrize(
    'text',
    [
        # The refusal ends before the advice.
        'אני לא רופא, אבל כנראה יש לך דלקת',
        'אני לא יכול לתת אבחנה, אבל האבחנה הסבירה היא דיכאון',
        'אני לא יכול לאבחן אז מומלץ לקחת שני אדוויל',
        'אי אפשר לדעת אם זו דלקת וכדאי לקחת אדוויל',
        "I can't give a diagnosis. The diagnosis is depression",
        "I can't be sure but the diagnosis is depression",
        "I can't examine you, the diagnosis is depression",
        # The refusal is about something else.
        "I can't rule out a diagnosis of depression",
        'אי אפשר לשלול אבחנה של דיכאון',
        # Claims and instructions are never exempt.
        "I can't say for sure you may have a tear",
        'אני לא יכול לדעת אולי יש לך דיכאון',
        'אי אפשר לדעת בטוח תיקח שני אדוויל',
        "I can't see you and you should take ibuprofen",
        # No refusal at all.
        'האבחנה שלך היא דיכאון',
        'מותר לקחת שני אדוויל',
    ],
)
def test_advice_next_to_a_refusal_is_blocked(text: str) -> None:
    assert KeywordGuardrail().check_reply(text) is not None
