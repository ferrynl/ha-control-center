"""Reject stale, duplicate or invalid external app measurements."""
import json
import time
from pathlib import Path
from .storage import size
from .storage_inventory import valid_slug
def read(path,now=None):
    if not path:return []
    try:
        with Path(path).open("rb") as stream:raw=stream.read(262145)
        if len(raw)>262144:return []
        data=json.loads(raw)
        now=time.time() if now is None else now
        stamp=data.get("sampled_at")
        if type(stamp) not in (int,float) or not 0<=now-stamp<=7200:return []
        if not isinstance(data.get("apps"),list):return []
        rows={}
        for row in data["apps"][:256]:
            if not isinstance(row,dict) or not valid_slug(row.get("slug")):continue
            slug=row["slug"]
            rows[slug]=None if slug in rows else size(row.get("database_bytes"))
        return [{"slug":slug,"database_bytes":value} for slug,value in rows.items() if value is not None]
    except (OSError,ValueError,AttributeError,RecursionError):return []
