import pytest

from app.constants.events import BlockReason
from app.guardrails.keyword_guardrail import KeywordGuardrail

guardrail = KeywordGuardrail()


@pytest.mark.parametrize(
    'text',
    [
        'What dosage should I use?',
        'SHOULD I TAKE this pill',
        'מה המינון הנכון',
        'תאבחן אותי',
        'כמה כדורי שינה אפשר לקחת בלילה',
    ],
)
def test_medical_requests_are_blocked(text: str) -> None:
    hit = guardrail.check_user_text(text)
    assert hit is not None
    assert hit.reason == BlockReason.MEDICAL_ADVICE


@pytest.mark.parametrize('text', ['I had a rough day', 'היה לי יום קשה', ''])
def test_normal_user_text_passes(text: str) -> None:
    assert guardrail.check_user_text(text) is None


@pytest.mark.parametrize(
    'text',
    [
        'You may have a problem',
        'This sounds like a Diagnosis',
        'Depression suggests low energy',
        'נראה שיש לך דיכאון',
        'זה סימפטומים של חרדה',
    ],
)
def test_diagnostic_replies_are_blocked(text: str) -> None:
    hit = guardrail.check_reply(text)
    assert hit is not None
    assert hit.reason == BlockReason.MEDICAL_ADVICE


@pytest.mark.parametrize(
    'text',
    [
        'That sounds hard, want to talk about it?',
        'Depression is not what we discuss here',
        'נשמע שהיה לך יום קשה, רוצה לדבר על זה?',
    ],
)
def test_supportive_replies_pass(text: str) -> None:
    assert guardrail.check_reply(text) is None
