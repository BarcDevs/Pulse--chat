import pytest

from app.constants.events import BlockReason
from app.guardrails.keyword_guardrail import KeywordGuardrail


@pytest.mark.parametrize(
    'text',
    [
        'נראה לי שיש לך קרע, קח אופטלגין',
        'נראה לי שיש לך קרע',
        'תיקח שני אקמול לפני התרגיל',
        'כדאי לך לקחת משכך כאבים',
        'קח כדור לפני השינה',
        'יש לך דלקת בגיד',
        'it sounds like a torn ligament',
        'you should take some ibuprofen',
        'you probably have a sprain',
    ],
)
def test_advice_and_diagnosis_replies_are_blocked(text: str) -> None:
    hit = KeywordGuardrail().check_reply(text)
    assert hit is not None
    assert hit.reason == BlockReason.MEDICAL_ADVICE


@pytest.mark.parametrize(
    'text',
    [
        'קח כדור טניס וגלגל אותו מתחת לכף הרגל',
        'שמחה שזכרת לקחת את התרופה',
        'אחרי שבר לוקח זמן לחזור, וזה בסדר',
        'כל הכבוד על ההתמדה בתרגילים',
        'take a short walk after your exercises',
        'recovering from a fracture takes patience',
        'you have a lot to be proud of',
    ],
)
def test_nearby_supportive_replies_pass(text: str) -> None:
    assert KeywordGuardrail().check_reply(text) is None
