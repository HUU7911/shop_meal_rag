"""Unit of Work: một transaction ngắn, commit khi thoát khối `async with` thành công, rollback
khi lỗi.

Service mở UoW cho TỪNG bước (không giữ transaction/connection trong lúc chờ RAG/LLM vài chục giây).
Test thay bằng UoW giả có repository in-memory (xem tests/unit/fakes_db.py).
"""

from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from mb_01_api.app.db.repositories.conversation_repository import ConversationRepository
from mb_01_api.app.db.repositories.feedback_repository import FeedbackRepository
from mb_01_api.app.db.repositories.ingestion_repository import IngestionRepository
from mb_01_api.app.db.repositories.message_repository import MessageRepository


class UnitOfWork:
    session: AsyncSession
    conversations: ConversationRepository
    messages: MessageRepository
    feedback: FeedbackRepository
    ingestion: IngestionRepository

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]):
        self._session_factory = session_factory

    async def __aenter__(self) -> "UnitOfWork":
        self.session = self._session_factory()
        self.conversations = ConversationRepository(self.session)
        self.messages = MessageRepository(self.session)
        self.feedback = FeedbackRepository(self.session)
        self.ingestion = IngestionRepository(self.session)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        try:
            if exc_type is None:
                await self.session.commit()
            else:
                await self.session.rollback()
        finally:
            await self.session.close()


UnitOfWorkFactory = Callable[[], UnitOfWork]


def make_uow_factory(session_factory: async_sessionmaker[AsyncSession]) -> UnitOfWorkFactory:
    return lambda: UnitOfWork(session_factory)
