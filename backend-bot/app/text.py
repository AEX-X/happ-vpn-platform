from __future__ import annotations

from app.models import ProbeRun, ServerProfile


STATUS_LABELS = {
    "idle": "ожидает запуска",
    "queued": "в очереди",
    "running": "выполняется",
    "published": "опубликован",
    "finished": "завершён",
    "failed": "ошибка",
    "cleaned": "очищен",
}

HEURISTIC_LABELS = {
    "green-like": "зелёный кандидат",
    "yellow-like": "жёлтый кандидат",
    "red-like": "красный кандидат",
    "unknown": "неизвестно",
}

RESULT_LABELS = {
    "pending": "ожидает проверки",
    "ok": "работает",
    "success": "успешно",
    "fail": "неуспешно",
    "error": "ошибка инфраструктуры",
    "unknown": "неизвестно",
}

MOBILE_STATUS_LABELS = {
    "disabled": "автопроверка выключена",
    "queued": "ожидает Android",
    "running": "проверяется на Android",
    "finished": "мобильная проверка завершена",
    "error": "ошибка автопроверки",
}

FAIL_REASON_LABELS = {
    "fail:na": "N/A",
    "fail:import": "не импортируется",
    "fail:connect": "не подключается",
    "fail:traffic": "нет трафика",
    "fail:manual": "ручной fail",
    "fail:profile_url_missing": "нет ссылки профиля",
    "fail:fetch_failed": "телефон не скачал JSON",
    "fail:xray_config_failed": "Xray не принял конфиг",
    "fail:xray_start_failed": "Xray не стартовал",
    "fail:connect_timeout": "таймаут подключения",
    "fail:wrong_exit_ip": "неверный выходной IP",
    "fail:agent_error": "ошибка Android-agent",
    "fail:smoke_failed": "smoke-проверка не прошла",
    "fail:vk_success": "пропущено: VK уже прошёл",
    "fail:not_tested": "не проверялось",
}


def render_status(status: str | None) -> str:
    if not status:
        return "-"
    return STATUS_LABELS.get(status, status)


def render_heuristic(label: str | None) -> str:
    if not label:
        return "-"
    return HEURISTIC_LABELS.get(label, label)


def render_result(value: str | None) -> str:
    if not value:
        return "-"
    if value in FAIL_REASON_LABELS:
        return FAIL_REASON_LABELS[value]
    return RESULT_LABELS.get(value, value)


def render_mobile_status(value: str | None) -> str:
    if not value:
        return "-"
    return MOBILE_STATUS_LABELS.get(value, value)


def format_run_summary(run: ProbeRun, profile: ServerProfile | None = None) -> str:
    server_name = profile.name if profile else f"id={run.server_profile_id}"
    lines = [
        f"Запуск: {run.run_key}",
        f"Сервер: {server_name}",
        f"IP: {run.target_ip or '-'}",
        f"Статус: {render_status(run.status)}",
        f"Оценка: {render_heuristic(run.heuristic_label)} ({run.heuristic_score if run.heuristic_score is not None else '-'})",
        f"Провайдер: {run.provider or '-'}",
        f"Префикс: {run.prefix or '-'}",
        f"VK: {render_result(run.vk_result)}",
        f"MAX: {render_result(run.max_result)}",
        f"Мобильная проверка: {render_mobile_status(run.mobile_status)}",
        f"VK variant: {run.vk_variant or '-'}",
        f"MAX variant: {run.max_variant or '-'}",
        f"Ошибка mobile: {run.mobile_last_error or '-'}",
        f"Итог: {render_result(run.final_result)}",
    ]
    return "\n".join(lines)


def format_publish_message(run: ProbeRun, profile: ServerProfile) -> str:
    return "\n".join(
        [
            f"Проба опубликована: {run.run_key}",
            f"Сервер: {profile.name}",
            f"IP: {run.target_ip or '-'}",
            f"Оценка: {render_heuristic(run.heuristic_label)} ({run.heuristic_score if run.heuristic_score is not None else '-'})",
            f"VK compat-ссылка: {run.vk_compat_url or '-'}",
            f"VK pure-ссылка: {run.vk_pure_url or '-'}",
            f"MAX compat-ссылка: {run.max_compat_url or '-'}",
            f"MAX pure-ссылка: {run.max_pure_url or '-'}",
            f"Мобильная проверка: {render_mobile_status(run.mobile_status)}",
            f"Итог: {render_result(run.final_result)}",
        ]
    )


def format_failure_message(run: ProbeRun, profile: ServerProfile | None = None) -> str:
    server_name = profile.name if profile else f"id={run.server_profile_id}"
    return "\n".join(
        [
            f"Проба завершилась ошибкой: {run.run_key}",
            f"Сервер: {server_name}",
            f"IP: {run.target_ip or '-'}",
            f"Ошибка: {run.last_error or 'неизвестно'}",
        ]
    )


def format_mobile_result_message(run: ProbeRun, profile: ServerProfile | None = None) -> str:
    server_name = profile.name if profile else f"id={run.server_profile_id}"
    return "\n".join(
        [
            f"Мобильная автопроверка завершена: {run.run_key}",
            f"Сервер: {server_name}",
            f"IP: {run.target_ip or '-'}",
            f"VK: {render_result(run.vk_result)} ({run.vk_variant or '-'})",
            f"MAX: {render_result(run.max_result)} ({run.max_variant or '-'})",
            f"Статус Android: {render_mobile_status(run.mobile_status)}",
            f"Итог: {render_result(run.final_result)}",
        ]
    )
