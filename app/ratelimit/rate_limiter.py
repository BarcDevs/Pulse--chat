from typing import Protocol


class RateLimiter(Protocol):
    async def hit(self, key: str) -> int | None:
        """Counts one request. Returns the seconds to wait when the limit is exceeded, else None."""
        ...
