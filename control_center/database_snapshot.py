"""Reject stale, duplicate or invalid external app measurements."""
import json
import time
from pathlib import Path
from .evidence_io import read_evidence
from .storage import size
from .database_history import DATABASE_SCOPES
from .storage_inventory import valid_slug
HAOS_DATABASE_DIRECTORY = Path("/share/control-center-database")
MAX_BYTES = 262144

def read(path, now=None, *, managed_directory=None):
    if not path and managed_directory is None:return []
    try:
        raw = read_evidence(path, "database.json", MAX_BYTES, directory_path=managed_directory, owner=0)
        if raw is None or len(raw)>MAX_BYTES:return []
        data=json.loads(raw)
        now=time.time() if now is None else now
        stamp=data.get("sampled_at")
        if type(stamp) not in (int,float) or not 0<=now-stamp<=7200:return []
        if not isinstance(data.get("apps"),list):return []
        rows={}
        for row in data["apps"][:256]:
            if not isinstance(row,dict) or not valid_slug(row.get("slug")):continue
            slug=row["slug"]
            value = size(row.get("database_bytes"))
            scope = row.get("database_scope")
            measurement = {"slug": slug, "database_bytes": value}
            if isinstance(scope, str) and scope in DATABASE_SCOPES:
                measurement["database_scope"] = scope
            rows[slug] = None if slug in rows or value is None else measurement
        return [row for row in rows.values() if row is not None]
    except (OSError,ValueError,AttributeError,RecursionError):return []
