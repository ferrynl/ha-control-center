"""Read the SMART worker snapshot without accessing host devices."""
import json
from pathlib import Path
import time

from .evidence_io import read_evidence
from .smart_diagnostics import DEVICE, METRICS, diagnostic, metric

MAX_AGE = 900
MAX_BYTES = 65536
HAOS_SMART_DIRECTORY = Path("/share/control-center-smart")
SMART_FILENAME = "smart.json"


def read_snapshot(path, now=None, *, managed_directory=None):
    if path is None and managed_directory is None:
        return {**diagnostic(False), "sampled_at": None, "devices": []}
    try:
        if path is None:
            raw = read_evidence(None, SMART_FILENAME, MAX_BYTES, directory_path=managed_directory, owner=0)
            if raw is None:
                return {**diagnostic(False), "sampled_at": None, "devices": []}
        else:
            with Path(path).open("rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("Oversized SMART snapshot")
        payload = json.loads(raw)
        if not isinstance(payload, dict) or payload.get("schema") != 1:
            raise ValueError("Unsupported SMART snapshot")
        state = payload["diagnostics"]
        entries = payload["devices"]
        stamp = payload["sampled_at"]
        if not isinstance(state, dict) or not isinstance(entries, list):
            raise ValueError("Invalid SMART snapshot")
        if type(stamp) not in (int, float) or not 0 < stamp <= 253402300799:
            raise ValueError("Invalid SMART timestamp")
    except FileNotFoundError:
        return {**diagnostic(True, False), "sampled_at": None, "devices": []}
    except PermissionError:
        return {**diagnostic(True, reason="permission_denied"), "sampled_at": None, "devices": []}
    except (OSError, KeyError, ValueError, RecursionError):
        return {**diagnostic(True, reason="invalid_output"), "sampled_at": None, "devices": []}

    now = time.time() if now is None else now
    if not 0 <= now - stamp <= MAX_AGE:
        return {**diagnostic(True, False, reason="stale"), "sampled_at": stamp, "devices": []}

    devices = []
    for row in entries[:8]:
        if not isinstance(row, dict) or not isinstance(row.get("device"), str) or not DEVICE.fullmatch(row["device"]):
            continue
        fields = {key: metric(key, row.get(key)) for key in METRICS}
        if any(value is not None for value in fields.values()):
            devices.append({"device": row["device"], **fields})

    reason = state.get("reason")
    if reason == "reported" and not devices:
        reason = "invalid_output"
    report = diagnostic(True, True, state.get("binary_available"), state.get("device_count"), reason)
    failed = state.get("failed_devices")
    return {
        **report, "sampled_at": stamp, "devices": devices,
        "failed_devices": failed if type(failed) is int and 0 <= failed <= 8 else None,
    }
