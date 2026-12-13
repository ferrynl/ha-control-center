"""Database-specific size history from a separate trusted collector; never estimates from app totals."""
from datetime import timedelta
from pathlib import Path
import sqlite3
from contextlib import closing
from .storage import size
from .storage_inventory import valid_slug

class DatabaseHistory:
    def __init__(self,path):self.path=Path(path)
    def record(self,rows,day):
        with closing(sqlite3.connect(self.path,timeout=2)) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS database_daily (slug TEXT, day TEXT, bytes INTEGER NOT NULL, PRIMARY KEY(slug,day))")
            for row in rows:
                slug=row.get("slug")
                value=size(row.get("database_bytes"))
                if valid_slug(slug) and value is not None:
                    db.execute("INSERT INTO database_daily VALUES (?,?,?) ON CONFLICT(slug,day) DO UPDATE SET bytes=excluded.bytes",(slug,day.isoformat(),value))
            db.execute("DELETE FROM database_daily WHERE day < ?",((day-timedelta(days=365)).isoformat(),))
    def read(self,slug,day):
        if not valid_slug(slug):raise ValueError("Invalid app")
        if not self.path.is_file():return {"daily":[],"growth":{}}
        with closing(sqlite3.connect(self.path.absolute().as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
            rows=db.execute("SELECT day,bytes FROM database_daily WHERE slug=? AND day BETWEEN ? AND ? ORDER BY day",(slug,(day-timedelta(days=365)).isoformat(),day.isoformat())).fetchall()
        values=dict(rows)
        today=values.get(day.isoformat())
        growth={}
        for days in (1,7,30):
            old=values.get((day-timedelta(days=days)).isoformat())
            growth[str(days)]=today-old if today is not None and old is not None else None
        return {"daily":[{"day":d,"database_bytes":v} for d,v in rows],"growth":growth}
