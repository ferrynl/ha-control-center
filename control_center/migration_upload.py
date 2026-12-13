"""Bounded administrator uploads for offline migration."""
from pathlib import Path
import shutil
import hashlib
import hmac
from tempfile import TemporaryDirectory
from .migrate_history import preview, MAX_SOURCE_BYTES, MAX_EXPORT_BYTES

LIMITS={"bandwidth":MAX_SOURCE_BYTES,"security":MAX_EXPORT_BYTES}

def receive_upload(stream,length,source,directory,expected_digest=None):
    if source not in LIMITS or type(length) is not int or not 0<length<=LIMITS[source]:
        raise ValueError("Invalid source or upload size")
    if shutil.disk_usage(directory).free < 3*length + 64*1024*1024:
        raise ValueError("Insufficient free space for staged migration")
    path=Path(directory)/"source"
    digest=hashlib.sha256()
    with path.open("xb") as out:
        remaining=length
        while remaining:
            chunk=stream.read(min(remaining,65536))
            if not chunk:
                raise ValueError("Incomplete upload")
            digest.update(chunk)
            out.write(chunk)
            remaining-=len(chunk)
    if expected_digest is not None and not hmac.compare_digest(digest.hexdigest(),expected_digest):
        raise ValueError("Snapshot changed since preview")
    return path

def preview_upload(stream,length,source,directory):
    with TemporaryDirectory(prefix=".upload-",dir=directory) as work:
        path=receive_upload(stream,length,source,work)
        result=preview(work, **{source:path})
        with path.open("rb") as staged:
            result["snapshot_sha256"]=hashlib.file_digest(staged,"sha256").hexdigest()
        return result
