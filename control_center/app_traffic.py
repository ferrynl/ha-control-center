"""Measure live traffic for running HAOS apps through Supervisor."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3

from .bandwidth_report import report
from .migrate_history import FORMAT_VERSION
from .storage import size
from .storage_inventory import valid_slug
from .supervisor import get_json, read

INTERVAL = 60
MAX_APPS = 256
MAX_GAP = 180


def app_reading(app, request):
    slug = app["slug"]
    payload = request(f"/addons/{slug}/stats?one_shot", None)
    if not isinstance(payload, dict) or payload.get("result") != "ok":
        return None
    data = payload.get("data")
    if not isinstance(data, dict):
        return None
    rx, tx = size(data.get("network_rx")), size(data.get("network_tx"))
    # Supervisor also returns a zero pair for containers without network attribution.
    if rx is None or tx is None or not (rx or tx):
        return None
    label = app.get("name")
    return slug, label[:120] if isinstance(label, str) and label.strip() else slug, rx, tx


class AppTraffic:
    def __init__(self, path):
        self.path = Path(path)

    def record(self, at, readings):
        hour = at.strftime("%Y-%m-%dT%H")
        expiration = (at - timedelta(days=400)).strftime("%Y-%m-%dT%H")
        stamp = at.timestamp()
        with closing(sqlite3.connect(self.path, timeout=1)) as db, db:
            db.execute(f"PRAGMA user_version = {FORMAT_VERSION}")
            db.execute("""
                CREATE TABLE IF NOT EXISTS bandwidth_traffic (
                    hour TEXT NOT NULL, kind TEXT NOT NULL, source TEXT NOT NULL,
                    label TEXT NOT NULL, rx INTEGER NOT NULL, tx INTEGER NOT NULL,
                    PRIMARY KEY (hour, kind, source)
                ) WITHOUT ROWID
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS app_baseline (
                    slug TEXT PRIMARY KEY, stamp REAL NOT NULL, rx INTEGER NOT NULL, tx INTEGER NOT NULL
                ) WITHOUT ROWID
            """)
            for slug, label, rx, tx in readings:
                previous = db.execute(
                    "SELECT stamp, rx, tx FROM app_baseline WHERE slug=?", (slug,)
                ).fetchone()
                if previous:
                    last, old_rx, old_tx = previous
                    if stamp <= last:
                        continue
                    if stamp - last <= MAX_GAP and rx >= old_rx and tx >= old_tx:
                        db.execute("""
                            INSERT INTO bandwidth_traffic VALUES (?, 'app', ?, ?, ?, ?)
                            ON CONFLICT(hour,kind,source) DO UPDATE SET
                                label=excluded.label, rx=rx+excluded.rx, tx=tx+excluded.tx
                        """, (hour, slug, label, rx-old_rx, tx-old_tx))
                db.execute("INSERT OR REPLACE INTO app_baseline VALUES (?, ?, ?, ?)", (slug, stamp, rx, tx))
            db.execute("DELETE FROM app_baseline WHERE stamp < ?", (stamp-MAX_GAP,))
            db.execute("DELETE FROM bandwidth_traffic WHERE hour < ?", (expiration,))

    def report(self, day, period, source="", page=1):
        return {**report(self.path, day, period, "app", source, page), "native_app": True}

    def run(self, stop):
        with ThreadPoolExecutor(max_workers=8) as pool:
            while not stop.is_set():
                inventory = read("/addons")
                apps = inventory.get("addons") if isinstance(inventory, dict) else None
                if isinstance(apps, list):
                    running = [
                        app for app in apps[:MAX_APPS] if isinstance(app, dict)
                        and app.get("state") == "started" and valid_slug(app.get("slug"))
                    ]
                    recent = pool.map(lambda app: app_reading(app, get_json), running)
                    try:
                        self.record(datetime.now().astimezone(), (row for row in recent if row is not None))
                    except (OSError, sqlite3.Error):
                        pass
                stop.wait(INTERVAL)
