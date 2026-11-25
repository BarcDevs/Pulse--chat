from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.pagination.cursor import Cursor, decode_cursor, encode_cursor


def test_cursor_round_trips() -> None:
    cursor = Cursor(datetime(2026, 11, 24, 12, 0, tzinfo=UTC), uuid4())
    assert decode_cursor(encode_cursor(cursor)) == cursor


@pytest.mark.parametrize('value', ['garbage', '', 'bm90LWEtY3Vyc29y'])
def test_bad_cursor_raises_value_error(value: str) -> None:
    with pytest.raises(ValueError):
        decode_cursor(value)
