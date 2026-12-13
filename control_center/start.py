"""Prepare the HAOS data directory, then run the ingress service unprivileged."""
import ctypes
import os
import stat
import sys

UID = GID = 10001
HISTORY_DIRECTORY = "control-center"


def prepare_history_directory():
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parent = os.open("/data", flags)
    try:
        try:
            os.mkdir(HISTORY_DIRECTORY, mode=0o700, dir_fd=parent)
        except FileExistsError:
            pass
        child = os.open(HISTORY_DIRECTORY, flags, dir_fd=parent)
        try:
            metadata = os.fstat(child)
            if metadata.st_uid == 0:
                os.fchmod(child, 0o700)
                os.fchown(child, UID, GID)
            elif (metadata.st_uid, metadata.st_gid, stat.S_IMODE(metadata.st_mode)) != (UID, GID, 0o700):
                raise PermissionError("Unexpected Control Center history directory ownership or permissions")
        finally:
            os.close(child)
    finally:
        os.close(parent)


def main():
    if os.getuid() == 0:
        prepare_history_directory()
        os.setgroups([])
        os.setgid(GID)
        os.setuid(UID)
    if os.getuid() != UID or os.getgid() != GID:
        raise SystemExit("Unexpected Control Center service identity")

    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0) != 0:
        errno = ctypes.get_errno()
        raise OSError(errno, os.strerror(errno))
    os.environ.setdefault("CONTROL_CENTER_HISTORY_PATH", "/data/control-center/storage-history.sqlite3")
    os.execv(sys.executable, [sys.executable, "-m", "control_center.server"])


if __name__ == "__main__":
    main()
