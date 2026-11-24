from redis.asyncio import Redis

from app.config.settings import Settings
from app.ratelimit.memory_rate_limiter import MemoryRateLimiter
from app.ratelimit.rate_limiter import RateLimiter
from app.ratelimit.redis_rate_limiter import RedisRateLimiter


def build_rate_limiter(settings: Settings, redis_client: Redis | None) -> RateLimiter:
    if redis_client is None:
        return MemoryRateLimiter(settings.rate_limit_messages, settings.rate_limit_window_seconds)
    return RedisRateLimiter(
        redis_client,
        settings.rate_limit_messages,
        settings.rate_limit_window_seconds,
    )
