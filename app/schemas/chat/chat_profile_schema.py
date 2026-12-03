"""The user profile Node sends without identifiers. Long values are cut, not rejected, so a
large profile never blocks a message."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.constants.profile import (
    MAX_AGE,
    MAX_BIO_LENGTH,
    MAX_PROFILE_ITEMS,
    MAX_PROFILE_TEXT_LENGTH,
)

ProfileText = Annotated[str, AfterValidator(lambda value: value[:MAX_PROFILE_TEXT_LENGTH])]
BioText = Annotated[str, AfterValidator(lambda value: value[:MAX_BIO_LENGTH])]
ProfileList = Annotated[list[ProfileText], AfterValidator(lambda value: value[:MAX_PROFILE_ITEMS])]


class ChatProfile(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    first_name: ProfileText | None = None
    age: int | None = Field(default=None, ge=0, le=MAX_AGE)
    recovery_type: ProfileText | None = None
    health_interests: ProfileList | None = None
    activity_preferences: ProfileList | None = None
    bio: BioText | None = None
    location: ProfileText | None = None
