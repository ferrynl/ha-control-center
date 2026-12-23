"""Read-only, aggregate traffic history coverage, independent of connectivity."""
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
from time import monotonic

from .migrate_history import FORMAT_VERSION


def coverage(path, kind, now, archived=False):
    """Report persisted hourly buckets, not an inferred live sample timestamp."""
    result = {"status": "missing", "last_hour": None, "rows_today": None,
              "hours_today": None, "archived": archived}
    if not path or not Path(path).is_file():
        return result
    try:
        with closing(sqlite3.connect(Path(path).absolute().as_uri() + "?mode=ro",
                                     uri=True, timeout=0.1)) as db:
            db.execute("PRAGMA trusted_schema = OFF")
            db.execute("PRAGMA query_only = ON")
            deadline = monotonic() + 0.25
            db.set_progress_handler(lambda: monotonic() >= deadline, 1000)
            start = now.date().isoformat()
            end = (now.date() + timedelta(days=1)).isoformat()
            if kind == "openwrt":
                last = db.execute("SELECT MAX(hour) FROM traffic").fetchone()[0]
                rows, hours = db.execute(
                    "SELECT COUNT(*), COUNT(DISTINCT hour) FROM traffic WHERE hour>=? AND hour<?",
                    (start, end),
                ).fetchone()
            else:
                if db.execute("PRAGMA user_version").fetchone() != (FORMAT_VERSION,):
                    return {**result, "status": "invalid_format"}
                last = db.execute(
                    "SELECT MAX(hour) FROM bandwidth_traffic WHERE kind=?", (kind,)
                ).fetchone()[0]
                rows, hours = db.execute(
                    "SELECT COUNT(*), COUNT(DISTINCT hour) FROM bandwidth_traffic "
                    "WHERE kind=? AND hour>=? AND hour<?", (kind, start, end)
                ).fetchone()
            status = "empty"
            if last is not None:
                # The stored hour is in local collector time, not UTC or a precise timestamp.
                hour = datetime.strptime(last, "%Y-%m-%dT%H")
                age = now.replace(tzinfo=None) - hour
                status = "archived" if archived else (
                    "invalid_time" if age < timedelta(0) else
                    "stale" if age >= timedelta(hours=2) else "recent")
            return {**result, "status": status, "last_hour": last,
                    "rows_today": rows, "hours_today": hours}
    except (OSError, sqlite3.Error, TypeError, ValueError):
        return {**result, "status": "read_error"}


def diagnostics(sources, now=None):
    now = datetime.now().astimezone() if now is None else now
    entries = [{"source": name, **coverage(path, kind, now, archived)}
               for name, path, kind, archived in sources]
    return {"checked_at": now.isoformat(), "scope": "Persisted hourly traffic buckets; not live counters",
            "entries": entries}
