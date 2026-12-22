"""Bounded local history shared by native traffic collectors."""
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3

from .bandwidth_report import report
from .migrate_history import FORMAT_VERSION

MAX_GAP = 180
RETENTION_DAYS = 90


class NativeTrafficHistory:
    def __init__(self, path, kind):
        self.path = Path(path)
        self.kind = kind

    def prepare(self, db):
        db.execute(f"PRAGMA user_version = {FORMAT_VERSION}")
        db.execute("""
            CREATE TABLE IF NOT EXISTS bandwidth_traffic (
                hour TEXT NOT NULL, kind TEXT NOT NULL, source TEXT NOT NULL,
                label TEXT NOT NULL, rx INTEGER NOT NULL, tx INTEGER NOT NULL,
                PRIMARY KEY (hour, kind, source)
            ) WITHOUT ROWID
        """)

    def add(self, db, rows, at):
        db.executemany("""
            INSERT INTO bandwidth_traffic VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(hour,kind,source) DO UPDATE SET
                label=excluded.label, rx=rx+excluded.rx, tx=tx+excluded.tx
        """, rows)
        cutoff = (at - timedelta(days=RETENTION_DAYS)).strftime("%Y-%m-%dT%H")
        db.execute("DELETE FROM bandwidth_traffic WHERE hour < ?", (cutoff,))

    def record(self, at, readings, generation="", *, generations=None):
        hour = at.strftime("%Y-%m-%dT%H")
        stamp = at.timestamp()
        deltas = []
        with closing(sqlite3.connect(self.path, timeout=1)) as db, db:
            self.prepare(db)
            db.execute("""
                CREATE TABLE IF NOT EXISTS traffic_baseline (
                    source TEXT PRIMARY KEY, stamp REAL NOT NULL, generation TEXT NOT NULL,
                    rx INTEGER NOT NULL, tx INTEGER NOT NULL
                ) WITHOUT ROWID
            """)
            for reading in readings:
                source, label, rx, tx = reading[:4]
                baseline = reading[4] if len(reading) == 5 else source
                current_generation = generations.get(baseline, generation) if generations else generation
                previous = db.execute(
                    "SELECT stamp, generation, rx, tx FROM traffic_baseline WHERE source=?", (baseline,)
                ).fetchone()
                if previous:
                    last, old_generation, old_rx, old_tx = previous
                    if stamp <= last:
                        continue
                    if current_generation == old_generation and stamp-last <= MAX_GAP and rx >= old_rx and tx >= old_tx:
                        deltas.append((hour, self.kind, source, label, rx-old_rx, tx-old_tx))
                db.execute("INSERT OR REPLACE INTO traffic_baseline VALUES (?, ?, ?, ?, ?)",
                           (baseline, stamp, current_generation, rx, tx))
            db.execute("DELETE FROM traffic_baseline WHERE stamp < ?", (stamp-MAX_GAP,))
            self.add(db, deltas, at)

    def record_deltas(self, deltas):
        at = datetime.now().astimezone()
        with closing(sqlite3.connect(self.path, timeout=1)) as db, db:
            self.prepare(db)
            self.add(db, ((hour, self.kind, source, source, rx, tx)
                          for (hour, source), (rx, tx) in deltas.items()), at)

    def report(self, day, period, source="", page=1):
        return {**report(self.path, day, period, self.kind, source, page), "native_" + self.kind: True}

