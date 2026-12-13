"""Optional SMART worker. The UI only reads its published measurements."""
import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import time

from .smart_diagnostics import DEVICE, METRICS, diagnostic, normalize_device

SMARTCTL = Path("/usr/sbin/smartctl")
SYS_BLOCK = Path("/sys/block")
MAX_DEVICES = 8
INTERVAL_SECONDS = 300


def collect(run=subprocess.run, sys_block=SYS_BLOCK, binary=SMARTCTL):
    if not binary.is_file() or not os.access(binary, os.X_OK):
        return diagnostic(True, True, False), []
    try:
        # Sort the bounded set only after discovering eligible block device names.
        names = sorted(entry.name for entry in sys_block.iterdir() if DEVICE.fullmatch(entry.name))
    except PermissionError:
        return diagnostic(True, True, True, reason="permission_denied"), []
    except OSError:
        return diagnostic(True, True, True, reason="command_failed"), []

    rows = []
    failures = []
    for name in names[:MAX_DEVICES]:
        node = Path("/dev") / name
        try:
            result = run([str(binary), "-a", "-j", str(node)], capture_output=True, timeout=5, check=False)
        except subprocess.TimeoutExpired:
            failures.append("timeout")
            continue
        except PermissionError:
            failures.append("permission_denied")
            continue
        except OSError:
            failures.append("command_failed")
            continue

        status, row = parse_result(name, result)
        if row is not None:
            rows.append(row)
        else:
            failures.append(status)

    reason = "reported" if rows else (failures[0] if failures else "no_devices")
    report = diagnostic(True, True, True, min(len(names), 256), reason)
    report["failed_devices"] = len(failures)
    return report, rows


def parse_result(name, result):
    if len(result.stdout) > 262144:
        return "invalid_output", None
    try:
        payload = json.loads(result.stdout)
    except (ValueError, RecursionError):
        return "invalid_output", None
    if not isinstance(payload, dict):
        return "invalid_output", None

    details = payload.get("smartctl")
    messages = details.get("messages") if isinstance(details, dict) else None
    if isinstance(messages, list):
        combined = " ".join(
            item["string"].lower() for item in messages[:16]
            if isinstance(item, dict) and isinstance(item.get("string"), str)
        )
        if "permission denied" in combined or "operation not permitted" in combined:
            return "permission_denied", None
        if "unsupported" in combined or "not supported" in combined:
            return "unsupported", None
    if result.returncode < 0 or result.returncode & 3:
        return "command_failed", None

    row = normalize_device(name, payload)
    if all(row[key] is None for key in METRICS):
        return "unsupported", None
    return "reported", row


def write_report(destination):
    directory = destination.parent
    directory.mkdir(mode=0o755, exist_ok=True)
    metadata = directory.lstat()
    if not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.getuid() or metadata.st_mode & 0o022:
        raise PermissionError("SMART output directory must be owned by the worker and protected from writes by others.")

    report, devices = collect()
    payload = {"schema": 1, "sampled_at": time.time(), "diagnostics": report, "devices": devices}
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(payload, stream, allow_nan=False)
            stream.flush()
            os.fchmod(stream.fileno(), 0o644)
        temporary.replace(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    while True:
        write_report(args.output)
        if args.once:
            return
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
