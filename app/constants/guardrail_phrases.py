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
