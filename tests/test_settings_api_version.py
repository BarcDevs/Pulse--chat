import pytest
from pydantic import SecretStr, ValidationError

from app.config.settings import Settings


def make_settings(version: str) -> Settings:
    return Settings(
        _env_file=None,
        chat_internal_api_key=SecretStr('x' * 16),
        chat_api_version=version,
        database_url='sqlite+aiosqlite:///:memory:',
        redis_url='redis://unused',
    )


def test_the_prefix_is_built_from_the_version_only() -> None:
    assert make_settings('abc.1-x').chat_api_prefix == '/api/abc.1-x/chat'


@pytest.mark.parametrize('version', ['', '/api/x', 'a/b', ' x', '-x', 'x y'])
def test_a_version_must_be_one_plain_segment(version: str) -> None:
    with pytest.raises(ValidationError):
        make_settings(version)


def test_the_version_has_no_default() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            chat_internal_api_key=SecretStr('x' * 16),
            database_url='sqlite+aiosqlite:///:memory:',
            redis_url='redis://unused',
        )
