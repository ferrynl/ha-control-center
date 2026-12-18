"""Bounded local history of normalized collector measurements and status changes."""
from contextlib import closing
from datetime import datetime, timezone
from math import isfinite
from pathlib import Path
import json
import sqlite3
import time

STATUSES = {
    "reported", "partial", "unavailable", "not_configured", "not_connected",
    "invalid_configuration", "dependency_missing", "error", "disabled",
}
DNS_METHODS = {"doh", "dot", "ipv6_primary", "ipv6_secondary", "ipv4_primary", "ipv4_secondary"}
RETENTION_SECONDS = 7 * 86400


def timestamp(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat()


def number(value, maximum):
    if type(value) in (int, float) and 0 <= value <= maximum and isfinite(value):
        return value
    return None


class MonitorHistory:
    def __init__(self, path, monitors):
        self.path = Path(path)
        self.monitors = monitors

    def current(self):
        entries = []
        for source, monitor in self.monitors.items():
            snapshot = monitor()
            status = snapshot.get("status")
            entries.append({
                "source": source,
                "status": status if isinstance(status, str) and status in STATUSES else "unavailable",
                "checked_at": snapshot.get("checked_at"),
            })
        return entries

    def record(self, now):
        entries = self.current()
        performance = self.monitors["Performance"]()
        dns = self.monitors["NextDNS"]()
        with closing(sqlite3.connect(self.path, timeout=1)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS samples (
                series TEXT, stamp INTEGER, payload TEXT NOT NULL,
                PRIMARY KEY(series, stamp)
            ) WITHOUT ROWID""")
            db.execute("DELETE FROM samples WHERE stamp < ?", (now - RETENTION_SECONDS,))
            # Store one performance sample per 5 seconds for the one-hour chart.
            db.execute("DELETE FROM samples WHERE series='performance' AND stamp < ?", (now - 3600,))
            if performance.get("checked_at"):
                sample = {"checked_at": performance["checked_at"], "cpu": number(performance.get("cpu"), 100)}
                for field in ("ram", "swap"):
                    sample[field] = number((performance.get(field) or {}).get("percent"), 100)
                measured_at = int(datetime.fromisoformat(sample["checked_at"]).timestamp())
                if now - 3600 <= measured_at <= now:
                    self.insert(db, "performance", measured_at, sample)
            # Save the latest health snapshot per five-minute interval.
            bucket = now - now % 300
            for entry in entries:
                if entry["source"] not in ("NextDNS", "OpenWrt", "Zyxel"):
                    continue
                method_rows = []
                if entry["source"] == "NextDNS":
                    for row in dns.get("results", []):
                        if row["method"] not in DNS_METHODS:
                            continue
                        method_rows.append({
                            "method": row["method"],
                            **{key: number(row.get(key), 60000) for key in
                               ("avg_ms", "jitter_ms", "sent", "received")},
                        })
                self.insert(db, "health:" + entry["source"], bucket, {
                    "source": entry["source"], "status": entry["status"], "checked_at": timestamp(now),
                    "results": method_rows,
                })
            for entry in entries:
                source, status = entry["source"], entry["status"]
                series = "incident:" + source
                previous = db.execute(
                    "SELECT payload FROM samples WHERE series=? ORDER BY stamp DESC LIMIT 1", (series,),
                ).fetchone()
                if previous is None or json.loads(previous[0])["status"] != status:
                    self.insert(db, series, now, {
                        "source": source, "status": status, "checked_at": timestamp(now),
                    })

    @staticmethod
    def insert(db, series, stamp, payload):
        db.execute("""INSERT INTO samples VALUES (?, ?, ?)
                      ON CONFLICT(series, stamp) DO UPDATE SET payload=excluded.payload""",
                   (series, stamp, json.dumps(payload, allow_nan=False)))

    def read(self, series, seconds, limit, now=None):
        now = int(time.time()) if now is None else now
        try:
            with closing(sqlite3.connect(self.path.absolute().as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
                rows = db.execute("""SELECT payload FROM samples
                    WHERE series GLOB ? AND stamp BETWEEN ? AND ?
                    ORDER BY stamp DESC, series LIMIT ?""", (series, now - seconds, now, limit))
                return {"status": "reported", "samples": [json.loads(row[0]) for row in rows]}
        except (OSError, sqlite3.Error, ValueError):
            return {"status": "unavailable", "samples": []}

    def run(self, stop):
        while not stop.wait(5):
            try:
                self.record(int(time.time()))
            except (OSError, sqlite3.Error, ValueError):
                # Live collectors and the ingress remain available if local storage is unavailable.
                continue
