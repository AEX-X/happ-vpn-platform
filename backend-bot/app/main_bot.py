from __future__ import annotations

import asyncio
import ipaddress
import secrets
import socket
from typing import Iterable

from aiogram import Bot, Dispatcher, Router
from aiogram.filters import BaseFilter, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.crypto import encrypt_secret
from app.db import SessionLocal, init_db
from app.logging_setup import get_logger, setup_logging
from app.models import IpObservation, ProbeRun, ServerProfile, utcnow
from app.services.distributor import delete_probe_bundle
from app.services.ip_analysis import analyze_ip
from app.services.mobile_probe import MobileProbeUnavailable, check_mobile_bridge
from app.services.probe_engine import cleanup_probe
from app.services.verdicts import apply_verdict
from app.text import (
    format_run_summary,
    render_heuristic,
    render_mobile_status,
    render_result,
    render_status,
)

logger = get_logger(__name__)
router = Router()


HELP_TEXT = """Команды:
/add_server - добавить сервер
/list_servers - показать сохранённые серверы
/check_ip <ip> - проверить IP эвристически
/check_server <name> - поставить один сервер в очередь
/check_many <name1,name2,...> - поставить несколько серверов в очередь
/check_group <group> - поставить в очередь всю группу
/status - показать очередь и активные проверки
/last_result <name|ip> - последний результат
/mark_ok <run_id|run_key> <vk|max> - отметить успешную работу на мобильной сети
/mark_fail <run_id|run_key> <vk|max> <na|import|connect|traffic> - отметить тип неудачи
/history <ip|prefix|provider> - показать историю по IP/префиксу/провайдеру
/cleanup <run_id|run_key> - удалить опубликованные файлы и временный probe-стек
/probe_status - показать состояние Android-автопроверки
/retry_mobile <run_id|run_key> - повторить мобильную автопроверку опубликованного запуска
/manual_override <run_id|run_key> <ok|fail> - вручную задать итог, если Android недоступен
/cancel - отменить текущий ввод"""


class AdminFilter(BaseFilter):
    async def __call__(self, message: Message) -> bool:
        settings = get_settings()
        # Fail closed: a bot that custodies root SSH credentials must never grant
        # access when ADMIN_CHAT_IDS is unset or misconfigured.
        if not settings.admin_ids:
            return False
        return bool(
            message.from_user
            and (
                message.from_user.id in settings.admin_ids
                or message.chat.id in settings.admin_ids
            )
        )


class AddServerStates(StatesGroup):
    name = State()
    host = State()
    ssh_user = State()
    auth_type = State()
    secret = State()
    group_name = State()
    notes = State()


router.message.filter(AdminFilter())


def _command_args(message: Message) -> str:
    text = (message.text or "").strip()
    parts = text.split(maxsplit=1)
    return parts[1].strip() if len(parts) > 1 else ""


def _split_host_port(raw: str) -> tuple[str, int]:
    value = raw.strip()
    if value.count(":") == 1:
        host, port = value.rsplit(":", 1)
        if port.isdigit():
            return host.strip(), int(port)
    return value, 22


def _looks_like_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def _resolve_ip(value: str) -> str:
    if _looks_like_ip(value):
        return value
    return socket.gethostbyname(value)


def _split_names(raw: str) -> list[str]:
    if "," in raw:
        return [part.strip() for part in raw.split(",") if part.strip()]
    return [part.strip() for part in raw.split() if part.strip()]


async def _find_server_by_name(name: str) -> ServerProfile | None:
    async with SessionLocal() as session:
        return await session.scalar(select(ServerProfile).where(ServerProfile.name == name))


def _run_ref_predicate(run_ref: str):
    return ProbeRun.id == int(run_ref) if run_ref.isdigit() else ProbeRun.run_key == run_ref


