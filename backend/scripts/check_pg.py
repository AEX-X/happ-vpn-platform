"""Одноразовая проверка asyncpg → Postgres."""
import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


async def main() -> None:
    url = "postgresql+asyncpg://happ:happ@127.0.0.1:5433/happ"
    engine = create_async_engine(
        url,
        connect_args={"timeout": 60, "ssl": False},
        pool_pre_ping=True,
    )
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    await engine.dispose()
    print("postgres_ok")


if __name__ == "__main__":
    asyncio.run(main())
