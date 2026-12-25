"""Initialize an empty local knowledge base before the first Docker startup."""

import asyncio

from mb_01_api.app.core.config import get_settings
from mb_01_api.app.db.session import mysql_loop_factory


async def bootstrap() -> None:
    settings = get_settings()
    if not settings.rag_enabled or settings.app_env != "docker":
        return

    from mb_03_ingestion.app.ingestion.indexing import Indexer
    from mb_03_ingestion.app.ingestion.pipeline import run

    indexer = Indexer(settings=settings)
    try:
        if await indexer.get_alias_target():
            return
        print("Chưa có kho tri thức. Đang nạp dữ liệu lần đầu.")
        result = await run(mode="full", settings=settings, indexer=indexer)
        if result["status"] != "success":
            raise RuntimeError("Không thể nạp dữ liệu khởi tạo")
        print(result)
    finally:
        await indexer.client.close()


if __name__ == "__main__":
    asyncio.run(bootstrap(), loop_factory=mysql_loop_factory)
