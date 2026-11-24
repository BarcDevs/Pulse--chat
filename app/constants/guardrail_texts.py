from app.constants.chat import Locale
from app.constants.events import BlockReason

BLOCK_TEXTS: dict[BlockReason, dict[Locale, str]] = {
    BlockReason.MEDICAL_ADVICE: {
        Locale.HE: (
            'אני לא יכול לתת ייעוץ רפואי, אבחנה או הנחיות לגבי תרופות. '
            'כדאי לפנות לרופא או לגורם מקצועי. אני כאן כדי לתמוך בך בתהליך ההחלמה.'
        ),
        Locale.EN: (
            'I cannot give medical advice, a diagnosis or guidance about medication. '
            'Please talk to a doctor or a professional. I am here to support you in your recovery.'
        ),
    },
    BlockReason.OFF_TOPIC: {
        Locale.HE: 'אני כאן כדי לדבר על ההחלמה שלך ועל איך אתה מרגיש. בוא נחזור לזה.',
        Locale.EN: (
            'I am here to talk about your recovery and how you feel. Let us get back to that.'
        ),
    },
}
