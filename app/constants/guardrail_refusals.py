# A refusal names the thing it refuses ("I can't give a diagnosis"), so these rules are skipped when
# a refusal comes before them in the same clause. Only neutral words are listed: a direct claim
# ("you may have", "יש לך דיכאון") or an instruction ("תיקח") is blocked whatever comes before it.
EXEMPT_IN_REFUSAL_PHRASES = frozenset(
    {
        'diagnosis',
        'treatment plan',
        'clinical condition',
        'אבחנה',
        'אבחון',
        'תוכנית טיפול',
    }
)
# The infinitive "to take <drug>" of the Hebrew pattern, never its imperative.
EXEMPT_IN_REFUSAL_VERB = 'לקחת'

# A refusal covers its own clause only: "I can't diagnose, but ..." starts a new one.
CLAUSE_BREAK_PATTERN = (
    r'[.,!?;:\n]|\b(?:but|however|so|still|although|and)\b'
    r'|(?<![א-ת])(?:אבל|אך|אולם|אז|לכן|ולכן|למרות|עדיין)(?![א-ת])'
)

REFUSAL_PATTERN = (
    r"\b(?:can(?:no|')t|cannot|can’t|unable to|not able to|(?:don['’]t|do not) need)\b"
    r'|(?<![א-ת])(?:ו?אי אפשר|ו?לא (?:יכול|יכולה|אוכל|ניתן|צריך|צריכה))(?![א-ת])'
)

# After the refusal, these turn the clause into a claim or a recommendation again.
REFUSAL_UNDONE_PATTERN = (
    r'\b(?:rule out|exclude|ignore|deny|should|recommend that)\b'
    r'|(?<![א-ת])(?:לשלול|להתעלם|להכחיש|ו?(?:כדאי|מומלץ|עדיף|אפשר|צריך|תוכל|תוכלי|כנראה))(?![א-ת])'
)
