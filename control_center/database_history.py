"""Database-specific size history from a separate trusted collector; never estimates from app totals."""
from datetime import timedelta
from pathlib import Path
import sqlite3
from contextlib import closing
from .storage import size
from .storage_inventory import valid_slug

DATABASE_SCOPES = frozenset({"postgresql", "sqlite", "sqlite_candidates", "legacy"})

class DatabaseHistory:
    def __init__(self,path):self.path=Path(path)
    def record(self,rows,day):
        with closing(sqlite3.connect(self.path,timeout=2)) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS database_daily (slug TEXT, day TEXT, bytes INTEGER NOT NULL, scope TEXT NOT NULL DEFAULT 'legacy', PRIMARY KEY(slug,day))")
            # Serialize the one-time schema update with history writers.
            db.execute("BEGIN IMMEDIATE")
            if "scope" not in {column[1] for column in db.execute("PRAGMA table_info(database_daily)")}:
                db.execute("ALTER TABLE database_daily ADD COLUMN scope TEXT NOT NULL DEFAULT 'legacy'")
            for row in rows:
                slug=row.get("slug")
                value=size(row.get("database_bytes"))
                scope = row.get("database_scope")
                if not isinstance(scope, str) or scope not in DATABASE_SCOPES:
                    scope = "legacy"
                if valid_slug(slug) and value is not None:
                    db.execute(
                        "INSERT INTO database_daily (slug, day, bytes, scope) VALUES (?,?,?,?) "
                        "ON CONFLICT(slug,day) DO UPDATE SET bytes=excluded.bytes, scope=excluded.scope",
                        (slug, day.isoformat(), value, scope),
                    )
            db.execute("DELETE FROM database_daily WHERE day < ?",((day-timedelta(days=365)).isoformat(),))
    def read(self,slug,day):
        if not valid_slug(slug):raise ValueError("Invalid app")
        if not self.path.is_file():return {"daily":[],"growth":{}}
        with closing(sqlite3.connect(self.path.absolute().as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
            columns = {column[1] for column in db.execute("PRAGMA table_info(database_daily)")}
            if not columns:
                return {"daily": [], "growth": {}}
            query = (
                "SELECT day, bytes, scope FROM database_daily WHERE slug=? AND day BETWEEN ? AND ? ORDER BY day"
                if "scope" in columns else
                "SELECT day, bytes, 'legacy' FROM database_daily WHERE slug=? AND day BETWEEN ? AND ? ORDER BY day"
            )
            rows = db.execute(query, (slug, (day-timedelta(days=365)).isoformat(), day.isoformat())).fetchall()
        values = {stamp: (value, scope) for stamp, value, scope in rows}
        today=values.get(day.isoformat())
        growth={}
        for days in (1,7,30):
            old=values.get((day-timedelta(days=days)).isoformat())
            growth[str(days)] = today[0] - old[0] if today is not None and old is not None and today[1] == old[1] else None
        return {"daily":[{"day": d, "database_bytes": v, "database_scope": scope} for d, v, scope in rows],"growth":growth}
