from __future__ import annotations

from fastapi import FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db import SessionLocal
from app.models import ProbeRun

app = FastAPI(title="mobile-probe-admin", version="1.0.0")


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/runs/{run_id}")
async def get_run(run_id: str) -> dict:
    async with SessionLocal() as session:
        if run_id.isdigit():
            predicate = ProbeRun.id == int(run_id)
        else:
            predicate = ProbeRun.run_key == run_id
        run = await session.scalar(
            select(ProbeRun)
            .options(selectinload(ProbeRun.server_profile))
            .where(predicate)
        )
        if not run:
            raise HTTPException(status_code=404, detail="запуск не найден")
        return {
            "id": run.id,
            "run_key": run.run_key,
            "server": run.server_profile.name,
            "target_ip": run.target_ip,
            "status": run.status,
            "final_result": run.final_result,
            "vk_result": run.vk_result,
            "max_result": run.max_result,
            "vk_compat_url": run.vk_compat_url,
            "max_compat_url": run.max_compat_url,
            "vk_pure_url": run.vk_pure_url,
            "max_pure_url": run.max_pure_url,
            "mobile_status": run.mobile_status,
            "mobile_started_at": run.mobile_started_at,
            "mobile_finished_at": run.mobile_finished_at,
            "mobile_last_error": run.mobile_last_error,
            "mobile_attempts": run.mobile_attempts,
            "vk_variant": run.vk_variant,
            "max_variant": run.max_variant,
            "error": run.last_error,
        }
