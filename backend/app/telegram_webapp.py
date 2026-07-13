import hashlib
import hmac
import json
import time
from typing import Any
from urllib.parse import parse_qsl

# Reject initData older than this — a captured, still-signed payload must not be
# replayable forever. Set to 0 to disable (e.g. in tests).
DEFAULT_MAX_AGE_SECONDS = 24 * 60 * 60


def validate_telegram_webapp_init_data(
    init_data: str,
    bot_token: str,
    max_age_seconds: int = DEFAULT_MAX_AGE_SECONDS,
) -> dict[str, Any] | None:
    if not init_data or not bot_token:
        return None
    try:
        parsed = dict(parse_qsl(init_data, keep_blank_values=True))
        hash_received = parsed.pop("hash", None)
        # The Ed25519 `signature` field (newer clients) is not part of the
        # bot-token hash and must be excluded from the data-check-string.
        parsed.pop("signature", None)
        if not hash_received:
            return None
        data_check_string = "\n".join(
            f"{k}={v}" for k, v in sorted(parsed.items())
        )
        secret_key = hmac.new(
            b"WebAppData", bot_token.encode(), hashlib.sha256
        ).digest()
        calculated = hmac.new(
            secret_key, data_check_string.encode(), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(calculated, hash_received):
            return None
        if not _auth_date_is_fresh(parsed.get("auth_date"), max_age_seconds):
            return None
        return parsed
    except (TypeError, ValueError, KeyError):
        return None


def _auth_date_is_fresh(auth_date: str | None, max_age_seconds: int) -> bool:
    if max_age_seconds <= 0:
        return True
    if not auth_date:
        return False
    try:
        issued = int(auth_date)
    except (TypeError, ValueError):
        return False
    return (time.time() - issued) <= max_age_seconds


def telegram_user_from_init(parsed: dict[str, Any]) -> dict[str, Any] | None:
    raw = parsed.get("user")
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None