async def _queue_profile(profile: ServerProfile) -> tuple[str, ProbeRun | None]:
    async with SessionLocal() as session:
        profile = await session.scalar(select(ServerProfile).where(ServerProfile.id == profile.id))
        if not profile:
            return "сервер не найден", None
        if not profile.enabled:
            return "сервер отключён", None
        active = await session.scalar(
            select(ProbeRun)
            .where(
                ProbeRun.server_profile_id == profile.id,
                ProbeRun.status.in_(["queued", "running", "published"]),
            )
            .order_by(ProbeRun.created_at.desc())
        )
        if active:
            return "уже выполняется", active

        try:
            target_ip = _resolve_ip(profile.host)
        except OSError:
            return "не удалось разрешить host", None
        analysis = await analyze_ip(target_ip, session)
        run = ProbeRun(
            run_key=secrets.token_hex(6),
            server_profile_id=profile.id,
            target_ip=analysis.ip,
            provider=analysis.provider,
            asn=analysis.asn,
            prefix=analysis.prefix,
            heuristic_score=analysis.heuristic_score,
            heuristic_label=analysis.heuristic_label,
            status="queued",
            final_result="unknown",
        )
        session.add(run)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            run.run_key = f"{secrets.token_hex(6)}-{secrets.token_hex(2)}"
            session.add(run)
            await session.commit()
        await session.refresh(run)
        return "поставлен в очередь", run


async def _list_status_lines() -> tuple[list[str], list[str]]:
    async with SessionLocal() as session:
        rows = await session.execute(
            select(ProbeRun.status, func.count(ProbeRun.id)).group_by(ProbeRun.status)
        )
        counters = [f"{status}: {count}" for status, count in rows.all()]
        active_runs = await session.execute(
            select(ProbeRun, ServerProfile.name)
            .join(ServerProfile, ServerProfile.id == ProbeRun.server_profile_id)
            .where(ProbeRun.status.in_(["queued", "running", "published"]))
            .order_by(ProbeRun.created_at.asc())
            .limit(10)
        )
        active = [
            f"{name}: {run.run_key} [{render_status(run.status)} / {render_mobile_status(run.mobile_status)}] {run.target_ip or '-'}"
            for run, name in active_runs.all()
        ]
        return counters, active


async def _send_text(message: Message, lines: Iterable[str]) -> None:
    await message.answer("\n".join(lines))


@router.message(Command("start", "help"))
async def help_handler(message: Message) -> None:
    await message.answer(HELP_TEXT)


