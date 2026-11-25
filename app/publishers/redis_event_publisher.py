from uuid import UUID

import structlog
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.publishers.channels import user_channel
from app.schemas.chat.chat_event_schema import ChatEvent

logger = structlog.get_logger()


class RedisEventPublisher:
    def __init__(self, client: Redis) -> None:
        self._client = client

    async def publish(self, user_id: UUID, event: ChatEvent) -> None:
        try:
            await self._client.publish(user_channel(user_id), event.model_dump_json())
        except RedisError:
            logger.warning('event_publish_failed', event_type=event.type)
