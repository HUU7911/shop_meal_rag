"""Alembic (async). URL lấy từ app.core.config, không hardcode."""

import asyncio

from alembic import context

from mb_01_api.app.core.config import get_settings
from mb_01_api.app.db import models  # noqa: F401  (đăng ký metadata)
from mb_01_api.app.db.base import Base
from mb_01_api.app.db.session import create_mysql_engine, mysql_loop_factory

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=get_settings().mysql_url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def _do_run(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = create_mysql_engine(get_settings())
    try:
        async with engine.connect() as conn:
            await conn.run_sync(_do_run)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online(), loop_factory=mysql_loop_factory)
