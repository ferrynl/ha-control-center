"""Atomic publication of bounded local evidence."""
import json
import os
import tempfile
import stat
from pathlib import Path
def publish(path,data):
    path=Path(path)
    fd,name=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,"w") as stream:
            json.dump(data,stream,allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
            os.fchmod(stream.fileno(),0o644)
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)


SHARED_EVIDENCE_DIRECTORY = Path("/share/control-center-evidence")


def read_evidence(path, filename, limit):
    """Read an explicit mount or a service-owned snapshot on the HAOS share."""
    if path:
        with Path(path).open("rb") as stream:
            return stream.read(limit + 1)
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        directory = os.open(SHARED_EVIDENCE_DIRECTORY, directory_flags)
    except FileNotFoundError:
        return None
    try:
        metadata = os.fstat(directory)
        if metadata.st_uid != os.geteuid() or metadata.st_mode & 0o022:
            raise PermissionError("Untrusted shared evidence directory")
        try:
            fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        except FileNotFoundError:
            return None
        with os.fdopen(fd, "rb") as stream:
            metadata = os.fstat(stream.fileno())
            if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid()
                    or metadata.st_mode & 0o022):
                raise PermissionError("Untrusted shared evidence file")
            return stream.read(limit + 1)
    finally:
        os.close(directory)
