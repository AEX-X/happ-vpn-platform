from __future__ import annotations

import asyncio
import contextlib
import shutil
import socket
from datetime import timedelta

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.db import SessionLocal, init_db
from app.logging_setup import get_logger
from app.models import ProbeRun, ServerProfile
from app.models import utcnow
from app.services.distributor import delete_probe_bundle, publish_probe_bundle
from app.services.ip_analysis import analyze_ip
from app.services.mobile_probe import MobileProbeUnavailable, run_mobile_probe_matrix
from app.services.probe_engine import cleanup_probe, deploy_probe
from app.services.verdicts import apply_verdict
from app.text import format_failure_message, format_mobile_result_message, format_publish_message

logger = get_logger(__name__)


def _describe_exception(exc: Exception) -> str:
    if isinstance(exc, TimeoutError):
        return "Превышен таймаут SSH/финальной проверки после деплоя"
    message = str(exc).strip()
    return message or exc.__class__.__name__


class WorkerRuntime:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.active_tasks: dict[int, asyncio.Task[None]] = {}
        self.active_mobile_tasks: dict[int, asyncio.Task[None]] = {}
        self.scheduler = AsyncIOScheduler()
        self.bot = Bot(self.settings.bot_token) if self.settings.bot_token else None
        self._stop = asyncio.Event()

    async def start(self) -> None:
        await init_db()
        self.settings.cache_dir_path.mkdir(parents=True, exist_ok=True)
        self.scheduler.add_job(self.cleanup_expired_runs, "interval", hours=1)
        self.scheduler.start()
        logger.info("worker запущен")
        while not self._stop.is_set():
            await self._schedule_new_runs()
            await self._schedule_mobile_runs()
            await asyncio.sleep(self.settings.probe_poll_interval_seconds)

    async def stop(self) -> None:
        self._stop.set()
        self.scheduler.shutdown(wait=False)
        for task in list(self.active_tasks.values()):
            task.cancel()
        for task in list(self.active_mobile_tasks.values()):
            task.cancel()
        with contextlib.suppress(Exception):
            await asyncio.gather(
                *self.active_tasks.values(),
                *self.active_mobile_tasks.values(),
                return_exceptions=True,
            )
        if self.bot:
            await self.bot.session.close()

    async def _schedule_new_runs(self) -> None:
        free_slots = self.settings.max_concurrent_probes - len(self.active_tasks)
        if free_slots <= 0:
            return

        async with SessionLocal() as session:
            result = await session.scalars(
                select(ProbeRun.id)
                .where(ProbeRun.status == "queued")
                .order_by(ProbeRun.created_at.asc())
                .limit(free_slots)
            )
            run_ids = list(result)

        for run_id in run_ids:
            if run_id in self.active_tasks:
                continue
            task = asyncio.create_task(self._run_wrapper(run_id))
            self.active_tasks[run_id] = task

    async def _run_wrapper(self, run_id: int) -> None:
        try:
            await self.execute_run(run_id)
        finally:
            self.active_tasks.pop(run_id, None)

    async def execute_run(self, run_id: int) -> None:
        async with SessionLocal() as session:
            run = await session.scalar(
                select(ProbeRun)
                .options(selectinload(ProbeRun.server_profile))
                .where(ProbeRun.id == run_id)
            )
            if not run or run.status != "queued":
                return

            profile = run.server_profile
            run.status = "running"
            run.started_at = utcnow()
            await session.commit()

            deployed = False
            try:
                if not run.target_ip:
                    try:
                        target = socket.gethostbyname(profile.host)
                    except OSError:
                        target = profile.host
                    analysis = await analyze_ip(target, session)
                    run.target_ip = analysis.ip
                    run.provider = analysis.provider
                    run.asn = analysis.asn
                    run.prefix = analysis.prefix
                    run.heuristic_score = analysis.heuristic_score
                    run.heuristic_label = analysis.heuristic_label
                    await session.commit()

                target_ip, files = await deploy_probe(profile, run.run_key)
                deployed = True
                if run.target_ip != target_ip:
                    analysis = await analyze_ip(target_ip, session)
                    run.target_ip = analysis.ip
                    run.provider = analysis.provider
                    run.asn = analysis.asn
                    run.prefix = analysis.prefix
                    run.heuristic_score = analysis.heuristic_score
                    run.heuristic_label = analysis.heuristic_label
                    await session.commit()

                bundle = await publish_probe_bundle(run.run_key, files)
                run.published_base_url = bundle.base_url
                run.vk_compat_url = bundle.vk_compat_url
                run.vk_pure_url = bundle.vk_pure_url
                run.max_compat_url = bundle.max_compat_url
                run.max_pure_url = bundle.max_pure_url
                run.status = "published"
                run.mobile_status = "queued" if self.settings.mobile_autotest_enabled else "disabled"
                run.last_error = None
                await session.commit()
                await self.notify_admins(format_publish_message(run, profile))
                logger.info("probe published for %s (%s)", profile.name, run.run_key)
            except Exception as exc:  # noqa: BLE001
                logger.exception("probe run %s failed", run.run_key)
                run.status = "failed"
                run.final_result = "error"
                run.finished_at = utcnow()
                run.last_error = _describe_exception(exc)
                await session.commit()
                if deployed:
                    with contextlib.suppress(Exception):
                        await cleanup_probe(profile, run.run_key)
                shutil.rmtree(self.settings.cache_dir_path / run.run_key, ignore_errors=True)
                await self.notify_admins(format_failure_message(run, profile))

    async def _schedule_mobile_runs(self) -> None:
        if not self.settings.mobile_autotest_enabled:
            return
        free_slots = self.settings.mobile_probe_concurrency - len(self.active_mobile_tasks)
        if free_slots <= 0:
            return

        async with SessionLocal() as session:
            result = await session.scalars(
                select(ProbeRun.id)
                .where(ProbeRun.status == "published", ProbeRun.mobile_status == "queued")
                .order_by(ProbeRun.created_at.asc())
                .limit(free_slots)
            )
            run_ids = list(result)

        for run_id in run_ids:
            if run_id in self.active_mobile_tasks:
                continue
            task = asyncio.create_task(self._mobile_wrapper(run_id))
            self.active_mobile_tasks[run_id] = task

    async def _mobile_wrapper(self, run_id: int) -> None:
        try:
            await self.execute_mobile_run(run_id)
        finally:
            self.active_mobile_tasks.pop(run_id, None)

    async def execute_mobile_run(self, run_id: int) -> None:
        async with SessionLocal() as session:
            run = await session.scalar(
                select(ProbeRun)
                .options(selectinload(ProbeRun.server_profile))
                .where(ProbeRun.id == run_id)
            )
            if not run or run.status != "published" or run.mobile_status != "queued":
                return

            run.mobile_status = "running"
            run.mobile_started_at = utcnow()
            run.mobile_attempts = (run.mobile_attempts or 0) + 1
            run.mobile_last_error = None
            await session.commit()

            try:
                summary = await run_mobile_probe_matrix(run)
                run.mobile_status = "finished"
                run.mobile_finished_at = utcnow()
                run.mobile_last_error = None

                run.vk_variant = summary.vk.variant
                if summary.vk.status == "ok":
                    await apply_verdict(session, run, channel="vk", verdict="ok")
                    run.max_variant = summary.max.variant
                    if summary.max.reason:
                        run.max_result = f"fail:{summary.max.reason}"
                else:
                    await apply_verdict(
                        session,
                        run,
                        channel="vk",
                        verdict=f"fail:{summary.vk.reason or 'connect'}",
                    )

                if run.final_result != "success":
                    run.max_variant = summary.max.variant
                    if summary.max.status == "ok":
                        await apply_verdict(session, run, channel="max", verdict="ok")
                    else:
                        await apply_verdict(
                            session,
                            run,
                            channel="max",
                            verdict=f"fail:{summary.max.reason or 'connect'}",
                        )

                await session.commit()
                await self.notify_admins(format_mobile_result_message(run, run.server_profile))
            except MobileProbeUnavailable as exc:
                run.mobile_status = "error"
                run.mobile_finished_at = utcnow()
                run.mobile_last_error = str(exc)
                await session.commit()
                await self.notify_admins(
                    f"Автопроверка недоступна: {run.run_key}\n"
                    f"Сервер: {run.server_profile.name}\n"
                    f"IP: {run.target_ip or '-'}\n"
                    f"Ошибка: {run.mobile_last_error}"
                )
            except Exception as exc:  # noqa: BLE001
                logger.exception("mobile probe run %s failed", run.run_key)
                run.mobile_status = "error"
                run.mobile_finished_at = utcnow()
                run.mobile_last_error = _describe_exception(exc)
                await session.commit()
                await self.notify_admins(
                    f"Автопроверка завершилась ошибкой: {run.run_key}\n"
                    f"Сервер: {run.server_profile.name}\n"
                    f"IP: {run.target_ip or '-'}\n"
                    f"Ошибка: {run.mobile_last_error}"
                )

    async def cleanup_expired_runs(self) -> None:
        cutoff = utcnow() - timedelta(hours=self.settings.probe_run_ttl_hours)
        async with SessionLocal() as session:
            result = await session.scalars(
                select(ProbeRun).where(
                    ProbeRun.created_at < cutoff,
                    ProbeRun.status.in_(["published", "finished", "failed"]),
                )
            )
            runs = list(result)

        for run in runs:
            async with SessionLocal() as session:
                fresh_run = await session.scalar(
                    select(ProbeRun).where(ProbeRun.id == run.id)
                )
                if not fresh_run or fresh_run.status == "cleaned":
                    continue
                profile = await session.scalar(
                    select(ServerProfile).where(ServerProfile.id == fresh_run.server_profile_id)
                )
            try:
                if profile:
                    await cleanup_probe(profile, fresh_run.run_key)
                await delete_probe_bundle(fresh_run.run_key)
            except Exception:  # noqa: BLE001
                logger.exception("failed to cleanup distributor bundle for %s", fresh_run.run_key)
                continue
            cache_dir = self.settings.cache_dir_path / fresh_run.run_key
            shutil.rmtree(cache_dir, ignore_errors=True)
            async with SessionLocal() as session:
                stale = await session.scalar(select(ProbeRun).where(ProbeRun.id == run.id))
                if stale:
                    stale.status = "cleaned"
                    stale.published_base_url = None
                    stale.vk_compat_url = None
                    stale.vk_pure_url = None
                    stale.max_compat_url = None
                    stale.max_pure_url = None
                    await session.commit()

    async def notify_admins(self, text: str) -> None:
        if not self.bot or not self.settings.admin_ids:
            return
        for admin_id in self.settings.admin_ids:
            try:
                await self.bot.send_message(admin_id, text)
            except Exception:  # noqa: BLE001
                logger.exception("failed to notify admin %s", admin_id)

    async def health_payload(self) -> dict:
        async with SessionLocal() as session:
            rows = await session.execute(
                select(ProbeRun.status, func.count(ProbeRun.id)).group_by(ProbeRun.status)
            )
            counts = {status: count for status, count in rows.all()}
        return {
            "active_tasks": len(self.active_tasks),
            "active_mobile_tasks": len(self.active_mobile_tasks),
            "mobile_autotest_enabled": self.settings.mobile_autotest_enabled,
            "status_counts": counts,
        }
