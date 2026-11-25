from collections import OrderedDict

import structlog

from app.constants.country import (
    COUNTRY_CACHE_SIZE,
    COUNTRY_CODE_PATTERN,
    COUNTRY_RESOLVER_PROMPT,
    DEFAULT_COUNTRY,
)
from app.providers.llm_provider import LlmProvider
from app.schemas.chat.send_message_schema import ChatContext

logger = structlog.get_logger()


class CountryResolver:
    """Decides which country's crisis resources apply. It only returns a code; the numbers
    always come from the vetted table, so a wrong or hostile answer can never add a number."""

    def __init__(self, provider: LlmProvider) -> None:
        self._provider = provider
        self._cache: OrderedDict[str, str | None] = OrderedDict()

    async def country_for(self, context: ChatContext) -> str | None:
        if context.country:
            return context.country
        location = (context.location or '').strip()
        if not location:
            return DEFAULT_COUNTRY
        return await self._resolve(location)

    async def _resolve(self, location: str) -> str | None:
        if location in self._cache:
            self._cache.move_to_end(location)
            return self._cache[location]
        try:
            answer = await self._provider.complete(COUNTRY_RESOLVER_PROMPT, location)
        except Exception:
            # Any failure means "cannot tell": the caller falls back to the global resources.
            logger.warning('country_resolve_failed')
            return None
        code = answer.strip().upper()
        country = code if COUNTRY_CODE_PATTERN.match(code) else None
        self._remember(location, country)
        return country

    def _remember(self, location: str, country: str | None) -> None:
        self._cache[location] = country
        if len(self._cache) > COUNTRY_CACHE_SIZE:
            self._cache.popitem(last=False)
