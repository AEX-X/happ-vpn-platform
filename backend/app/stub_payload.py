import copy
import json
from pathlib import Path

_DATA_DIR = Path(__file__).resolve().parent / "data"
_STUB_PATH = _DATA_DIR / "me_stub.json"


def load_me_stub() -> dict:
    with open(_STUB_PATH, encoding="utf-8") as f:
        return json.load(f)


def me_response_for_telegram(telegram_id: int, bot_username: str) -> dict:
    data = copy.deepcopy(load_me_stub())
    data["ref_link"] = f"t.me/{bot_username}?start=u{telegram_id}"
    return data
