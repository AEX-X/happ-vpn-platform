from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings


def _engine_kwargs(database_url: str) -> dict:
    """Настройки подключения: Postgres — таймауты и отключение TLS для локального Docker."""
    kw: dict = {"echo": False, "pool_pre_ping": True, "pool_recycle": 280}
    if database_url.startswith("postgresql"):
        kw["connect_args"] = {
            "timeout": 60,
            "command_timeout": 120,
            "ssl": False,
        }
    return kw


settings = get_settings()
engine = create_async_engine(
    settings.database_url,
    **_engine_kwargs(settings.database_url),
)
SessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    pass


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session
