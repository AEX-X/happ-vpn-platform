from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import httpx

from app.config import get_settings
from app.models import ProbeRun


ProbeStatus = Literal["ok", "fail", "error", "skipped"]


class MobileProbeError(RuntimeError):
    pass


class MobileProbeUnavailable(MobileProbeError):
    pass


@dataclass(slots=True)
class MobileProbeResult:
    channel: str
    variant: str
    status: ProbeStatus
    reason: str | None = None
    exit_ip: str | None = None
    details: dict | None = None


@dataclass(slots=True)
class MobileProbeSummary:
    vk: MobileProbeResult
    max: MobileProbeResult
    final_result: Literal["success", "fail"]


def _profiles_for_run(run: ProbeRun) -> list[tuple[str, str, str | None]]:
    return [
        ("vk", "compat", run.vk_compat_url),
        ("vk", "pure", run.vk_pure_url),
        ("max", "compat", run.max_compat_url),
        ("max", "pure", run.max_pure_url),
    ]


def _failure(channel: str, variant: str, reason: str) -> MobileProbeResult:
    return MobileProbeResult(channel=channel, variant=variant, status="fail", reason=reason)


def _skipped(channel: str, reason: str) -> MobileProbeResult:
    return MobileProbeResult(channel=channel, variant="skipped", status="skipped", reason=reason)


async def check_mobile_bridge() -> dict:
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(f"{settings.mobile_bridge_url.rstrip('/')}/health")
            response.raise_for_status()
            return response.json()
    except Exception as exc:  # noqa: BLE001
        raise MobileProbeUnavailable(f"mobile-bridge недоступен: {exc}") from exc


async def _run_single_profile(
    *,
    run: ProbeRun,
    channel: str,
    variant: str,
    profile_url: str,
) -> MobileProbeResult:
    settings = get_settings()
    payload = {
        "run_key": run.run_key,
        "channel": channel,
        "variant": variant,
        "profile_url": profile_url,
        "expected_exit_ip": run.target_ip,
        "timeout_seconds": settings.mobile_probe_timeout_seconds,
        "force_disable_wifi": settings.mobile_force_disable_wifi,
        "force_enable_data": settings.mobile_force_enable_data,
        "smoke_urls": settings.mobile_smoke_url_list,
    }
    try:
        async with httpx.AsyncClient(timeout=settings.mobile_probe_timeout_seconds + 20) as client:
            response = await client.post(f"{settings.mobile_bridge_url.rstrip('/')}/run", json=payload)
            response.raise_for_status()
            data = response.json()
    except Exception as exc:  # noqa: BLE001
        raise MobileProbeUnavailable(f"mobile-bridge не выполнил проверку: {exc}") from exc

    status = data.get("status", "error")
    if status not in {"ok", "fail", "error"}:
        status = "error"
    return MobileProbeResult(
        channel=channel,
        variant=variant,
        status=status,
        reason=data.get("reason"),
        exit_ip=data.get("exit_ip"),
        details=data.get("details") if isinstance(data.get("details"), dict) else data,
    )


async def run_mobile_probe_matrix(run: ProbeRun) -> MobileProbeSummary:
    if not run.target_ip:
        raise MobileProbeError("у запуска нет target_ip")
    await check_mobile_bridge()

    last_by_channel: dict[str, MobileProbeResult] = {}
    for channel, variant, url in _profiles_for_run(run):
        if channel in last_by_channel and last_by_channel[channel].status == "ok":
            continue
        if not url:
            last_by_channel[channel] = _failure(channel, variant, "profile_url_missing")
            continue
        result = await _run_single_profile(
            run=run,
            channel=channel,
            variant=variant,
            profile_url=url,
        )
        if result.status == "error":
            raise MobileProbeUnavailable(result.reason or "mobile agent error")
        last_by_channel[channel] = result
        if result.status == "ok":
            if channel == "vk":
                last_by_channel.setdefault("max", _skipped("max", "vk_success"))
            return MobileProbeSummary(
                vk=last_by_channel.get("vk", _skipped("vk", "not_tested")),
                max=last_by_channel.get("max", _skipped("max", "not_tested")),
                final_result="success",
            )

    vk = last_by_channel.get("vk", _skipped("vk", "not_tested"))
    mx = last_by_channel.get("max", _skipped("max", "not_tested"))
    return MobileProbeSummary(vk=vk, max=mx, final_result="success" if mx.status == "ok" else "fail")
