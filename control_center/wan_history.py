"""Persist traffic deltas from the existing direct OpenWrt collector."""
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3

from .bandwidth_report import PERIODS, bounds

MAX_SAMPLE_GAP = 150


class WanHistory:
    def __init__(self, path):
        self.path = Path(path)

    def record(self, stamp, identity, uptime, rx, tx):
        hour = datetime.fromtimestamp(stamp).strftime("%Y-%m-%dT%H")
        expiration = (datetime.fromtimestamp(stamp) - timedelta(days=400)).strftime("%Y-%m-%dT%H")
        with closing(sqlite3.connect(self.path, timeout=1)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS baseline (id INTEGER PRIMARY KEY CHECK(id=1), "
                       "stamp REAL, identity TEXT, uptime INTEGER, rx INTEGER, tx INTEGER)")
            db.execute("CREATE TABLE IF NOT EXISTS traffic (hour TEXT PRIMARY KEY, rx INTEGER, tx INTEGER)")
            previous = db.execute("SELECT stamp, identity, uptime, rx, tx FROM baseline WHERE id=1").fetchone()
            if previous:
                last, source, previous_uptime, previous_rx, previous_tx = previous
                if stamp <= last:
                    return
                uptime_valid = uptime is None or previous_uptime is None or uptime >= previous_uptime
                if stamp-last <= MAX_SAMPLE_GAP and identity == source and uptime_valid and rx >= previous_rx and tx >= previous_tx:
                    db.execute("INSERT INTO traffic VALUES (?, ?, ?) ON CONFLICT(hour) DO UPDATE SET "
                               "rx=rx+excluded.rx, tx=tx+excluded.tx", (hour, rx-previous_rx, tx-previous_tx))
            db.execute("INSERT OR REPLACE INTO baseline VALUES (1, ?, ?, ?, ?, ?)", (stamp, identity, uptime, rx, tx))
            db.execute("DELETE FROM traffic WHERE hour < ?", (expiration,))

    def report(self, day, period):
        start, stop = bounds(day, period)
        rows = []
        try:
            uri = self.path.absolute().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
                rows = [{"bucket": bucket, "rx": rx, "tx": tx} for bucket, rx, tx in db.execute(
                    "SELECT substr(hour, 1, ?) AS bucket, SUM(rx), SUM(tx) FROM traffic "
                    "WHERE hour >= ? AND hour < ? GROUP BY bucket ORDER BY bucket",
                    (PERIODS[period], start.isoformat(), stop.isoformat()),
                )]
        except sqlite3.Error:
            pass
        return {"status": "reported" if rows else "unavailable", "start": start.isoformat(),
                "end": (stop-timedelta(days=1)).isoformat(), "buckets": rows, "native_wan": True}
