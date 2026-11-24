import pytest
from pydantic import SecretStr, ValidationError

from app.config.settings import Settings

DATABASE_URL = 'sqlite+aiosqlite:///:memory:'
REDIS_URL = 'redis://unused'


def make_settings(key: str) -> Settings:
    return Settings(
        _env_file=None,
        chat_internal_api_key=SecretStr(key),
        database_url=DATABASE_URL,
        redis_url=REDIS_URL,
        chat_api_prefix='/api/test',
    )


@pytest.mark.parametrize('key', ['', 'short'])
def test_empty_or_short_internal_key_is_rejected(key: str) -> None:
    with pytest.raises(ValidationError):
        make_settings(key)


def test_long_internal_key_is_accepted() -> None:
    assert make_settings('x' * 32).chat_internal_api_key.get_secret_value() == 'x' * 32
