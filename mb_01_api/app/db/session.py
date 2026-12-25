import asyncio
import ssl
import sys

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from mb_01_api.app.core.config import Settings, get_settings


def mysql_loop_factory() -> asyncio.AbstractEventLoop:
    # asyncmy duplicates the socket to upgrade to TLS. Windows IOCP cannot register it twice.
    if sys.platform == "win32":
        return asyncio.SelectorEventLoop()
    return asyncio.new_event_loop()


def mysql_ssl_context(settings: Settings) -> ssl.SSLContext:
    """Use the system or custom CA except for the local MySQL image's self-signed cert."""
    env = settings.app_env.lower()
    host = settings.mysql_host.lower()
    local = env in {"development", "docker", "test"} and host in {"localhost", "127.0.0.1", "::1"}
    compose = env == "docker" and host == "mysql"
    if not settings.mysql_ssl_ca and (local or compose):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        return context
    return ssl.create_default_context(cafile=settings.mysql_ssl_ca or None)


def create_mysql_engine(settings: Settings) -> AsyncEngine:
    return create_async_engine(
        settings.mysql_url,
        pool_pre_ping=True,
        pool_recycle=1800,
        connect_args={"ssl": mysql_ssl_context(settings)},
    )


def create_engine_and_sessionmaker():
    engine = create_mysql_engine(get_settings())
    session_factory = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )
    return engine, session_factory
