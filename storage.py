import json
import os
from datetime import datetime
from config import HISTORY_FILE


def _load_all() -> dict:
    if not os.path.exists(HISTORY_FILE):
        return {}
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _save_all(data: dict) -> None:
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def add_history_record(
    chat_id: int,
    ff_uid: str,
    region: str,
    requested_likes: int,
    status: str,
    note: str = "",
    actual_likes: int | None = None,
) -> None:
    data = _load_all()
    key = str(chat_id)
    if key not in data:
        data[key] = []

    record = {
        "ff_uid": ff_uid,
        "region": region,
        "requested_likes": requested_likes,
        "actual_likes": actual_likes if actual_likes is not None else requested_likes,
        "status": status,
        "note": note,
        "time": datetime.now().strftime("%d %b %Y, %I:%M %p"),
    }
    data[key].insert(0, record)
    # প্রতি ইউজারের শেষ ৫০টি রেকর্ড রাখা হবে
    data[key] = data[key][:50]
    _save_all(data)


def get_user_history(chat_id: int, limit: int = 10) -> list[dict]:
    data = _load_all()
    return data.get(str(chat_id), [])[:limit]


def get_user_stats(chat_id: int) -> tuple[int, int]:
    records = _load_all().get(str(chat_id), [])
    total_orders = len(records)
    total_success_likes = sum(
        int(r.get("actual_likes") or 0)
        for r in records
        if r.get("status") == "Success"
    )
    return total_orders, total_success_likes
