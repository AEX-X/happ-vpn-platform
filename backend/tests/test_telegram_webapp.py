import hashlib
import hmac
import time
from urllib.parse import urlencode

from app.telegram_webapp import validate_telegram_webapp_init_data

BOT_TOKEN = "123456:test-bot-token"


def _sign(fields: dict[str, str], token: str) -> str:
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret_key = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    return hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()


def _init_data(fields: dict[str, str], token: str = BOT_TOKEN) -> str:
    signed = dict(fields)
    signed["hash"] = _sign(fields, token)
    return urlencode(signed)


def test_valid_init_data_passes() -> None:
    fields = {"auth_date": str(int(time.time())), "query_id": "abc", "user": '{"id":42}'}
    result = validate_telegram_webapp_init_data(_init_data(fields), BOT_TOKEN)
    assert result is not None
    assert result["query_id"] == "abc"


def test_wrong_token_rejected() -> None:
    fields = {"auth_date": str(int(time.time())), "user": '{"id":42}'}
    data = _init_data(fields, token=BOT_TOKEN)
    assert validate_telegram_webapp_init_data(data, "999:wrong-token") is None


def test_missing_hash_rejected() -> None:
    assert validate_telegram_webapp_init_data("auth_date=1&user=x", BOT_TOKEN) is None


def test_stale_auth_date_rejected() -> None:
    old = str(int(time.time()) - 48 * 3600)  # 48h old
    assert validate_telegram_webapp_init_data(_init_data({"auth_date": old}), BOT_TOKEN) is None


def test_stale_allowed_when_ttl_disabled() -> None:
    old = str(int(time.time()) - 48 * 3600)
    result = validate_telegram_webapp_init_data(
        _init_data({"auth_date": old}), BOT_TOKEN, max_age_seconds=0
    )
    assert result is not None


def test_signature_field_does_not_break_validation() -> None:
    # Newer clients add an Ed25519 `signature` field that is NOT part of the
    # bot-token hash; validation must still succeed.
    fields = {"auth_date": str(int(time.time())), "user": '{"id":42}'}
    signed = dict(fields)
    signed["hash"] = _sign(fields, BOT_TOKEN)  # signed WITHOUT `signature`
    signed["signature"] = "ed25519-example"
    assert validate_telegram_webapp_init_data(urlencode(signed), BOT_TOKEN) is not None
