from app.constants.chat import Locale
from app.constants.crisis_resources import CRISIS_RESOURCES, GLOBAL_CRISIS_RESOURCES
from app.constants.prompt import (
    CHECKIN_CONTEXT_INTRO,
    CRISIS_RESOURCES_INTRO,
    FIRST_NAME_INTRO,
    HEBREW_TERMINOLOGY,
    LANGUAGE_INSTRUCTION,
    LANGUAGE_NAMES,
    SYSTEM_PROMPT,
)
from app.schemas.chat.send_message_schema import ChatContext


def build_crisis_section(country: str | None) -> str:
    resources = CRISIS_RESOURCES.get(country or '', GLOBAL_CRISIS_RESOURCES)
    return f'{CRISIS_RESOURCES_INTRO}{resources}'


def build_system_prompt(context: ChatContext) -> str:
    language = LANGUAGE_INSTRUCTION.format(language=LANGUAGE_NAMES[context.locale])
    if context.locale == Locale.HE:
        language += HEBREW_TERMINOLOGY
    parts = [SYSTEM_PROMPT, language, build_crisis_section(context.country)]
    if context.profile and context.profile.first_name:
        parts.append(f'{FIRST_NAME_INTRO}{context.profile.first_name}')
    if context.checkin_summary:
        parts.append(f'{CHECKIN_CONTEXT_INTRO}{context.checkin_summary}')
    return '\n\n'.join(parts)
