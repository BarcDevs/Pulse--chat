from typing import cast

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.ratelimit.memory_rate_limiter import MemoryRateLimiter
from app.ratelimit.redis_rate_limiter import RedisRateLimiter

WINDOW = 60


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class FakeRedis:
    def __init__(self, fail: bool = False) -> None:
        self.counts: dict[str, int] = {}
        self.expires: dict[str, int] = {}
        self.fail = fail

    async def incr(self, key: str) -> int:
        if self.fail:
            raise RedisError('down')
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key: str, seconds: int) -> None:
        self.expires[key] = seconds

    async def ttl(self, key: str) -> int:
        return self.expires.get(key, WINDOW) - 5


def redis_limiter(client: FakeRedis, limit: int = 2) -> RedisRateLimiter:
    return RedisRateLimiter(cast(Redis, client), limit, WINDOW)


async def test_memory_limiter_blocks_after_the_limit_and_reports_the_wait() -> None:
    clock = FakeClock()
    limiter = MemoryRateLimiter(2, WINDOW, clock)
    assert await limiter.hit('u') is None
    assert await limiter.hit('u') is None
    clock.now += 10
    assert await limiter.hit('u') == 50


async def test_memory_limiter_window_resets_and_keys_are_separate() -> None:
    clock = FakeClock()
    limiter = MemoryRateLimiter(1, WINDOW, clock)
    assert await limiter.hit('a') is None
    assert await limiter.hit('a') is not None
    assert await limiter.hit('b') is None
    clock.now += WINDOW
    assert await limiter.hit('a') is None


async def test_redis_limiter_sets_the_expiry_once_and_blocks_after_the_limit() -> None:
    client = FakeRedis()
    limiter = redis_limiter(client)
    assert await limiter.hit('k') is None
    assert await limiter.hit('k') is None
    assert await limiter.hit('k') == WINDOW - 5
    assert client.expires == {'k': WINDOW}


async def test_redis_limiter_lets_requests_through_when_redis_is_down() -> None:
    assert await redis_limiter(FakeRedis(fail=True)).hit('k') is None
