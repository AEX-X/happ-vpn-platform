from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text

from app.config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()
engine = create_async_engine(settings.bot_db_url, echo=False, future=True)
SessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
)


async def init_db() -> None:
    from app import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _migrate_probe_runs(conn)


async def _migrate_probe_runs(conn) -> None:
    result = await conn.execute(text("PRAGMA table_info(probe_runs)"))
    existing = {row[1] for row in result.fetchall()}
    columns = {
        "mobile_status": "VARCHAR(32) DEFAULT 'disabled'",
        "mobile_started_at": "DATETIME",
        "mobile_finished_at": "DATETIME",
        "mobile_last_error": "TEXT",
        "mobile_attempts": "INTEGER DEFAULT 0",
        "vk_variant": "VARCHAR(32)",
        "max_variant": "VARCHAR(32)",
    }
    for name, ddl in columns.items():
        if name not in existing:
            await conn.execute(text(f"ALTER TABLE probe_runs ADD COLUMN {name} {ddl}"))


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
