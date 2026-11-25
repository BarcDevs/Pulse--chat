from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.config.settings import Settings
from app.db.database_url import to_async_engine_target

SQLITE_PREFIX = 'sqlite'


def create_engine(settings: Settings) -> AsyncEngine:
    url, connect_args = to_async_engine_target(
        settings.database_url,
        settings.database_ssl_ca_path,
    )
    if url.drivername.startswith(SQLITE_PREFIX):
        return create_async_engine(url, poolclass=StaticPool)
    return create_async_engine(
        url,
        connect_args=connect_args,
        pool_size=settings.database_pool_size,
        max_overflow=0,
        pool_pre_ping=True,
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker:  # type: ignore[type-arg]
    return async_sessionmaker(engine, expire_on_commit=False)
