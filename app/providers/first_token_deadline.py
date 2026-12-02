import asyncio
from collections.abc import AsyncIterator


async def with_first_token_deadline(
    stream: AsyncIterator[str], seconds: float
) -> AsyncIterator[str]:
    """Yield the chunks of `stream`, but give up when the first one takes longer than `seconds`.
    Raises TimeoutError, which the reply service treats as a failure of the model."""
    try:
        try:
            first = await asyncio.wait_for(anext(stream), seconds)
        except StopAsyncIteration:
            return
        yield first
        async for chunk in stream:
            yield chunk
    finally:
        closer = getattr(stream, 'aclose', None)
        if closer is not None:
            await closer()
