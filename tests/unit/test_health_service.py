import json
from unittest.mock import AsyncMock

import pytest
import respx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from mb_01_api.app.api.v1.health import readiness
from mb_01_api.app.core.config import Settings
from mb_01_api.app.db.base import Base
from mb_01_api.app.services.health_service import HealthService, _migration_heads

URL = "http://qdrant.test"


@pytest.fixture
async def service():
    pytest.importorskip("aiosqlite")
    engine = create_async_engine("sqlite+aiosqlite://")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await conn.execute(text("CREATE TABLE alembic_version (version_num TEXT)"))
            for revision in _migration_heads():
                await conn.execute(
                    text("INSERT INTO alembic_version VALUES (:head)"), {"head": revision}
                )
        settings = Settings(
            _env_file=None,
            qdrant_url=URL,
            qdrant_collection="knowledge",
            qdrant_api_key="test-key",
            rag_enabled=True,
            llm_enabled=False,
            embedding_dim=1024,
        )
        yield HealthService(settings, db_engine=engine, redis=AsyncMock())
    finally:
        await engine.dispose()


@pytest.mark.parametrize(
    "change",
    [
        "DROP TABLE alembic_version",
        "DELETE FROM alembic_version",
        "UPDATE alembic_version SET version_num = 'old'",
        "DROP TABLE ingestion_runs",
        "DROP TABLE chat_messages",
    ],
)
async def test_incomplete_schema_returns_redacted_503(service, change):
    service.settings.rag_enabled = False
    async with service.db_engine.begin() as conn:
        await conn.execute(text(change))
    with respx.mock as router:
        router.get(f"{URL}/readyz").respond(200)
        response = await readiness(service)
        assert len(router.calls) == 1
    assert response.status_code == 503
    assert json.loads(response.body) == {
        "status": "unavailable",
        "checks": {"mysql": "down", "redis": "ok", "qdrant": "ok", "llm": "disabled"},
    }


@pytest.mark.parametrize(
    ("code", "status", "dim", "expected"),
    [
        (200, "green", 1024, 200),
        (200, "yellow", 1024, 200),
        (200, "red", 1024, 503),
        (200, "green", 384, 503),
        (404, "missing", 1024, 503),
    ],
)
async def test_rag_requires_queryable_collection(service, code, status, dim, expected):
    info = {"status": status, "config": {"params": {"vectors": {"dense": {"size": dim}}}}}
    with respx.mock as router:
        router.get(f"{URL}/readyz").respond(200)
        route = router.get(f"{URL}/collections/knowledge").respond(code, json={"result": info})
        response = await readiness(service)
        assert route.calls.last.request.headers["api-key"] == "test-key"
    assert response.status_code == expected
    assert json.loads(response.body)["checks"]["qdrant"] == ("ok" if expected == 200 else "down")
    assert b"test-key" not in response.body
