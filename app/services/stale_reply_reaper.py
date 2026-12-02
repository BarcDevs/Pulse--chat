import asyncio
from datetime import timedelta

import structlog

from app.constants.reaper import REAP_INTERVAL_SECONDS, STALE_REPLY_SECONDS
from app.db.chat_store import ChatStoreFactory
from app.db.clock import utc_now

logger = structlog.get_logger()


class StaleReplyReaper:
    """Marks replies stuck in `streaming` as failed.

    Only the process that streams a reply can fail it. When that process dies mid-reply the row
    stays `streaming` forever, so clients that poll for the reply never stop.
    """

    def __init__(self, open_store: ChatStoreFactory) -> None:
        self._open_store = open_store

    async def reap(self) -> int:
        cutoff = utc_now() - timedelta(seconds=STALE_REPLY_SECONDS)
        async with self._open_store() as store:
            count = await store.messages.fail_streaming_before(cutoff)
            await store.commit()
        if count:
            logger.warning('stale_replies_failed', count=count)
        return count

    async def run(self) -> None:
        while True:
            await asyncio.sleep(REAP_INTERVAL_SECONDS)
            try:
                await self.reap()
            except Exception:
                logger.exception('stale_reply_reap_failed')
