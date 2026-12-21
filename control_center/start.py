"""Prepare the HAOS data directory, then run the ingress service unprivileged."""
import ctypes
import os
import stat
import subprocess
import sys

UID = GID = 10001
HISTORY_DIRECTORY = "control-center"


def prepare_history_directory():
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parent = os.open("/data", flags)
    try:
        parent_metadata = os.fstat(parent)
        if os.getuid() == 0 and (parent_metadata.st_uid != 0 or parent_metadata.st_mode & 0o022):
            raise PermissionError("Unexpected writable or unowned parent data directory")
        try:
            os.mkdir(HISTORY_DIRECTORY, mode=0o700, dir_fd=parent)
        except FileExistsError:
            pass
        # On restart root has no DAC_OVERRIDE; inspect the already-private directory
        # without opening it for reading. Revalidate it after dropping privileges.
        existing = os.stat(HISTORY_DIRECTORY, dir_fd=parent, follow_symlinks=False)
        if os.getuid() == 0 and stat.S_ISDIR(existing.st_mode) and (existing.st_uid, existing.st_gid, stat.S_IMODE(existing.st_mode)) == (UID, GID, 0o700):
            return
        child = os.open(HISTORY_DIRECTORY, flags, dir_fd=parent)
        try:
            metadata = os.fstat(child)
            if os.getuid() == 0 and metadata.st_uid == 0 and metadata.st_gid == 0:
                # Only this directory, never recursively change ownership.
                os.fchmod(child, 0o700)
                os.fchown(child, UID, GID)
                metadata = os.fstat(child)
            if (metadata.st_uid, metadata.st_gid, stat.S_IMODE(metadata.st_mode)) != (UID, GID, 0o700):
                raise PermissionError("Unexpected Control Center history directory ownership or permissions")
        finally:
            os.close(child)
    finally:
        os.close(parent)


def main():
    # Disable privilege gains before any filesystem preparation or application code.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0) != 0:
        errno = ctypes.get_errno()
        raise OSError(errno, os.strerror(errno))
    try:
        if os.getuid() == 0:
            prepare_history_directory()
            if os.environ.get("CC_EMBEDDED_TRAFFIC") == "1":
                subprocess.Popen(
                    [sys.executable, "-m", "control_center.peer_traffic_worker", "--embedded"],
                    env={"PATH": os.defpath, "TZ": os.environ.get("TZ", "UTC")},
                )
            os.setgroups([])
            os.setgid(GID)
            os.setuid(UID)
        if (os.getuid(), os.getgid()) != (UID, GID) or (os.geteuid(), os.getegid()) != (UID, GID):
            raise PermissionError("Unexpected Control Center service identity")
        prepare_history_directory()
    except OSError as error:
        raise SystemExit("Cannot initialize private history storage: provision /data/control-center as UID/GID 10001 with mode 0700. Check ownership and permissions; service will not run as root.") from error
    # Fail closed if privilege dropping did not clear effective/permitted/ambient capabilities.
    with open("/proc/self/status", encoding="ascii") as status:
        caps = {line.split(":")[0]: line.split(":")[1].strip() for line in status if line.startswith(("CapEff:", "CapPrm:", "CapAmb:"))}
    if set(caps) != {"CapEff", "CapPrm", "CapAmb"} or any(int(value, 16) for value in caps.values()):
        raise SystemExit("Unexpected capabilities after storage initialization")
    os.environ.setdefault("CONTROL_CENTER_HISTORY_PATH", "/data/control-center/storage-history.sqlite3")
    os.execv(sys.executable, [sys.executable, "-m", "control_center.server"])


if __name__ == "__main__":
    main()
