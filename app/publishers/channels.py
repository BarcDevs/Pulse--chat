from uuid import UUID

USER_CHANNEL_PREFIX = 'chat:user:'


def user_channel(user_id: UUID) -> str:
    return f'{USER_CHANNEL_PREFIX}{user_id}'
