"""Kiểm tra sức khỏe các phụ thuộc cho /health/ready (ping thật, timeout ngắn, chạy song song).

Phân loại:
  * MySQL            : BẮT BUỘC (lịch sử hội thoại) -> down = "unavailable" (HTTP 503)
  * Qdrant           : BẮT BUỘC khi RAG_ENABLED=true; nếu không thì chỉ cảnh báo
  * Redis, LLM       : tùy chọn (fail-open / có fallback) -> down = "degraded" (HTTP 200)
Không trả chi tiết lỗi nội bộ ra ngoài; chi tiết nằm trong log.
"""

import asyncio
import logging
from functools import cache
from pathlib import Path
from urllib.parse import quote

import httpx
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection

from mb_01_api.app.db.models import (
    ChatMessage,
    Conversation,
    Feedback,
    IngestionDocument,
    IngestionRun,
)

log = logging.getLogger("app.services.health")

CHECK_TIMEOUT_SECONDS = 2.0
REQUIRED_TABLES = frozenset(
    model.__tablename__
    for model in (Conversation, ChatMessage, Feedback, IngestionDocument, IngestionRun)
)


@cache
def _migration_heads() -> frozenset[str]:
    # The deployed scripts are immutable. Recheck the live DB on every request.
    scripts = ScriptDirectory(str(Path(__file__).resolve().parents[3] / "migrations"))
    heads = frozenset(scripts.get_heads())
    if not heads:
        raise RuntimeError("No Alembic migrations found")
    return heads


def _check_schema(conn: Connection, expected_heads: frozenset[str]) -> None:
    current = frozenset(conn.scalars(text("SELECT version_num FROM alembic_version")))
    if current != expected_heads:
        raise RuntimeError("Database migrations are not current")
    missing = REQUIRED_TABLES.difference(inspect(conn).get_table_names())
    if missing:
        raise RuntimeError(f"Missing database tables: {sorted(missing)}")


class HealthService:
    def __init__(self, settings, *, db_engine=None, redis=None):
        self.settings = settings
        self.db_engine = db_engine
        self.redis = redis

    async def _guard(self, name: str, coro) -> str:
        try:
            await asyncio.wait_for(coro, timeout=CHECK_TIMEOUT_SECONDS)
            return "ok"
        except Exception:  # noqa: BLE001 - mọi lỗi (kể cả timeout) = down
            log.warning("Health check '%s' thất bại", name, exc_info=True)
            return "down"

    async def _ping_mysql(self) -> None:
        expected_heads = await asyncio.to_thread(_migration_heads)
        async with self.db_engine.connect() as conn:
            await conn.run_sync(_check_schema, expected_heads)

    async def _ping_redis(self) -> None:
        await self.redis.ping()

    async def _ping_qdrant(self) -> None:
        headers = {}
        api_key = self.settings.qdrant_api_key.get_secret_value()
        if api_key:
            headers["api-key"] = api_key
        base = self.settings.qdrant_url.rstrip("/")
        async with httpx.AsyncClient(timeout=CHECK_TIMEOUT_SECONDS, headers=headers) as client:
            resp = await client.get(f"{base}/readyz")
            resp.raise_for_status()
            if not self.settings.rag_enabled:
                return
            collection = quote(self.settings.qdrant_collection, safe="")
            resp = await client.get(f"{base}/collections/{collection}")
            resp.raise_for_status()
            info = resp.json()["result"]
            # Yellow means optimization is running. The collection is still queryable.
            if info["status"] not in {"green", "yellow"}:
                raise RuntimeError("Qdrant collection unavailable")
            dense = info["config"]["params"]["vectors"]["dense"]
            if dense["size"] != self.settings.embedding_dim:
                raise RuntimeError("Incompatible Qdrant vector size")

    def _llm_state(self) -> str:
        s = self.settings
        if not s.llm_enabled:
            return "disabled"
        return "configured" if s.llm_model else "misconfigured"

    async def check_all(self) -> dict:
        mysql, redis, qdrant = await asyncio.gather(
            self._guard("mysql", self._ping_mysql())
            if self.db_engine is not None
            else _const("down"),
            self._guard("redis", self._ping_redis()) if self.redis is not None else _const("down"),
            self._guard("qdrant", self._ping_qdrant()),
        )
        checks = {"mysql": mysql, "redis": redis, "qdrant": qdrant, "llm": self._llm_state()}
        return {
            "status": self.overall_status(checks, rag_enabled=self.settings.rag_enabled),
            "checks": checks,
        }

    @staticmethod
    def overall_status(checks: dict[str, str], *, rag_enabled: bool) -> str:
        if checks["mysql"] != "ok" or (rag_enabled and checks["qdrant"] != "ok"):
            return "unavailable"
        optional_bad = (
            checks["redis"] != "ok" or checks["qdrant"] != "ok" or checks["llm"] == "misconfigured"
        )
        return "degraded" if optional_bad else "ok"


async def _const(value: str) -> str:
    return value
