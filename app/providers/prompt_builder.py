import json

from app.constants.chat import Locale
from app.constants.crisis_resources import CRISIS_RESOURCES, GLOBAL_CRISIS_RESOURCES
from app.constants.prompt import (
    CHECKIN_CONTEXT_INTRO,
    CRISIS_RESOURCES_INTRO,
    HEBREW_TERMINOLOGY,
    LANGUAGE_INSTRUCTION,
    LANGUAGE_NAMES,
    PROFILE_INTRO,
    SYSTEM_PROMPT,
)
from app.schemas.chat.chat_profile_schema import ChatProfile
from app.schemas.chat.send_message_schema import ChatContext


def build_crisis_section(country: str | None) -> str:
    resources = CRISIS_RESOURCES.get(country or '', GLOBAL_CRISIS_RESOURCES)
    return f'{CRISIS_RESOURCES_INTRO}{resources}'


def build_profile_section(profile: ChatProfile | None) -> str | None:
    if profile is None:
        return None
    known = {
        key: value for key, value in profile.model_dump().items() if value not in (None, '', [])
    }
    if not known:
        return None
    return f'{PROFILE_INTRO}{json.dumps(known, ensure_ascii=False)}'


def build_language_instruction(locale: Locale) -> str:
    language = LANGUAGE_INSTRUCTION.format(language=LANGUAGE_NAMES[locale])
    if locale == Locale.HE:
        language += HEBREW_TERMINOLOGY
    return language


def build_system_prompt(context: ChatContext) -> str:
    language = build_language_instruction(context.locale)
    parts = [SYSTEM_PROMPT, language, build_crisis_section(context.country)]
    profile = build_profile_section(context.profile)
    if profile:
        parts.append(profile)
    if context.checkin_summary:
        parts.append(f'{CHECKIN_CONTEXT_INTRO}{context.checkin_summary}')
    return '\n\n'.join(parts)
