"""Read whole-archive backup sizes without attributing them to individual apps."""
from datetime import datetime

from .supervisor import read

SCAN_LIMIT = 500
DISPLAY_LIMIT = 100


def collect_backups(reader=read):
    data = reader("/backups")
    entries = data.get("backups") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return {"status": "unavailable", "backups": []}

    rows = []
    incomplete = len(entries) > SCAN_LIMIT
    for item in entries[:SCAN_LIMIT]:
        if not isinstance(item, dict):
            incomplete = True
            continue
        try:
            stamp = datetime.fromisoformat(item["date"])
            if stamp.utcoffset() is None:
                raise ValueError("Missing timezone")
        except (KeyError, TypeError, ValueError):
            incomplete = True
            continue

        size = item.get("size")
        if type(size) not in (int, float) or not 0 <= size <= 2**53 - 1:
            size = None
            incomplete = True
        kind = item.get("type")
        if kind not in ("full", "partial"):
            kind = "unknown"
            incomplete = True
        rows.append((stamp, {"date": stamp.isoformat(), "size_mb": size, "type": kind}))

    rows.sort(key=lambda result: result[0], reverse=True)
    return {
        "status": "partial" if incomplete or len(rows) > DISPLAY_LIMIT else "reported",
        "backups": [row for _, row in rows[:DISPLAY_LIMIT]],
    }
