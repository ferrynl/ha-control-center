"""Read the traffic totals HA Bandwidth already publishes to Home Assistant."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import re

from .storage import size
from .supervisor import read_bandwidth_state

SOURCES = {"host": "Home Assistant server", "openwrt": "OpenWrt WAN", "modem": "Upstream modem"}
DIRECTIONS = ("rx", "tx")
MAX_AGE = timedelta(seconds=240)
REFRESH_SECONDS = 60


def state_value(payload, entity, now):
    if not isinstance(payload, dict) or payload.get("entity_id") != entity:
        return None, None
    attributes = payload.get("attributes")
    value = payload.get("state")
    if not isinstance(attributes, dict) or attributes.get("unit_of_measurement") != "B":
        return None, None
    if not isinstance(value, str) or re.fullmatch(r"[0-9]{1,19}", value) is None:
        return None, None
    value = size(int(value))
    if value is None:
        return None, None
    try:
        reported = datetime.fromisoformat(payload.get("last_reported") or payload.get("last_updated"))
        if reported.utcoffset() is None or not timedelta(0) <= now - reported <= MAX_AGE:
            return None, None
    except (TypeError, ValueError, OverflowError):
        return None, None
    return value, reported.isoformat()


def collect_bandwidth(reader=read_bandwidth_state, now=None):
    keys = [(source, direction) for source in SOURCES for direction in DIRECTIONS]
    entities = [f"sensor.ha_bandwidth_{source}_day_{direction}" for source, direction in keys]
    with ThreadPoolExecutor(max_workers=len(entities)) as pool:
        payloads = list(pool.map(reader, entities))
    now = datetime.now(timezone.utc) if now is None else now
    rows = {source: {"label": label} for source, label in SOURCES.items()}
    for (source, direction), entity, payload in zip(keys, entities, payloads, strict=True):
        value, stamp = state_value(payload, entity, now)
        rows[source][direction] = value
        rows[source][direction + "_sampled_at"] = stamp
    available = sum(row[direction] is not None for row in rows.values() for direction in DIRECTIONS)
    status = "reported" if available == len(keys) else "partial" if available else "unavailable"
    return {"status": status, "traffic": list(rows.values()), "checked_at": now.isoformat()}


class BandwidthMonitor:
    def __init__(self):
        self.snapshot = {"status": "unavailable", "traffic": [], "checked_at": None}

    def run(self, stop):
        while not stop.is_set():
            self.snapshot = collect_bandwidth()
            stop.wait(REFRESH_SECONDS)
