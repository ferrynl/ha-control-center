"""Normalize SMART observations without exposing command output or serial numbers."""
import re

from .storage import size

DEVICE = re.compile(r"(?:sd[a-z]{1,3}|nvme[0-9]{1,3}n[0-9]{1,3})")
METRICS = (
    "passed", "temperature_c", "power_on_hours", "wear_percent", "media_errors",
    "reallocated_sectors", "pending_sectors", "uncorrectable_sectors",
)
LIMITS = {"temperature_c": 150, "wear_percent": 255}
REASONS = (
    "disabled", "worker_missing", "binary_missing", "no_devices", "permission_denied",
    "timeout", "unsupported", "invalid_output", "command_failed", "reported", "stale",
)


def flag(value):
    return value if type(value) is bool else None


def metric(key, value):
    if key == "passed":
        return flag(value)
    value = size(value)
    return value if value is not None and value <= LIMITS.get(key, 2**63 - 1) else None



# Only model-level metadata; never expose serials, WWNs, paths or raw output.
# Limit the alphabet and size at both collection and snapshot read boundaries.
IDENTITY_TEXT = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._+()/-]{0,79}")
PROTOCOLS = ("ata", "nvme", "scsi")
READ_METHODS = ("auto", "ata", "nvme", "sat", "sat,12", "sat,16")


def identity_text(value):
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if IDENTITY_TEXT.fullmatch(value) else None


def protocol(value):
    return value.lower() if isinstance(value, str) and value.lower() in PROTOCOLS else None


def normalize_identity(row):
    """Allowlist the independent identification and per-device diagnostics."""
    code = row.get("exit_status")
    method = row.get("read_method")
    reason = row.get("read_status")
    initial = row.get("initial_status")
    return {
        "device": row["device"],
        **{key: identity_text(row.get(key)) for key in ("vendor", "model", "firmware")},
        "protocol": protocol(row.get("protocol")),
        "rotational": flag(row.get("rotational")),
        "smart_supported": flag(row.get("smart_supported")),
        "smart_enabled": flag(row.get("smart_enabled")),
        "read_status": reason if reason in REASONS else None,
        "read_method": method if method in READ_METHODS else None,
        "initial_status": initial if initial in REASONS else None,
        "exit_status": code if type(code) is int and 0 <= code <= 255 else None,
        "partial_read": flag(row.get("partial_read")),
    }


def normalize_device(name, payload):
    def section(key):
        value = payload.get(key)
        return value if isinstance(value, dict) else {}

    nvme = section("nvme_smart_health_information_log")
    temperature = metric("temperature_c", section("temperature").get("current"))
    if temperature is None:
        temperature = nvme.get("temperature")
    hours = size(section("power_on_time").get("hours"))
    if hours is None:
        hours = nvme.get("power_on_hours")

    ata = {}
    attributes = section("ata_smart_attributes").get("table")
    if isinstance(attributes, list):
        for row in attributes[:256]:
            if isinstance(row, dict) and type(row.get("id")) is int and isinstance(row.get("raw"), dict):
                ata[row["id"]] = row["raw"].get("value")

    values = {
        "passed": section("smart_status").get("passed"),
        "temperature_c": temperature,
        "power_on_hours": hours,
        "wear_percent": nvme.get("percentage_used"),
        "media_errors": nvme.get("media_errors"),
        "reallocated_sectors": ata.get(5),
        "pending_sectors": ata.get(197),
        "uncorrectable_sectors": ata.get(198),
    }
    return {"device": name, **{key: metric(key, value) for key, value in values.items()}}


def diagnostic(enabled, worker_alive=None, binary_available=None, device_count=None, reason=None):
    count = device_count if type(device_count) is int and 0 <= device_count <= 256 else None
    if enabled is False:
        reason = "disabled"
    elif worker_alive is False and reason != "stale":
        reason = "worker_missing"
    elif binary_available is False:
        reason = "binary_missing"
    elif count == 0:
        reason = "no_devices"
    if reason not in REASONS:
        reason = None
    reported = enabled is True and worker_alive is True and binary_available is True and count and reason == "reported"
    return {
        "enabled": flag(enabled), "worker_alive": flag(worker_alive), "binary_available": flag(binary_available),
        "device_count": count, "reason": reason, "status": "partial" if reported else "unavailable",
    }
