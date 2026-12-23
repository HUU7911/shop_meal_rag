"""Xóa vĩnh viễn lịch sử quá hạn (HISTORY_RETENTION_DAYS): conversation không hoạt động quá hạn,
hoặc đã soft delete quá 7 ngày.
Chạy định kỳ bằng cron qua `make purge` hoặc `python -m scripts.purge_history`.
"""

import asyncio
import logging
from datetime import timedelta

from mb_01_api.app.core.config import get_settings
from mb_01_api.app.core.logging import setup_logging
from mb_01_api.app.db.session import create_engine_and_sessionmaker, mysql_loop_factory
from mb_01_api.app.db.types import utcnow
from mb_01_api.app.db.unit_of_work import make_uow_factory

SOFT_DELETE_GRACE_DAYS = 7
log = logging.getLogger("scripts.purge_history")


async def main() -> int:
    settings = get_settings()
    setup_logging(settings.log_level)
    engine, session_factory = create_engine_and_sessionmaker()
    try:
        now = utcnow()
        async with make_uow_factory(session_factory)() as uow:
            purged = await uow.conversations.purge(
                soft_deleted_before=now - timedelta(days=SOFT_DELETE_GRACE_DAYS),
                inactive_before=now - timedelta(days=settings.history_retention_days),
            )
        log.info("Đã xóa vĩnh viễn %d conversation quá hạn", purged)
        return purged
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main(), loop_factory=mysql_loop_factory)
