"""Read the validated migration database for the administrator dashboard."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3

from .migrate_history import FORMAT_VERSION

RECENT_ROWS = 48


def read_import(path):
    if path is None:
        return {"status": "not_configured"}
    try:
        location = Path(path).absolute().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(location, uri=True, timeout=1)) as db:
            db.execute("PRAGMA trusted_schema = OFF")
            db.execute("PRAGMA query_only = ON")
            if db.execute("PRAGMA user_version").fetchone() != (FORMAT_VERSION,):
                return {"status": "unsupported_version"}
            db.row_factory = sqlite3.Row
            traffic = db.execute("""
                SELECT hour, kind, source, label, rx, tx FROM bandwidth_traffic
                ORDER BY hour DESC, kind DESC, source DESC LIMIT ?
            """, (RECENT_ROWS,))
            bandwidth = [dict(row) for row in traffic]
            metrics = db.execute("""
                SELECT sampled_at, cpu, ram, swap FROM security_performance
                ORDER BY sampled_at DESC LIMIT ?
            """, (RECENT_ROWS,))
            performance = [dict(row) for row in metrics]
            result = {"status": "reported", "bandwidth": bandwidth, "performance": performance}
            if db.execute(
                "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='security_observations'"
            ).fetchone():
                result["security_observations"] = [
                    {"sampled_at": row["sampled_at"], **json.loads(row["payload"])}
                    for row in db.execute(
                        "SELECT sampled_at, payload FROM security_observations "
                        "ORDER BY sampled_at DESC LIMIT ?", (RECENT_ROWS,)
                    )
                ]
        return result
    except (OSError, sqlite3.Error, ValueError, TypeError):
        return {"status": "unavailable"}
