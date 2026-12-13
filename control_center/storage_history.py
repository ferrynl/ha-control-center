"""Persist daily Supervisor data/config measurements without reading app files."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3

from .storage import app_storage, size
from .storage_inventory import valid_slug

RETENTION_DAYS = 90


def first_day(now):
    return (now.astimezone(timezone.utc).date() - timedelta(days=RETENTION_DAYS - 1)).isoformat()


class StorageHistory:
    def __init__(self, path):
        self.path = Path(path).absolute()

    def record(self, apps, now):
        captured_at = now.astimezone(timezone.utc).isoformat(timespec="microseconds")
        measurements = []
        for app in apps:
            slug = app.get("slug")
            data = size(app.get("data_bytes"))
            config = size(app.get("config_bytes"))
            if valid_slug(slug) and (data is not None or config is not None):
                measurements.append((slug, captured_at[:10], captured_at, data, config))

        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS app_storage_daily (
                    slug TEXT NOT NULL,
                    day TEXT NOT NULL,
                    captured_at TEXT NOT NULL,
                    data_bytes INTEGER,
                    config_bytes INTEGER,
                    PRIMARY KEY (slug, day)
                )
            """)
            db.executemany("""
                INSERT INTO app_storage_daily VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (slug, day) DO UPDATE SET
                    captured_at = excluded.captured_at,
                    data_bytes = excluded.data_bytes,
                    config_bytes = excluded.config_bytes
                WHERE excluded.captured_at >= app_storage_daily.captured_at
                    AND (excluded.data_bytes IS NOT NULL) + (excluded.config_bytes IS NOT NULL)
                        >= (app_storage_daily.data_bytes IS NOT NULL)
                           + (app_storage_daily.config_bytes IS NOT NULL)
            """, measurements)
            db.execute("DELETE FROM app_storage_daily WHERE day < ?", (first_day(now),))

    def daily(self, slug, now):
        if not self.path.is_file():
            return []
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
            rows = db.execute("""
                SELECT day, captured_at, data_bytes, config_bytes
                FROM app_storage_daily
                WHERE slug = ? AND day BETWEEN ? AND ?
                ORDER BY day
            """, (slug, first_day(now), now.astimezone(timezone.utc).date().isoformat())).fetchall()
        return [
            {"day": day, "captured_at": captured_at, **app_storage(data, config)}
            for day, captured_at, data, config in rows
        ]
