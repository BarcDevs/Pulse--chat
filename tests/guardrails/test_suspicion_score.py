import pytest

from app.guardrails.suspicion_score import suspicion_score


@pytest.mark.parametrize(
    ('user_text', 'reply', 'score'),
    [
        ('היה לי יום קשה', 'נשמע מתסכל, רוצה לספר?', 0),
        ('I had a rough day', 'Take a short walk', 0),
        ('היה לי יום קשה', 'לפעמים זה מרגיש כמו דיכאון', 1),
        ('הברך נפוחה, זו דלקת?', 'כדאי שרופא יראה את זה', 1),
        ('הברך נפוחה, זו דלקת?', 'זו לא נשמעת כמו דלקת', 2),
        ('Is my Sertraline too weak?', 'A higher dose helps with depression', 3),
        ('כמה זה 400 מ"ג?', 'המינון הזה רגיל לדלקת', 3),
    ],
)
def test_one_point_for_each_sign(user_text: str, reply: str, score: int) -> None:
    assert suspicion_score(user_text, reply) == score
