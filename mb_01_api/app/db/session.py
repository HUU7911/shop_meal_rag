from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings


def create_engine_and_sessionmaker():
    settings = get_settings()
    # Dev/localhost: cho phép lấy public key khi chưa có TLS. Production phải dùng TLS thay vì cờ này.
    connect_args = {} if settings.app_env.lower() == "production" else {"allow_public_key_retrieval": True}
    engine = create_async_engine(
        settings.mysql_url,
        pool_pre_ping=True,
        pool_recycle=1800,
        connect_args=connect_args,
    )
    session_factory = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )
    return engine, session_factory