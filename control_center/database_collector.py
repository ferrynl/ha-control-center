"""Measure explicitly configured local SQLite files without opening their contents."""
import os
import stat
from pathlib import Path
from .storage_inventory import valid_slug

def measure(paths):
    total=0
    seen=set()
    for path in paths:
        path=Path(path)
        for suffix in ("","-wal","-shm","-journal"):
            try:
                info=Path(str(path)+suffix).lstat()
            except FileNotFoundError:
                if not suffix:return None
                continue
            except OSError:return None
            if not stat.S_ISREG(info.st_mode):return None
            identity=(info.st_dev,info.st_ino)
            if identity not in seen:
                seen.add(identity)
                total+=info.st_size
    return total if seen else None

def collect(directory="/data/control-center"):
    # Own databases only. Other app paths are not mounted into this process.
    slug=os.environ.get("CC_SELF_SLUG","")
    if not valid_slug(slug):return []
    root=Path(directory)
    paths=[root/name for name in ("storage-history.sqlite3","database-history.sqlite3","import-bandwidth.sqlite3","import-security.sqlite3","import-bandwidth-archived.sqlite3","import-security-archived.sqlite3") if (root/name).exists()]
    value=measure(paths)
    return [{"slug":slug,"database_bytes":value,"database_scope":"sqlite"}] if value is not None else []
