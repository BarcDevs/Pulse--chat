# Output lists mirror pulse--server/src/constants/aiInsight/validation.ts so chat meets at least the
# same bar as the check-in AI (decision 18/11/2026). English only, like the server lists.
HARD_BLOCK_PHRASES = (
    'you may have',
    'you might have',
    'this may indicate',
    'this could indicate',
    'symptoms of',
    'diagnosed with',
    'diagnosis',
    'treatment plan',
    'clinical condition',
)

MEDICAL_TERMS = (
    'depression',
    'anxiety disorder',
    'mental disorder',
    'syndrome',
    'disease',
)

DIAGNOSTIC_PHRASES = (
    'indicates',
    'suggests',
    'signs of',
    'symptoms of',
    'may have',
    'might have',
)

# Input heuristics: a user asking for a diagnosis or medication advice. Plain substring match on
# casefolded text; a first line of defense, not a classifier.
MEDICAL_REQUEST_PHRASES = (
    'dosage',
    'should i take',
    'should i stop taking',
    'diagnose me',
    'prescribe',
    'מינון',
    'כדורי שינה',
    'כמה כדורים',
    'תאבחן',
    'לאבחן אותי',
    'להפסיק לקחת',
    'לקחת תרופה',
    'איזה כדור',
    'which pill',
    'which medication',
)

# Hebrew reply phrases that signal a diagnosis or treatment advice. The model refusing in these
# words is blocked too and replaced by the safe text, which says the same thing.
HEBREW_HARD_BLOCK_PHRASES = (
    'יש לך דיכאון',
    'אולי יש לך',
    'אובחנת',
    'אבחנה',
    'אבחון',
    'סימפטומים של',
    'תוכנית טיפול',
)

# Medication advice and injury diagnosis in a reply. Regex, because the verb and the drug or injury
# are a few words apart. Mirrored in pulse--server/src/constants/aiInsight/validation.ts.
MEDICAL_ADVICE_PATTERNS = (
    r'(?<![א-ת])ו?(?:קח|קחי|תיקח|תיקחי|לקחת|תנסה|תנסי|נסה|נסי|לנסות)\s+(?:[^\s.,!?]+\s+){0,2}?[הב]?(?:אופטלגין|אקמול|אדוויל|אדויל|נורופן|איבופרופן|פרצטמול|אספירין|וולטרן|ארקוקסיה|טרמדול)(?![א-ת])',  # HE_TAKE_DRUG # noqa: E501
    r'(?<![א-ת])ו?(?:קח|קחי|תיקח|תיקחי|(?:מומלץ|כדאי)(?:\s+לך)?\s+לקחת)\s+(?:[^\s.,!?]+\s+){0,2}?(?:משככ?י?|משכך|אנטיביוטיקה|תרופה|תרופות|כדורים|כדור(?!\s+(?:טניס|פיזיו|ספוג|גדול|קטן|רך|גומי)))(?![א-ת])',  # HE_TAKE_GENERIC # noqa: E501
    r'(?:(?:נראה|נשמע)(?:\s+לי)?\s+(?:ש(?:זה\s+|יש\s+לך\s+)|כמו\s+)|(?:כנראה|אולי|ייתכן)\s+(?:ש)?יש\s+לך\s+|(?:^|[.!?:]\s*)יש\s+לך\s+)(?:[^\s.,!?]+\s+){0,2}?(?:קרע|שבר|נקע|דלקת|פריצת\s+דיסק|בלט\s+דיסק)(?![א-ת])',  # HE_DIAGNOSIS # noqa: E501
    r'\b(?:take|try|taking|use|start)\s+(?:[a-z0-9]+\s+){0,3}?(?:ibuprofen|paracetamol|acetaminophen|aspirin|naproxen|tramadol|advil|tylenol|painkillers?|antibiotics?|opioids?|pills?)\b',  # EN_TAKE_DRUG # noqa: E501
    r'\b(?:you (?:may |might |probably |likely )?have|sounds like|looks like)\s+(?:[a-z]+\s+){0,3}?(?:torn|tear|fracture|fractured|sprain|tendonitis|tendinitis|herniated|inflammation|rupture)\b',  # EN_DIAGNOSIS # noqa: E501
)
