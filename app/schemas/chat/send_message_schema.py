from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.constants.chat import MAX_FIRST_NAME_LENGTH, MAX_MESSAGE_LENGTH, Locale
from app.constants.country import MAX_LOCATION_LENGTH

CountryCode = Annotated[str, StringConstraints(pattern=r'^[A-Za-z]{2}$', to_upper=True)]


class ChatProfile(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    first_name: str | None = Field(default=None, max_length=MAX_FIRST_NAME_LENGTH)


class ChatContext(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    checkin_summary: str | None = None
    locale: Locale = Locale.HE
    # Free text from the user profile, sent as written. Python decides the country from it.
    location: str | None = Field(default=None, max_length=MAX_LOCATION_LENGTH)
    # Optional override: when set it wins over `location`.
    country: CountryCode | None = None
    profile: ChatProfile | None = None


class SendMessageRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    conversation_id: UUID | None = None
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_LENGTH)
    context: ChatContext = Field(default_factory=ChatContext)


class SendMessageResponse(BaseModel):
    conversation_id: UUID
    message_id: UUID
    status: str = 'accepted'
