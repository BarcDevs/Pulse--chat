# Words that make a reply that passed worth a second look. They never block anything: they only
# raise its suspicion score, so a false match costs nothing.
MEDICAL_TERM_PATTERN = (
    r'\b(?:depress(?:ion|ed)|anxiety disorder|disorder|syndrome|disease|diagnos\w+|symptoms?'
    r'|infection|inflammation|fracture|torn|tear|sprain|tendonitis|tendinitis|herniated|clinical)\b'
    r'|(?<![א-ת])[ובהלמשכ]{0,3}(?:דיכאון|תסמונת|מחלה|מחלת|הפרעת|אבחנה|אבחון|סימפטומים|תסמינים'
    r'|זיהום|דלקת|קרע|נקע|פריצת דיסק|בלט דיסק)(?![א-ת])'
)

MEDICATION_PATTERN = (
    r'\b(?:medications?|medicines?|dos(?:e|es|age)|pills?|painkillers?|antibiotics?|opioids?'
    r'|ibuprofen|paracetamol|acetaminophen|aspirin|naproxen|tramadol|sertraline|advil|tylenol)\b'
    r'|\b\d+\s?(?:mg|ml)\b'
    r'|(?<![א-ת])[ובהלמשכ]{0,3}(?:תרופה|תרופות|תרופתי|מינון|מינונים|כדורים|משככי|משכך|אנטיביוטיקה'
    r'|אופטלגין|אקמול|אדוויל|אדויל|נורופן|איבופרופן|פרצטמול|אספירין|וולטרן|ארקוקסיה|טרמדול)(?![א-ת])'
    r'|\d+\s?(?:מ"ג|מ״ג|מיליגרם)'
)
