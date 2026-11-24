import time
from collections.abc import Callable


class MemoryRateLimiter:
    """Same fixed window in process memory. For tests and for a single container without Redis."""

    def __init__(
        self,
        limit: int,
        window_seconds: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limit = limit
        self._window_seconds = window_seconds
        self._clock = clock
        self._windows: dict[str, tuple[float, int]] = {}

    async def hit(self, key: str) -> int | None:
        now = self._clock()
        started, count = self._windows.get(key, (now, 0))
        if now - started >= self._window_seconds:
            started, count = now, 0
        count += 1
        self._windows[key] = (started, count)
        if count <= self._limit:
            return None
        return max(int(started + self._window_seconds - now), 1)
