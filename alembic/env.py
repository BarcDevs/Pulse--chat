import asyncio
from typing import Any

from sqlalchemy import pool
from sqlalchemy.engine import URL, Connection
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context
from app.config.settings import get_settings
from app.db.base import Base
from app.db.database_url import to_async_engine_target
from app.models import conversation, guardrail_check, idempotency_key, message  # noqa: F401

target_metadata = Base.metadata


def get_target() -> tuple[URL, dict[str, Any]]:
    settings = get_settings()
    return to_async_engine_target(settings.database_url, settings.database_ssl_ca_path)


def run_migrations_offline() -> None:
    url, _ = get_target()
    context.configure(
        url=url.render_as_string(hide_password=False),
        target_metadata=target_metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def apply_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    url, connect_args = get_target()
    engine = create_async_engine(url, connect_args=connect_args, poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(apply_migrations)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
