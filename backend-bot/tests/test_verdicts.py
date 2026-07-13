"""State-machine tests for apply_verdict.

Uses a lightweight fake run/session so the verdict logic is exercised without a
real database — `prefix` is None, so the reputation branch (the only DB access)
is skipped entirely.
"""
from __future__ import annotations

from app.services.verdicts import apply_verdict


class FakeRun:
    def __init__(self) -> None:
        self.vk_result = "pending"
        self.max_result = "pending"
        self.final_result = "pending"
        self.status = "running"
        self.finished_at = None
        self.prefix = None
        self.provider = None


class FakeSession:
    async def scalar(self, *args, **kwargs):
        return None

    def add(self, obj) -> None:
        pass

    async def flush(self) -> None:
        pass


async def test_vk_success_finishes_run() -> None:
    run = FakeRun()
    changed, final = await apply_verdict(FakeSession(), run, channel="vk", verdict="ok")
    assert changed is True
    assert final == "success"
    assert run.status == "finished"
    assert run.vk_result == "ok"


async def test_single_fail_is_not_terminal_until_both_fail() -> None:
    run = FakeRun()
    changed, final = await apply_verdict(
        FakeSession(), run, channel="vk", verdict="fail:timeout"
    )
    assert changed is False
    assert final == "pending"  # max still pending
    assert run.vk_result == "fail:timeout"

    changed2, final2 = await apply_verdict(
        FakeSession(), run, channel="max", verdict="fail:blocked"
    )
    assert changed2 is True
    assert final2 == "fail"
    assert run.status == "finished"


async def test_repeated_ok_is_idempotent() -> None:
    run = FakeRun()
    await apply_verdict(FakeSession(), run, channel="vk", verdict="ok")
    changed, final = await apply_verdict(FakeSession(), run, channel="vk", verdict="ok")
    assert changed is False
    assert final == "success"


async def test_invalid_channel_raises() -> None:
    run = FakeRun()
    try:
        await apply_verdict(FakeSession(), run, channel="bogus", verdict="ok")
    except ValueError:
        return
    raise AssertionError("expected ValueError for an invalid channel")
