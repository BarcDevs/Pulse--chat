import asyncio
from collections.abc import AsyncIterator

import pytest

from app.providers.first_token_deadline import with_first_token_deadline


async def chunks(delay: float, items: list[str]) -> AsyncIterator[str]:
    await asyncio.sleep(delay)
    for item in items:
        yield item


async def test_chunks_pass_through_when_the_first_one_is_fast() -> None:
    result = [piece async for piece in with_first_token_deadline(chunks(0, ['a', 'b']), 1.0)]
    assert result == ['a', 'b']


async def test_a_slow_first_chunk_raises_timeout() -> None:
    with pytest.raises(TimeoutError):
        _ = [piece async for piece in with_first_token_deadline(chunks(1.0, ['a']), 0.05)]


async def test_an_empty_stream_ends_without_error() -> None:
    assert [piece async for piece in with_first_token_deadline(chunks(0, []), 1.0)] == []
