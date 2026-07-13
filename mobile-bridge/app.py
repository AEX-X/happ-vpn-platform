from __future__ import annotations

import subprocess
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    android_serial: str = ""
    android_agent_port: int = 8765
    adb_forwarded_port: int = 18765
    bridge_host: str = "0.0.0.0"
    bridge_port: int = 18764
    adb_path: str = "adb"
    force_disable_wifi: bool = True
    force_enable_data: bool = True

    @property
    def agent_url(self) -> str:
        return f"http://127.0.0.1:{self.adb_forwarded_port}"


class ProbeRequest(BaseModel):
    run_key: str
    channel: str
    variant: str
    profile_url: str
    expected_exit_ip: str
    timeout_seconds: int = 90
    force_disable_wifi: bool = True
    force_enable_data: bool = True
    smoke_urls: list[str] = []


settings = Settings()
app = FastAPI(title="mobile-bridge", version="1.0.0")


def _adb_args(*args: str) -> list[str]:
    base = [settings.adb_path]
    if settings.android_serial:
        base.extend(["-s", settings.android_serial])
    base.extend(args)
    return base


def _run_adb(*args: str, check: bool = True, timeout: int = 20) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        _adb_args(*args),
        text=True,
        capture_output=True,
        timeout=timeout,
        check=check,
    )


def _device_serial() -> str:
    result = subprocess.run(
        [settings.adb_path, "devices"],
        text=True,
        capture_output=True,
        timeout=10,
        check=True,
    )
    devices: list[str] = []
    for line in result.stdout.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            devices.append(parts[0])
    if settings.android_serial:
        if settings.android_serial not in devices:
            raise RuntimeError(f"Android {settings.android_serial} не найден или не авторизован")
        return settings.android_serial
    if len(devices) != 1:
        raise RuntimeError(f"ожидалось одно Android-устройство, найдено: {len(devices)}")
    return devices[0]


def _ensure_forward() -> None:
    _run_adb(
        "forward",
        f"tcp:{settings.adb_forwarded_port}",
        f"tcp:{settings.android_agent_port}",
        timeout=10,
    )


def _prepare_mobile_network(request: ProbeRequest) -> None:
    if request.force_disable_wifi and settings.force_disable_wifi:
        _run_adb("shell", "svc", "wifi", "disable", check=False, timeout=10)
    if request.force_enable_data and settings.force_enable_data:
        _run_adb("shell", "svc", "data", "enable", check=False, timeout=10)


async def _agent_get(path: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{settings.agent_url}{path}")
        response.raise_for_status()
        return response.json()


async def _agent_post(path: str, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(f"{settings.agent_url}{path}", json=payload)
        response.raise_for_status()
        return response.json()


@app.get("/health")
async def health() -> dict[str, Any]:
    try:
        serial = _device_serial()
        _ensure_forward()
        agent = await _agent_get("/health")
        return {"status": "ok", "device": serial, "agent": agent}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/run")
async def run_probe(request: ProbeRequest) -> dict[str, Any]:
    try:
        serial = _device_serial()
        _ensure_forward()
        _prepare_mobile_network(request)
        result = await _agent_post(
            "/run",
            request.model_dump(),
            timeout=request.timeout_seconds + 15,
        )
        result["device"] = serial
        return result
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=str(exc)) from exc
