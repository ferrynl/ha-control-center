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


def publish_owned(path, data):
    """Atomically publish into a dedicated directory owned by the worker."""
    directory = path.parent
    directory.mkdir(mode=0o755, exist_ok=True)
    descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        metadata = os.fstat(descriptor)
        if metadata.st_uid != os.geteuid() or metadata.st_mode & 0o022:
            raise PermissionError("Evidence directory must be owned by the worker and protected from writes by others.")
        publish(Path(f"/proc/self/fd/{descriptor}") / path.name, data)
    finally:
        os.close(descriptor)


SHARED_EVIDENCE_DIRECTORY = Path("/share/control-center-evidence")


def read_evidence(path, filename, limit, *, directory_path=None, owner=None):
    """Read an explicit mount or a service-owned snapshot on the HAOS share."""
    if path:
        with Path(path).open("rb") as stream:
            return stream.read(limit + 1)
    if directory_path is None:
        directory_path = SHARED_EVIDENCE_DIRECTORY
    if owner is None:
        owner = os.geteuid()
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        directory = os.open(directory_path, directory_flags)
    except FileNotFoundError:
        return None
    try:
        metadata = os.fstat(directory)
        if metadata.st_uid != owner or metadata.st_mode & 0o022:
            raise PermissionError("Untrusted shared evidence directory")
        try:
            fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        except FileNotFoundError:
            return None
        with os.fdopen(fd, "rb") as stream:
            metadata = os.fstat(stream.fileno())
            if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != owner
                    or metadata.st_mode & 0o022):
                raise PermissionError("Untrusted shared evidence file")
            return stream.read(limit + 1)
    finally:
        os.close(directory)
