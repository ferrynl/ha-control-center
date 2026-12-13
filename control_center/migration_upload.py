"""Bounded administrator uploads for a single-source offline migration preview."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
from .migrate_history import preview, MAX_SOURCE_BYTES, MAX_EXPORT_BYTES

LIMITS={"bandwidth":MAX_SOURCE_BYTES,"security":MAX_EXPORT_BYTES}

def preview_upload(stream, length, source, directory):
    if source not in LIMITS or type(length) is not int or not 0<length<=LIMITS[source]:
        raise ValueError("Invalid source or upload size")
    with TemporaryDirectory(prefix=".upload-",dir=directory) as work:
        path=Path(work)/"source"
        with path.open("xb") as out:
            remaining=length
            while remaining:
                chunk=stream.read(min(remaining,65536))
                if not chunk:
                    raise ValueError("Incomplete upload")
                out.write(chunk)
                remaining-=len(chunk)
        return preview(work, **{source:path})
