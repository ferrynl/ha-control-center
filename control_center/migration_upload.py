"""Bounded administrator uploads for offline migration."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from .migrate_history import preview, MAX_SOURCE_BYTES, MAX_EXPORT_BYTES

LIMITS={"bandwidth":MAX_SOURCE_BYTES,"security":MAX_EXPORT_BYTES}

def receive_upload(stream,length,source,directory):
    if source not in LIMITS or type(length) is not int or not 0<length<=LIMITS[source]:
        raise ValueError("Invalid source or upload size")
    if shutil.disk_usage(directory).free < 3*length + 64*1024*1024:
        raise ValueError("Insufficient free space for staged migration")
    path=Path(directory)/"source"
    with path.open("xb") as out:
        remaining=length
        while remaining:
            chunk=stream.read(min(remaining,65536))
            if not chunk:
                raise ValueError("Incomplete upload")
            out.write(chunk)
            remaining-=len(chunk)
    return path

def preview_upload(stream,length,source,directory):
    with TemporaryDirectory(prefix=".upload-",dir=directory) as work:
        path=receive_upload(stream,length,source,work)
        return preview(work, **{source:path})
