"""Read only fixed local handoff files; never access other add-ons' private directories.

The source app must explicitly publish a standalone snapshot to the shared folder.
Shared storage is untrusted: the normal migration validation still applies.
"""
import os
import stat
from contextlib import contextmanager
from .migration_upload import LIMITS

ROOT = "/share/control-center-migration"
NAMES = {"bandwidth":"bandwidth.sqlite3","security":"security.json","bandwidth-settings":"bandwidth-settings.json","security-settings":"security-settings.json"}
SOURCE_LIMITS = {**LIMITS,"bandwidth-settings":65536,"security-settings":65536}

@contextmanager
def open_source(source, root=None):
    if source not in NAMES:
        raise ValueError("Unsupported source")
    if root is None:
        root = "/share/control-center-security" if source.startswith("security") else ROOT
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(NAMES[source], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd,"rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= SOURCE_LIMITS[source]:
                raise ValueError("Invalid local snapshot")
            yield stream, info.st_size
    finally:
        os.close(directory)

def availability(root=None):
    result = {}
    for source in NAMES:
        try:
            with open_source(source, root) as (_, size):
                result[source] = {"status":"available","bytes":size}
        except (OSError,ValueError):
            result[source] = {"status":"unavailable","bytes":None}
    return result
