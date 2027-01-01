"""Optional SMART worker. The UI only reads its published measurements."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

from .evidence_io import publish_owned
from .smart_diagnostics import (
    DEVICE, METRICS, diagnostic, normalize_device, normalize_identity, identity_text, protocol,
)

SMARTCTL = Path("/usr/sbin/smartctl")
SYS_BLOCK = Path("/sys/block")
MAX_DEVICES = 8
CAP_SYS_RAWIO = 17
PROC_STATUS = Path("/proc/self/status")
INTERVAL_SECONDS = 300


def sys_value(path):
    try:
        with path.open("rb") as stream:
            raw = stream.read(129)
        return raw.decode("ascii").strip() if len(raw) <= 128 else None
    except (OSError, UnicodeError):
        return None


def rawio_available(path=PROC_STATUS):
    """Report only the effective capability bit, not raw process metadata."""
    try:
        with path.open("rb") as stream:
            for line in stream.read(16384).splitlines():
                if line.startswith(b"CapEff:"):
                    return bool(int(line.split(b":", 1)[1].strip(), 16) & (1 << CAP_SYS_RAWIO))
    except (OSError, ValueError):
        pass
    return None


def sys_identity(path, name):
    vendor = identity_text(sys_value(path / "device/vendor"))
    transport = "nvme" if name.startswith("nvme") else "ata" if vendor == "ATA" else None
    rotational = sys_value(path / "queue/rotational")
    return {
        "device": name, "vendor": vendor,
        "model": identity_text(sys_value(path / "device/model")),
        "firmware": identity_text(sys_value(path / "device/rev") or sys_value(path / "device/firmware_rev")),
        "protocol": transport, "rotational": {"0": False, "1": True}.get(rotational),
    }


def payload_identity(payload):
    device = payload.get("device")
    support = payload.get("smart_support")
    device = device if isinstance(device, dict) else {}
    support = support if isinstance(support, dict) else {}
    return {
        "vendor": identity_text(payload.get("vendor")),
        "model": identity_text(payload.get("model_name")) or identity_text(payload.get("model_number")) or identity_text(payload.get("product")),
        "firmware": identity_text(payload.get("firmware_version")) or identity_text(payload.get("revision")),
        "protocol": protocol(device.get("protocol")),
        "smart_supported": support.get("available") if type(support.get("available")) is bool else None,
        "smart_enabled": support.get("enabled") if type(support.get("enabled")) is bool else None,
    }


def read_device(run, binary, name, method="auto"):
    # No shell, arbitrary arguments, configuration switches, or self-tests.
    args = [str(binary), "-a", "--json=o"]
    if method in ("ata", "nvme", "sat", "sat,12", "sat,16"):
        args.extend(["-d", method])
    args.append(str(Path("/dev") / name))
    try:
        result = run(args, capture_output=True, timeout=5, check=False)
    except subprocess.TimeoutExpired:
        return "timeout", None, {}
    except PermissionError:
        return "permission_denied", None, {}
    except OSError:
        return "command_failed", None, {}
    return parse_result(name, result)


def collect(run=subprocess.run, sys_block=SYS_BLOCK, binary=SMARTCTL):
    rawio = rawio_available()
    available = binary.is_file() and os.access(binary, os.X_OK)
    try:
        # Sort the bounded set only after discovering eligible block device names.
        names = sorted(entry.name for entry in sys_block.iterdir() if DEVICE.fullmatch(entry.name))
    except PermissionError:
        return {**diagnostic(True, True, available, reason="permission_denied"), "sys_rawio": rawio}, []
    except OSError:
        return {**diagnostic(True, True, available, reason="command_failed"), "sys_rawio": rawio}, []

    if not available:
        state = diagnostic(True, True, False, min(len(names), 256))
        state["sys_rawio"] = rawio
        state["inventory"] = [normalize_identity({**sys_identity(sys_block / name, name),
                                                  "read_status": "binary_missing"})
                              for name in names[:MAX_DEVICES]]
        return state, []

    rows, inventory, failures = [], [], []
    for name in names[:MAX_DEVICES]:
        identity = sys_identity(sys_block / name, name)
        hardware_protocol = identity.get("protocol")
        status, row, detail = read_device(run, binary, name)
        auto_protocol = detail.get("protocol")
        identity.update({key: value for key, value in detail.items() if value is not None})
        method = "auto"
        initial = None
        # Bounded fallbacks only when the protocol is known; never retry
        # permission/timeout/invalid-output errors or enable SMART ourselves.
        known = identity.get("protocol")
        # smartctl may identify a SATA SSD as SCSI through the kernel transport.
        # Keep the independent sysfs ATA/NVMe hint for a single explicit retry
        # instead of losing it when the auto-detected protocol is SCSI.
        if known not in ("ata", "nvme") and hardware_protocol in ("ata", "nvme"):
            known = hardware_protocol
        if (row is None and status in ("unsupported", "command_failed")
                and known in ("ata", "nvme") and identity.get("smart_supported") is not False
                and identity.get("smart_enabled") is not False):
            initial, method = status, known
            status, row, retry = read_device(run, binary, name, method)
            # Exit-status/partial-read flags describe the LAST attempt only.
            for key in ("exit_status", "partial_read"):
                identity.pop(key, None)
            identity.update({key: value for key, value in retry.items() if value is not None})
        # A known ATA disk reported through the SCSI layer may need SAT
        # (SCSI-to-ATA translation) when native ATA open/IDENTIFY fails.
        # At most three fixed SAT attempts for this observed hardware/exit case.
        if (row is None and hardware_protocol == "ata" and (auto_protocol == "scsi" or detail.get("ata_hint") is True)
                and method == "ata" and status == "command_failed"
                and identity.get("exit_status") == 2
                and identity.get("smart_supported") is not False
                and identity.get("smart_enabled") is not False):
            # Try only fixed SAT variants, and stop on explicit denial, timeout,
            # unsupported/disabled SMART, usable metrics or other exit codes.
            for method in ("sat", "sat,12", "sat,16"):
                status, row, retry = read_device(run, binary, name, method)
                for key in ("exit_status", "partial_read"):
                    identity.pop(key, None)
                identity.update({key: value for key, value in retry.items() if value is not None})
                if (row is not None or status != "command_failed" or identity.get("exit_status") != 2
                        or identity.get("smart_supported") is False or identity.get("smart_enabled") is False):
                    break
        inventory.append(normalize_identity({**identity, "read_status": status, "read_method": method,
                                             "initial_status": initial}))
        if row is not None:
            rows.append(row)
        else:
            failures.append(status)

    reason = "reported" if rows else (failures[0] if failures else "no_devices")
    report = diagnostic(True, True, True, min(len(names), 256), reason)
    report["sys_rawio"] = rawio
    report["failed_devices"] = len(failures)
    report["inventory"] = inventory
    return report, rows


def parse_result(name, result):
    code = result.returncode
    stderr = getattr(result, "stderr", b"")
    error_text = stderr[:8192].decode("utf-8", errors="replace").lower() if isinstance(stderr, bytes) else ""
    if len(result.stdout) > 262144:
        return "invalid_output", None, {"exit_status": code}
    try:
        payload = json.loads(result.stdout)
    except (ValueError, RecursionError):
        # smartctl or its wrapper can fail before emitting JSON.
        error_text += " " + result.stdout[:8192].decode("utf-8", errors="replace").lower()
        reason = "permission_denied" if ("permission denied" in error_text
                                        or "operation not permitted" in error_text) else "invalid_output"
        return reason, None, {"exit_status": code}
    if not isinstance(payload, dict):
        return "invalid_output", None, {"exit_status": code}

    identity = {**payload_identity(payload), "exit_status": code}
    details = payload.get("smartctl")
    messages = details.get("messages") if isinstance(details, dict) else None
    original = details.get("output") if isinstance(details, dict) else None
    combined = " ".join(
        item["string"][:512].lower() for item in messages[:16]
        if isinstance(item, dict) and isinstance(item.get("string"), str)
    ) if isinstance(messages, list) else ""
    # --json=o includes original text even when the JSON messages array
    # omits an IDENTIFY error. Never publish the raw output or serials.
    if isinstance(original, list):
        combined += " " + " ".join(line[:512].lower() for line in original[:64] if isinstance(line, str))
    combined += " " + error_text
    if "probable ata device behind a sat layer" in combined:
        identity["ata_hint"] = True
    denied = "permission denied" in combined or "operation not permitted" in combined
    unsupported = "unsupported" in combined or "not supported" in combined
    # Bits 0 and 1 are command-line/device-open failures. Bit 2 or an
    # optional log warning can coexist with independently valid SMART metrics.
    # Higher bits report disk health/errors and must not hide valid readings.
    row = normalize_device(name, payload)
    if code >= 0 and not (code & 3) and any(row[key] is not None for key in METRICS):
        identity["partial_read"] = bool(code & 4 or denied or unsupported)
        return "reported", row, identity
    if denied:
        return "permission_denied", None, identity
    if unsupported:
        return "unsupported", None, identity
    if code < 0 or code & 3:
        return "command_failed", None, identity
    return "unsupported", None, identity


def write_report(destination):
    report, devices = collect()
    payload = {"schema": 1, "sampled_at": time.time(), "diagnostics": report, "devices": devices}
    publish_owned(destination, payload)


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
