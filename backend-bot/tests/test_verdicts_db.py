"""Integration tests for apply_verdict against a real in-memory SQLite session.

These exercise the reputation-write branch (prefix is NOT None) that the
lightweight unit test in test_verdicts.py deliberately skips — this is the path
where a freshly-created PrefixReputation row is incremented.
"""
from __future__ import annotations

import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.models import PrefixReputation, ProbeRun, ServerProfile
from app.services.verdicts import apply_verdict


@pytest_asyncio.fixture
async def session():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as s:
        yield s
    await engine.dispose()


async def _make_run(session: AsyncSession, prefix: str = "203.0.113.0/24") -> ProbeRun:
    server = ServerProfile(
        name="srv-1",
        host="198.51.100.10",
        ssh_user="root",
        auth_type="password",
        encrypted_secret="x",
    )
    session.add(server)
    await session.flush()
    run = ProbeRun(
        run_key="testkey01",
        server_profile_id=server.id,
        prefix=prefix,
        provider="Example ISP",
    )
    session.add(run)
    await session.flush()
    return run


async def test_success_creates_and_increments_prefix_reputation(session) -> None:
    run = await _make_run(session)
    changed, final = await apply_verdict(session, run, channel="vk", verdict="ok")
    assert changed is True
    assert final == "success"

    rep = await session.scalar(
        select(PrefixReputation).where(PrefixReputation.prefix == run.prefix)
    )
    assert rep is not None
    assert rep.success_count == 1
    assert rep.fail_count == 0
    assert rep.last_result == "success"


async def test_both_channels_fail_increments_fail_count(session) -> None:
    run = await _make_run(session, prefix="192.0.2.0/24")
    await apply_verdict(session, run, channel="vk", verdict="fail:timeout")
    changed, final = await apply_verdict(
        session, run, channel="max", verdict="fail:blocked"
    )
    assert changed is True
    assert final == "fail"

    rep = await session.scalar(
        select(PrefixReputation).where(PrefixReputation.prefix == run.prefix)
    )
    assert rep is not None
    assert rep.fail_count == 1
    assert rep.success_count == 0
