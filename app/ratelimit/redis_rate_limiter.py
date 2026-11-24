import structlog
from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = structlog.get_logger()


class RedisRateLimiter:
    """Fixed window per key, shared by every chat container. If Redis is down it lets the request
    through (and logs): chat should degrade, not stop."""

    def __init__(self, client: Redis, limit: int, window_seconds: int) -> None:
        self._client = client
        self._limit = limit
        self._window_seconds = window_seconds

    async def hit(self, key: str) -> int | None:
        try:
            count = await self._client.incr(key)
            if count == 1:
                await self._client.expire(key, self._window_seconds)
            if count <= self._limit:
                return None
            remaining = await self._client.ttl(key)
        except RedisError:
            logger.warning('rate_limit_unavailable')
            return None
        return max(remaining, 1)
