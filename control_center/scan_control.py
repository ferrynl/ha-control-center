"""Fixed local scan commands for the separate CVE worker."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, closing
import fcntl
import json
import logging
import os
from pathlib import Path
import socket
import stat
import struct
from threading import Event, Lock
import time

from . import VERSION
from .storage_inventory import valid_slug
from .evidence_io import SHARED_EVIDENCE_DIRECTORY

SOCKET_NAME = "scan.sock"
MAX_REPLY_BYTES = 256 * 1024
MAX_COMMAND_BYTES = 40 * 1024
SCAN_INTERVAL = 21600
INVENTORY_INTERVAL = 3600
LOGGER = logging.getLogger(__name__)


def peer_is_service(connection):
    credentials = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
    return struct.unpack("3i", credentials)[1] == os.geteuid()


def check_directory(path):
    metadata = path.lstat()
    if not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o022:
        raise PermissionError("Untrusted scan-control directory")


class ScanCancelled(Exception):
    pass


def valid_selection(apps):
    return isinstance(apps, list) and 0 < len(apps) <= 256 and all(valid_slug(app) for app in apps)


def ask_worker(command, apps=None):
    """Call the installed worker without passing a target, path or executable."""
    path = Path(os.environ.get("CC_SCAN_SOCKET", SHARED_EVIDENCE_DIRECTORY / SOCKET_NAME))
    try:
        check_directory(path.parent)
        metadata = path.lstat()
        if not stat.S_ISSOCK(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077:
            raise PermissionError("Untrusted scan-control socket")
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(1.5)
            connection.connect(str(path))
            if not peer_is_service(connection):
                raise PermissionError("Unexpected scan worker owner")
            request = command if apps is None else command + " " + json.dumps(apps, separators=(",", ":"))
            connection.sendall(request.encode("ascii") + b"\n")
            with connection.makefile("rb") as stream:
                reply = stream.readline(MAX_REPLY_BYTES + 1)
                if len(reply) > MAX_REPLY_BYTES:
                    raise ValueError("Oversized scan worker reply")
                result = json.loads(reply)
                if (not isinstance(result, dict) or result.get("state") not in
                        ("idle", "running", "completed", "partial", "failed", "no_apps", "cancelled", "cleared") or
                        type(result.get("accepted")) is not bool):
                    raise ValueError("Invalid scan worker reply")
                return result
    except (OSError, ValueError):
        return {"state": "unavailable", "accepted": False}


def ask_managed_worker(command="status", apps=None):
    status = ask_worker("status")
    if status["state"] == "unavailable":
        return status
    if status.get("managed_controls") is not True:
        return {"state": "unavailable", "accepted": False, "reason": "legacy_worker"}
    return status if command == "status" else ask_worker(command, apps)


@contextmanager
def control_socket(path):
    """Own the listening socket for the lifetime of a single worker process."""
    check_directory(path.parent)
    lock = os.open(path.with_suffix(".lock"), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with closing(os.fdopen(lock, "rb+")), socket.socket(socket.AF_UNIX) as listener:
        metadata = os.fstat(lock)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077:
            raise PermissionError("Untrusted scan-control lock")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            existing = path.lstat()
        except FileNotFoundError:
            pass
        else:
            if not stat.S_ISSOCK(existing.st_mode) or existing.st_uid != os.geteuid():
                raise PermissionError("Unexpected file at scan socket path")
            # Refuse a listener from a process that doesn't hold our lock.
            with socket.socket(socket.AF_UNIX) as probe:
                probe.settimeout(1)
                try:
                    probe.connect(str(path))
                except ConnectionRefusedError:
                    path.unlink()
                else:
                    raise OSError("Scan-control socket in use")
        listener.bind(str(path))
        try:
            path.chmod(0o600)
            listener.listen(8)
            listener.settimeout(1)
            yield listener
        finally:
            path.unlink(missing_ok=True)


class ScanJobs:
    """Serialize scans and keep status available while Trivy works."""
    def __init__(self, executor, scan, refresh_inventory, clock=time.time, *, clear=None):
        self.executor = executor
        self.scan = scan
        self.refresh_inventory = refresh_inventory
        self.clock = clock
        self.clear = clear
        self.cancel = Event()
        self.active = None
        self.inventory = None
        self.state = {"state": "idle", "started_at": None, "finished_at": None}
        self.progress_lock = Lock()
        self.progress = {}
        self.events = []
        self.next_scan = float("inf") if clear is not None else 0
        self.next_inventory = 0

    def start(self, apps=None):
        if self.active is not None:
            return False
        self.state = {"state": "running", "started_at": self.clock(), "finished_at": None}
        with self.progress_lock:
            started = self.state["started_at"]
            self.progress = {"phase": "discovery", "visited": ["discovery"], "phase_started_at": started}
            self.events = [{"at": started, "phase": "discovery", "event": "phase"}]
        self.cancel.clear()
        if self.clear is None:
            self.active = self.executor.submit(self.scan, self.update_progress)
        else:
            self.active = self.executor.submit(self.scan, self.update_progress, apps, self.cancel)
        return True

    def update_progress(self, phase, **fields):
        with self.progress_lock:
            visited = self.progress["visited"]
            at = self.clock()
            if phase != self.progress["phase"]:
                self.events.append({"at": at, "phase": phase, "event": "phase"})
                self.progress["phase_started_at"] = at
            if phase not in visited:
                self.progress["visited"] = [*visited, phase]
            if fields.get("active_app"):
                self.progress["phase_started_at"] = at
                self.events.append({"at": at, "phase": phase, "event": "app_start",
                                    "slug": fields["active_app"], "cached": bool(fields.get("cached"))})
            elif phase == "scan" and fields.get("apps"):
                row = fields["apps"][-1]
                self.events.append({"at": at, "phase": phase, "event": "app_end", **row})
            self.progress.update(phase=phase, **fields)

    def tick(self):
        now = self.clock()
        if self.active is not None and self.active.done():
            try:
                self.state.update(self.active.result())
            except ScanCancelled:
                self.state["state"] = "cancelled"
            except Exception:
                LOGGER.exception("Security scan failed")
                self.state["state"] = "failed"
            self.state["finished_at"] = now
            self.active = None
            if self.clear is None:
                self.next_scan = now + SCAN_INTERVAL
            self.next_inventory = now + INVENTORY_INTERVAL
        if self.inventory is not None and self.inventory.done():
            try:
                self.inventory.result()
            except Exception:
                LOGGER.exception("Docker inventory refresh failed")
            self.inventory = None
        if now >= self.next_scan:
            self.start()
        if self.active is None and self.inventory is None and now >= self.next_inventory:
            self.inventory = self.executor.submit(self.refresh_inventory)
            self.next_inventory = now + INVENTORY_INTERVAL

    def response(self, command):
        accepted = False
        if self.clear is None:
            accepted = command == b"start\n" and self.start()
        elif command.startswith(b"select "):
            try:
                apps = json.loads(command[7:])
                if valid_selection(apps):
                    accepted = self.start(set(apps))
            except (ValueError, RecursionError):
                pass
        elif command == b"stop\n":
            with self.progress_lock:
                if self.active is not None and not self.active.done() and self.progress.get("phase") != "publishing":
                    self.cancel.set()
                    accepted = True
        elif command == b"clear\n" and self.active is None:
            stamp = self.clear()
            self.state = {"state": "cleared", "started_at": None, "finished_at": self.clock(), "snapshot_at": stamp}
            self.progress = {}
            self.events = []
            accepted = True
        with self.progress_lock:
            return {**self.state, "accepted": accepted, "worker_version": VERSION,
                    "managed_controls": self.clear is not None, "stopping": self.cancel.is_set() and self.active is not None,
                    "progress": dict(self.progress), "events": list(self.events)}


def serve(path, scan, refresh_inventory, *, clear=None):
    with control_socket(path) as listener, ThreadPoolExecutor(max_workers=1) as executor:
        jobs = ScanJobs(executor, scan, refresh_inventory, clear=clear)
        while True:
            jobs.tick()
            try:
                connection, _ = listener.accept()
            except TimeoutError:
                continue
            with connection:
                connection.settimeout(1)
                try:
                    if not peer_is_service(connection):
                        continue
                    with connection.makefile("rb") as stream:
                        command = stream.readline(MAX_COMMAND_BYTES + 1)
                    if len(command) <= MAX_COMMAND_BYTES and command.endswith(b"\n"):
                        connection.sendall(json.dumps(jobs.response(command)).encode() + b"\n")
                except OSError:
                    continue
