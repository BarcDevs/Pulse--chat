from app.constants.time import MINUTE_IN_SECONDS

# Defaults for POST /messages per user. Chosen by the chat session, not by the owner: change them
# in settings (RATE_LIMIT_MESSAGES, RATE_LIMIT_WINDOW_SECONDS) once real traffic is known.
DEFAULT_RATE_LIMIT_MESSAGES = 20
DEFAULT_RATE_LIMIT_WINDOW_SECONDS = MINUTE_IN_SECONDS
RATE_LIMIT_KEY_PREFIX = 'chat:ratelimit:messages:'
