from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    agent_host: str = "127.0.0.1"
    agent_port: int = 8765
    xray_bin: str = "xray"
    work_dir: str = "/data/data/com.termux/files/home/mobile-probe-runs"
    curl_bin: str = "curl"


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
app = FastAPI(title="mobile-probe-agent", version="1.0.0")
active_processes: dict[str, subprocess.Popen] = {}


def _run_dir(request: ProbeRequest) -> Path:
    safe_name = f"{request.run_key}-{request.channel}-{request.variant}"
    return Path(settings.work_dir) / safe_name


def _cleanup_process(key: str) -> None:
    proc = active_processes.pop(key, None)
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


async def _download_profile(request: ProbeRequest, path: Path) -> None:
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(request.profile_url)
        response.raise_for_status()
        path.write_bytes(response.content)


def _validate_json(path: Path) -> None:
    with path.open("r", encoding="utf-8") as handle:
        json.load(handle)


def _start_xray(request: ProbeRequest, config_path: Path, log_path: Path) -> subprocess.Popen:
    key = f"{request.run_key}:{request.channel}:{request.variant}"
    _cleanup_process(key)
    log_file = log_path.open("wb")
    proc = subprocess.Popen(
        [settings.xray_bin, "run", "-c", str(config_path)],
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )
    active_processes[key] = proc
    return proc


def _curl_via_socks(url: str, timeout: int) -> str:
    result = subprocess.run(
        [
            settings.curl_bin,
            "--socks5-hostname",
            "127.0.0.1:10808",
            "-fsS",
            "--max-time",
            str(timeout),
            url,
        ],
        text=True,
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "curl failed")
    return result.stdout.strip()


async def _wait_for_egress(expected_ip: str, timeout_seconds: int) -> tuple[str, str | None]:
    deadline = time.monotonic() + timeout_seconds
    last_error: str | None = None
    while time.monotonic() < deadline:
        try:
            exit_ip = _curl_via_socks("https://api.ipify.org", timeout=10)
            if exit_ip == expected_ip:
                return exit_ip, None
            return exit_ip, "wrong_exit_ip"
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc)
            await asyncio.sleep(1)
    return "", last_error or "connect_timeout"


def _check_smoke_urls(urls: list[str]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for url in urls:
        try:
            body = _curl_via_socks(url, timeout=10)
            results.append({"url": url, "ok": True, "bytes": len(body)})
        except Exception as exc:  # noqa: BLE001
            results.append({"url": url, "ok": False, "error": str(exc)})
    return results


@app.get("/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "xray": shutil.which(settings.xray_bin) or settings.xray_bin,
        "curl": shutil.which(settings.curl_bin) or settings.curl_bin,
    }


@app.post("/run")
async def run_probe(request: ProbeRequest) -> dict[str, Any]:
    run_dir = _run_dir(request)
    run_dir.mkdir(parents=True, exist_ok=True)
    config_path = run_dir / "profile.json"
    log_path = run_dir / "xray.log"
    proc: subprocess.Popen | None = None
    key = f"{request.run_key}:{request.channel}:{request.variant}"
    try:
        try:
            await _download_profile(request, config_path)
        except Exception as exc:  # noqa: BLE001
            return {"status": "fail", "reason": "fetch_failed", "details": {"error": str(exc)}}

        try:
            _validate_json(config_path)
        except Exception as exc:  # noqa: BLE001
            return {"status": "fail", "reason": "xray_config_failed", "details": {"error": str(exc)}}

        proc = _start_xray(request, config_path, log_path)
        await asyncio.sleep(2)
        if proc.poll() is not None:
            return {"status": "fail", "reason": "xray_start_failed", "details": {"exit_code": proc.returncode}}

        exit_ip, error = await _wait_for_egress(request.expected_exit_ip, request.timeout_seconds)
        if error:
            return {"status": "fail", "reason": error, "exit_ip": exit_ip or None}

        smoke = _check_smoke_urls(request.smoke_urls)
        failed_smoke = [item for item in smoke if not item["ok"]]
        if failed_smoke:
            return {"status": "fail", "reason": "smoke_failed", "exit_ip": exit_ip, "details": {"smoke": smoke}}

        return {"status": "ok", "reason": "ok", "exit_ip": exit_ip, "details": {"smoke": smoke}}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "reason": "agent_error", "details": {"error": str(exc)}}
    finally:
        if proc:
            _cleanup_process(key)