@router.message(Command("cancel"))
async def cancel_handler(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Отменено.")


@router.message(Command("add_server"))
async def add_server_handler(message: Message, state: FSMContext) -> None:
    await state.set_state(AddServerStates.name)
    await message.answer("Имя сервера?")


@router.message(AddServerStates.name)
async def add_server_name(message: Message, state: FSMContext) -> None:
    value = (message.text or "").strip()
    if not value:
        await message.answer("Имя сервера не может быть пустым.")
        return
    await state.update_data(name=value)
    await state.set_state(AddServerStates.host)
    await message.answer("Host или IP. Можно в формате host:port, порт по умолчанию 22.")


@router.message(AddServerStates.host)
async def add_server_host(message: Message, state: FSMContext) -> None:
    host, port = _split_host_port((message.text or "").strip())
    if not host:
        await message.answer("Host не может быть пустым.")
        return
    await state.update_data(host=host, port=port)
    await state.set_state(AddServerStates.ssh_user)
    await message.answer("SSH-пользователь?")


@router.message(AddServerStates.ssh_user)
async def add_server_user(message: Message, state: FSMContext) -> None:
    ssh_user = (message.text or "").strip()
    if not ssh_user:
        await message.answer("SSH-пользователь не может быть пустым.")
        return
    await state.update_data(ssh_user=ssh_user)
    await state.set_state(AddServerStates.auth_type)
    await message.answer("Тип авторизации: отправь `password` или `private_key`.")


@router.message(AddServerStates.auth_type)
async def add_server_auth_type(message: Message, state: FSMContext) -> None:
    auth_type = (message.text or "").strip().lower()
    if auth_type not in {"password", "private_key"}:
        await message.answer("Нужно отправить ровно `password` или `private_key`.")
        return
    await state.update_data(auth_type=auth_type)
    await state.set_state(AddServerStates.secret)
    prompt = (
        "Отправь SSH-пароль."
        if auth_type == "password"
        else "Отправь полный текст приватного ключа."
    )
    await message.answer(prompt)


@router.message(AddServerStates.secret)
async def add_server_secret(message: Message, state: FSMContext) -> None:
    secret = message.text or ""
    if not secret.strip():
        await message.answer("Секрет не может быть пустым.")
        return
    await state.update_data(secret=secret)
    await state.set_state(AddServerStates.group_name)
    await message.answer("Имя группы или `-`, чтобы пропустить.")


@router.message(AddServerStates.group_name)
async def add_server_group(message: Message, state: FSMContext) -> None:
    value = (message.text or "").strip()
    await state.update_data(group_name=None if value in {"", "-"} else value)
    await state.set_state(AddServerStates.notes)
    await message.answer("Заметки или `-`, чтобы пропустить.")


@router.message(AddServerStates.notes)
async def add_server_notes(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    notes = (message.text or "").strip()
    server = ServerProfile(
        name=data["name"],
        host=data["host"],
        port=data["port"],
        ssh_user=data["ssh_user"],
        auth_type=data["auth_type"],
        encrypted_secret=encrypt_secret(data["secret"]),
        group_name=data["group_name"],
        notes=None if notes in {"", "-"} else notes,
        enabled=True,
    )
    async with SessionLocal() as session:
        session.add(server)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            await message.answer("Сервер с таким именем уже существует.")
            return
    await state.clear()
    await message.answer(f"Сервер {server.name} сохранён.")


@router.message(Command("list_servers"))
async def list_servers_handler(message: Message) -> None:
    async with SessionLocal() as session:
        profiles = list(
            (
                await session.scalars(
                    select(ServerProfile).order_by(ServerProfile.group_name.asc(), ServerProfile.name.asc())
                )
            )
            .all()
        )
        if not profiles:
            await message.answer("Сохранённых серверов пока нет.")
            return
        lines = []
        for profile in profiles:
            active = await session.scalar(
                select(ProbeRun)
                .where(
                    ProbeRun.server_profile_id == profile.id,
                    ProbeRun.status.in_(["queued", "running", "published"]),
                )
                .order_by(ProbeRun.created_at.desc())
            )
            status = active.status if active else "idle"
            lines.append(
                f"{profile.name} | {profile.host}:{profile.port} | {profile.ssh_user} | {profile.group_name or '-'} | {render_status(status)}"
            )
    await _send_text(message, lines)


@router.message(Command("check_ip"))
async def check_ip_handler(message: Message) -> None:
    raw = _command_args(message)
    if not raw:
        await message.answer("Использование: /check_ip <ip>")
        return
    try:
        ip = _resolve_ip(raw)
    except OSError as exc:
        await message.answer(f"Не удалось разрешить host: {exc}")
        return
    async with SessionLocal() as session:
        result = await analyze_ip(ip, session)
        await session.commit()
    await _send_text(
        message,
        [
            f"IP: {result.ip}",
            f"Провайдер: {result.provider or '-'}",
            f"ASN: {result.asn or '-'}",
            f"Префикс: {result.prefix or '-'}",
            f"Страна: {result.country or '-'}",
            f"Оценка: {render_heuristic(result.heuristic_label)} ({result.heuristic_score})",
            f"Причина: {result.reason}",
        ],
    )


@router.message(Command("check_server"))
async def check_server_handler(message: Message) -> None:
    name = _command_args(message)
    if not name:
        await message.answer("Использование: /check_server <name>")
        return
    profile = await _find_server_by_name(name)
    if not profile:
        await message.answer("Сервер не найден.")
        return
    status, run = await _queue_profile(profile)
    if not run:
        await message.answer(status)
        return
    if status == "уже выполняется":
        lines = [f"Уже выполняется: {run.run_key}", f"Статус: {render_status(run.status)}"]
        if run.status == "published":
            lines.extend(
                [
                    f"VK compat-ссылка: {run.vk_compat_url or '-'}",
                    f"MAX compat-ссылка: {run.max_compat_url or '-'}",
                ]
            )
        await _send_text(message, lines)
        return
    await _send_text(
        message,
        [
            f"Поставлено в очередь: {run.run_key}",
            f"IP: {run.target_ip or '-'}",
            f"Оценка: {render_heuristic(run.heuristic_label)} ({run.heuristic_score if run.heuristic_score is not None else '-'})",
            f"Провайдер: {run.provider or '-'}",
            "Worker опубликует HTTPS-ссылки после завершения деплоя.",
        ],
    )


@router.message(Command("check_many"))
async def check_many_handler(message: Message) -> None:
    raw = _command_args(message)
    names = _split_names(raw)
    if not names:
        await message.answer("Использование: /check_many <name1,name2,...>")
        return
    results: list[str] = []
    for name in names:
        profile = await _find_server_by_name(name)
        if not profile:
            results.append(f"{name}: не найден")
            continue
        status, run = await _queue_profile(profile)
        results.append(f"{name}: {status}{f' ({run.run_key})' if run else ''}")
    await _send_text(message, results)


@router.message(Command("check_group"))
async def check_group_handler(message: Message) -> None:
    group_name = _command_args(message)
    if not group_name:
        await message.answer("Использование: /check_group <group_name>")
        return
    async with SessionLocal() as session:
        profiles = list(
            (
                await session.scalars(
                    select(ServerProfile)
                    .where(ServerProfile.group_name == group_name, ServerProfile.enabled.is_(True))
                    .order_by(ServerProfile.name.asc())
                )
            )
            .all()
        )
    if not profiles:
        await message.answer("В этой группе нет серверов.")
        return
    lines = []
    for profile in profiles:
        status, run = await _queue_profile(profile)
        lines.append(f"{profile.name}: {status}{f' ({run.run_key})' if run else ''}")
    await _send_text(message, lines)


@router.message(Command("status"))
async def status_handler(message: Message) -> None:
    counters, active = await _list_status_lines()
    translated_counters = []
    for item in counters:
        status, count = item.split(": ", 1)
        translated_counters.append(f"{render_status(status)}: {count}")
    lines = ["Счётчики:"] + (translated_counters or ["запусков пока нет"]) + ["", "Активные:"] + (active or ["нет"])
    await _send_text(message, lines)


@router.message(Command("last_result"))
async def last_result_handler(message: Message) -> None:
    raw = _command_args(message)
    if not raw:
        await message.answer("Использование: /last_result <name|ip>")
        return

    async with SessionLocal() as session:
        profile = await session.scalar(select(ServerProfile).where(ServerProfile.name == raw))
        if profile:
            run = await session.scalar(
                select(ProbeRun)
                .where(ProbeRun.server_profile_id == profile.id)
                .order_by(ProbeRun.created_at.desc())
            )
        else:
            run = await session.scalar(
                select(ProbeRun).where(ProbeRun.target_ip == raw).order_by(ProbeRun.created_at.desc())
            )
        if not run:
            await message.answer("Запуск не найден.")
            return
        await message.answer(format_run_summary(run, profile), parse_mode=None)


@router.message(Command("mark_ok"))
async def mark_ok_handler(message: Message) -> None:
    raw = _split_names(_command_args(message))
    if len(raw) != 2:
        await message.answer("Использование: /mark_ok <run_id|run_key> <vk|max>")
        return
    run_ref, channel = raw
    async with SessionLocal() as session:
        predicate = ProbeRun.id == int(run_ref) if run_ref.isdigit() else ProbeRun.run_key == run_ref
        run = await session.scalar(select(ProbeRun).where(predicate))
        if not run:
            await message.answer("Запуск не найден.")
            return
        _, final_result = await apply_verdict(session, run, channel=channel, verdict="ok")
        await session.commit()
    await message.answer(f"Канал {channel.upper()} отмечен как рабочий. Итог: {render_result(final_result)}")


@router.message(Command("mark_fail"))
async def mark_fail_handler(message: Message) -> None:
    parts = _split_names(_command_args(message))
    if len(parts) != 3:
        await message.answer("Использование: /mark_fail <run_id|run_key> <vk|max> <na|import|connect|traffic>")
        return
    run_ref, channel, reason = parts
    if reason not in {"na", "import", "connect", "traffic"}:
        await message.answer("Причина должна быть одной из: na, import, connect, traffic")
        return
    async with SessionLocal() as session:
        predicate = ProbeRun.id == int(run_ref) if run_ref.isdigit() else ProbeRun.run_key == run_ref
        run = await session.scalar(select(ProbeRun).where(predicate))
        if not run:
            await message.answer("Запуск не найден.")
            return
        _, final_result = await apply_verdict(
            session, run, channel=channel, verdict=f"fail:{reason}"
        )
        await session.commit()
    await message.answer(
        f"Канал {channel.upper()} отмечен как {render_result(f'fail:{reason}')}. Итог: {render_result(final_result)}"
    )


@router.message(Command("history"))
async def history_handler(message: Message) -> None:
    raw = _command_args(message)
    if not raw:
        await message.answer("Использование: /history <ip|prefix|provider>")
        return
    async with SessionLocal() as session:
        if "/" in raw:
            prefix = await session.scalar(select(func.count()).select_from(IpObservation).where(IpObservation.prefix == raw))
            rep = await session.execute(
                select(ProbeRun)
                .where(ProbeRun.prefix == raw)
                .order_by(ProbeRun.created_at.desc())
                .limit(5)
            )
            lines = [f"Префикс: {raw}", f"Наблюдений: {prefix}"]
            lines.extend(
                f"{run.run_key} | {run.target_ip or '-'} | {render_result(run.final_result)} | {run.provider or '-'}"
                for run in rep.scalars().all()
            )
            await _send_text(message, lines)
            return

        if _looks_like_ip(raw):
            observations = await session.execute(
                select(IpObservation)
                .where(IpObservation.ip == raw)
                .order_by(IpObservation.observed_at.desc())
                .limit(5)
            )
            runs = await session.execute(
                select(ProbeRun)
                .where(ProbeRun.target_ip == raw)
                .order_by(ProbeRun.created_at.desc())
                .limit(5)
            )
            lines = [f"IP: {raw}", "Наблюдения:"]
            lines.extend(
                f"{render_heuristic(obs.heuristic_label)} ({obs.heuristic_score}) | {obs.provider or '-'} | {obs.prefix or '-'}"
                for obs in observations.scalars().all()
            )
            lines.append("Запуски:")
            lines.extend(
                f"{run.run_key} | {render_status(run.status)} | {render_result(run.final_result)} | {run.provider or '-'}"
                for run in runs.scalars().all()
            )
            await _send_text(message, lines)
            return

        runs = await session.execute(
            select(ProbeRun)
            .where(or_(ProbeRun.provider.ilike(f"%{raw}%"), ProbeRun.prefix.ilike(f"%{raw}%")))
            .order_by(ProbeRun.created_at.desc())
            .limit(10)
        )
        rows = list(runs.scalars().all())
        if not rows:
            await message.answer("История не найдена.")
            return
        lines = [f"История для: {raw}"]
        lines.extend(
            f"{run.run_key} | {run.target_ip or '-'} | {run.provider or '-'} | {render_result(run.final_result)}"
            for run in rows
        )
        await _send_text(message, lines)


@router.message(Command("probe_status"))
async def probe_status_handler(message: Message) -> None:
    settings = get_settings()
    lines = [
        f"Автопроверка: {'включена' if settings.mobile_autotest_enabled else 'выключена'}",
        f"Bridge URL: {settings.mobile_bridge_url}",
    ]
    async with SessionLocal() as session:
        rows = await session.execute(
            select(ProbeRun.mobile_status, func.count(ProbeRun.id)).group_by(ProbeRun.mobile_status)
        )
        counters = [
            f"{render_mobile_status(status)}: {count}"
            for status, count in rows.all()
        ]
    lines.append("Очередь Android:")
    lines.extend(counters or ["запусков пока нет"])
    if not settings.mobile_autotest_enabled:
        lines.append("Телефон сейчас не требуется: автопроверка отключена в .env.")
        await _send_text(message, lines)
        return
    try:
        health = await check_mobile_bridge()
        lines.append(f"Bridge: доступен")
        device = health.get("device") or health.get("android") or health.get("serial")
        if device:
            lines.append(f"Android: {device}")
    except MobileProbeUnavailable as exc:
        lines.append(f"Bridge: недоступен")
        lines.append(f"Ошибка: {exc}")
    await _send_text(message, lines)


@router.message(Command("retry_mobile"))
async def retry_mobile_handler(message: Message) -> None:
    raw = _command_args(message)
    if not raw:
        await message.answer("Использование: /retry_mobile <run_id|run_key>")
        return
    settings = get_settings()
    async with SessionLocal() as session:
        run = await session.scalar(select(ProbeRun).where(_run_ref_predicate(raw)))
        if not run:
            await message.answer("Запуск не найден.")
            return
        if not run.published_base_url:
            await message.answer("У запуска нет опубликованных ссылок. Сначала нужен успешный deploy.")
            return
        run.mobile_status = "queued" if settings.mobile_autotest_enabled else "disabled"
        run.mobile_last_error = None
        run.mobile_started_at = None
        run.mobile_finished_at = None
        run.vk_result = "pending"
        run.max_result = "pending"
        run.vk_variant = None
        run.max_variant = None
        run.final_result = "unknown"
        run.status = "published"
        await session.commit()
    if settings.mobile_autotest_enabled:
        await message.answer(f"Мобильная автопроверка поставлена в очередь: {raw}")
    else:
        await message.answer("Автопроверка сейчас выключена в .env. Запуск подготовлен, но Android не будет вызван.")


@router.message(Command("manual_override"))
async def manual_override_handler(message: Message) -> None:
    parts = _split_names(_command_args(message))
    if len(parts) != 2:
        await message.answer("Использование: /manual_override <run_id|run_key> <ok|fail>")
        return
    run_ref, verdict = parts
    if verdict not in {"ok", "fail"}:
        await message.answer("Итог должен быть ok или fail.")
        return
    async with SessionLocal() as session:
        run = await session.scalar(select(ProbeRun).where(_run_ref_predicate(run_ref)))
        if not run:
            await message.answer("Запуск не найден.")
            return
        if verdict == "ok":
            await apply_verdict(session, run, channel="vk", verdict="ok")
        else:
            await apply_verdict(session, run, channel="vk", verdict="fail:manual")
            await apply_verdict(session, run, channel="max", verdict="fail:manual")
        run.mobile_status = "finished"
        run.mobile_finished_at = run.mobile_finished_at or utcnow()
        await session.commit()
    await message.answer(f"Ручной итог сохранён: {render_result('success' if verdict == 'ok' else 'fail')}")


@router.message(Command("cleanup"))
async def cleanup_handler(message: Message) -> None:
    raw = _command_args(message)
    if not raw:
        await message.answer("Использование: /cleanup <run_id|run_key>")
        return

    async with SessionLocal() as session:
        predicate = ProbeRun.id == int(raw) if raw.isdigit() else ProbeRun.run_key == raw
        run = await session.scalar(select(ProbeRun).where(predicate))
        if not run:
            await message.answer("Запуск не найден.")
            return
        profile = await session.scalar(
            select(ServerProfile).where(ServerProfile.id == run.server_profile_id)
        )

    try:
        if profile:
            await cleanup_probe(profile, run.run_key)
        await delete_probe_bundle(run.run_key)
    except Exception as exc:  # noqa: BLE001
        await message.answer(f"Очистка завершилась ошибкой: {exc}")
        return
    cache_dir = get_settings().cache_dir_path / run.run_key
    if cache_dir.exists():
        import shutil

        shutil.rmtree(cache_dir, ignore_errors=True)
    async with SessionLocal() as session:
        fresh_run = await session.scalar(
            select(ProbeRun).where(ProbeRun.id == run.id)
        )
        if fresh_run:
            fresh_run.status = "cleaned"
            fresh_run.published_base_url = None
            fresh_run.vk_compat_url = None
            fresh_run.vk_pure_url = None
            fresh_run.max_compat_url = None
            fresh_run.max_pure_url = None
            await session.commit()
    await message.answer(f"Очистка завершена для {run.run_key}")


async def _main() -> None:
    setup_logging()
    await init_db()
    settings = get_settings()
    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN не настроен")
    bot = Bot(settings.bot_token)
    dp = Dispatcher()
    dp.include_router(router)
    logger.info("бот запущен")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(_main())
