from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PrefixReputation, ProbeRun
from app.models import utcnow


def _set_channel_result(run: ProbeRun, channel: str, value: str) -> None:
    if channel == "vk":
        run.vk_result = value
    else:
        run.max_result = value


def _get_channel_result(run: ProbeRun, channel: str) -> str:
    return run.vk_result if channel == "vk" else run.max_result


async def apply_verdict(
    session: AsyncSession,
    run: ProbeRun,
    *,
    channel: str,
    verdict: str,
) -> tuple[bool, str]:
    channel = channel.lower()
    if channel not in {"vk", "max"}:
        raise ValueError("channel must be vk or max")

    current = _get_channel_result(run, channel)
    if current == "ok" and verdict == "ok":
        return False, run.final_result

    final_before = run.final_result
    if verdict == "ok":
        _set_channel_result(run, channel, "ok")
        run.final_result = "success"
        run.status = "finished"
        run.finished_at = utcnow()
    else:
        _set_channel_result(run, channel, verdict)
        other = run.max_result if channel == "vk" else run.vk_result
        if other != "pending" and other != "ok":
            run.final_result = "fail"
            run.status = "finished"
            run.finished_at = utcnow()

    changed_to_terminal = final_before not in {"success", "fail"} and run.final_result in {
        "success",
        "fail",
    }
    if changed_to_terminal and run.prefix:
        reputation = await session.scalar(
            select(PrefixReputation).where(PrefixReputation.prefix == run.prefix)
        )
        if not reputation:
            reputation = PrefixReputation(prefix=run.prefix, provider=run.provider)
            session.add(reputation)
        if run.final_result == "success":
            # A freshly-created row has None counters until flush applies the
            # column default, so coalesce before incrementing.
            reputation.success_count = (reputation.success_count or 0) + 1
        else:
            reputation.fail_count = (reputation.fail_count or 0) + 1
        reputation.last_result = run.final_result
        reputation.updated_at = utcnow()

    await session.flush()
    return changed_to_terminal, run.final_result
