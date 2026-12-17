"""Dựng app FastAPI thật (router, middleware, handler lỗi) nhưng thay DB/Redis/RAG bằng bản giả.
Không chạy lifespan (không cần MySQL/Redis/Qdrant)."""
from fastapi.testclient import TestClient

from app.core import config as _app_config            # cùng module nhưng import qua tên `app.*` -> cache riêng
from mb_01_api.app.core.config import get_settings
from mb_01_api.app.core.rate_limit import RateLimiter
from mb_01_api.app.services.chat_service import ChatService
from mb_01_api.app.services.container import Services
from mb_01_api.app.services.conversation_service import ConversationService
from mb_01_api.app.services.feedback_service import FeedbackService
from mb_01_api.app.services.health_service import HealthService
from mb_01_api.app.services.history_service import HistoryService
from mb_01_api.app.services.ingestion_service import IngestionService
from mb_01_api.app.services.mock_rag_engine import MockRAGEngine
from tests.unit.fakes_db import MemoryStore, make_fake_uow_factory
from tests.unit.fakes_redis import FakeRedis

PREFIX = "/api/v1/chatbot"
INTERNAL_KEY = "internal-secret"


class Ctx:
    def __init__(self, client, store, services, redis):
        self.client, self.store, self.services, self.redis = client, store, services, redis

    def url(self, path: str) -> str:
        return PREFIX + path


def build(monkeypatch, *, rag_engine=None, rate_limit: int = 100, max_len: int = 1000,
          health=None, ingestion=None) -> Ctx:
    env = {
        "INTERNAL_API_KEY": INTERNAL_KEY, "MESSAGE_MAX_LENGTH": str(max_len),
        "RATE_LIMIT_PER_MINUTE": str(rate_limit), "APP_ENV": "development", "TRUST_FORWARDED_FOR": "false",
    }
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    _app_config.get_settings.cache_clear()           # xóa cả bản cache của `app.core.config` (router dùng bản này)
    settings = get_settings()

    from app.main import create_app

    app = create_app()
    store = MemoryStore()
    uow = make_fake_uow_factory(store)
    redis = FakeRedis()
    conversations = ConversationService(uow)
    history = HistoryService(uow, None, max_turns=6, max_tokens=1500, count_tokens=len)
    rag = rag_engine or MockRAGEngine()
    services = Services(
        chat=ChatService(conversations=conversations, history=history, rag_engine=rag),
        conversations=conversations, history=history, feedback=FeedbackService(uow),
        health=health or HealthService(settings),
        ingestion=ingestion or IngestionService(uow, runner=_noop_runner),
        rate_limiter=RateLimiter(redis, settings.rate_limit_per_minute),
    )
    app.state.services = services
    return Ctx(TestClient(app), store, services, redis)


async def _noop_runner(mode):
    return {}
