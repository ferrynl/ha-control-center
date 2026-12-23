"""Bounded local history of normalized collector measurements and status changes."""
from contextlib import closing
from datetime import datetime, timezone
from math import isfinite
from pathlib import Path
import json
import sqlite3
import time

STATUSES = {
    "reported", "partial", "unavailable", "not_configured", "not_connected",
    "invalid_configuration", "dependency_missing", "error", "disabled", "no_devices",
}
DNS_METHODS = {"doh", "dot", "ipv6_primary", "ipv6_secondary", "ipv4_primary", "ipv4_secondary"}
RETENTION_SECONDS = 7 * 86400
REASONS = {"access_denied", "method_missing", "timeout", "http_error", "invalid_response",
           "invalid_session", "interface_down", "invalid_counters", "no_period", "history_write",
           "storage_error", "invalid_configuration", "collector_error", "docker_no_samples", "worker_missing",
           "docker_unavailable", "socket_missing", "socket_permission_denied", "docker_timeout",
           "docker_connection_failed", "invalid_docker_response", "docker_request_failed", "docker_http_error",
           "incomplete_app_coverage", "starting"}
STAGES = {"login", "wan_interface", "wan_device", "host_hints", "request", "bandwidth_periods",
          "bandwidth_counters", "bandwidth_monitor", "configuration", "history"}
PROTOCOLS = {"http", "ubus", "jsonrpc", "transport", "json"}
DIAGNOSTIC_FIELDS = ("status", "reason", "access_stage", "protocol", "code")


def safe_timestamp(value):
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        date = datetime.fromisoformat(value)
        if date.tzinfo is None:
            return None
        return date.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        return None


def normalize_entry(source, snapshot):
    status = snapshot.get("status")
    entry = {"source": source, "status": status if isinstance(status, str) and status in STATUSES else "unavailable",
             "checked_at": safe_timestamp(snapshot.get("checked_at"))}
    for key, allowed in (("reason", REASONS), ("access_stage", STAGES), ("protocol", PROTOCOLS)):
        value = snapshot.get(key)
        if isinstance(value, str) and value in allowed:
            entry[key] = value
    code = snapshot.get("code")
    if type(code) is int and -65535 <= code <= 65535:
        entry["code"] = code
    if source == "App traffic":
        if status == "docker":
            missing = snapshot.get("unavailable")
            incomplete = type(missing) is int and missing > 0
            entry["status"] = "partial" if incomplete else "reported"
            if incomplete:
                entry["reason"] = "incomplete_app_coverage"
        elif status in ("docker_no_samples", "worker_missing", "docker_unavailable", "storage_error", "starting"):
            entry["status"] = "partial" if status == "docker_no_samples" else "unavailable"
            entry.setdefault("reason", status)
        reason = snapshot.get("reason")
        if isinstance(reason, str) and len(reason) == 15 and reason.startswith("docker_http_"):
            suffix = reason[12:]
            if suffix.isascii() and suffix.isdigit() and 100 <= int(suffix) <= 599:
                entry.update(reason="docker_http_error", code=int(suffix))
    if snapshot.get("persistence") == "storage_error":
        entry.update(status="partial", reason="history_write", access_stage="history")
    return entry


def timestamp(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat()


def number(value, maximum):
    if type(value) in (int, float) and 0 <= value <= maximum and isfinite(value):
        return value
    return None


class MonitorHistory:
    def __init__(self, path, monitors):
        self.path = Path(path)
        self.monitors = monitors

    def snapshots(self):
        snapshots = {}
        for source, monitor in self.monitors.items():
            try:
                snapshot = monitor()
                if not isinstance(snapshot, dict):
                    raise ValueError
            except (OSError, ValueError, TypeError, AttributeError, KeyError, sqlite3.Error):
                snapshot = {"status": "unavailable", "reason": "collector_error"}
            snapshots[source] = snapshot
        return snapshots

    def current(self, snapshots=None):
        snapshots = self.snapshots() if snapshots is None else snapshots
        entries = [normalize_entry(source, snapshot) for source, snapshot in snapshots.items()]
        devices = snapshots.get("OpenWrt", {}).get("device_diagnostics")
        if isinstance(devices, dict):
            entries.append(normalize_entry("OpenWrt devices", devices))
        return entries

    def record(self, now):
        snapshots = self.snapshots()
        entries = self.current(snapshots)
        performance = snapshots.get("Performance", {})
        dns = snapshots.get("NextDNS", {})
        with closing(sqlite3.connect(self.path, timeout=1)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS samples (
                series TEXT, stamp INTEGER, payload TEXT NOT NULL,
                PRIMARY KEY(series, stamp)
            ) WITHOUT ROWID""")
            db.execute("DELETE FROM samples WHERE stamp < ?", (now - RETENTION_SECONDS,))
            # Store one performance sample per 5 seconds for the one-hour chart.
            db.execute("DELETE FROM samples WHERE series='performance' AND stamp < ?", (now - 3600,))
            checked_at = safe_timestamp(performance.get("checked_at"))
            if checked_at:
                sample = {"checked_at": checked_at, "cpu": number(performance.get("cpu"), 100)}
                for field in ("ram", "swap"):
                    data = performance.get(field)
                    sample[field] = number(data.get("percent"), 100) if isinstance(data, dict) else None
                measured_at = int(datetime.fromisoformat(sample["checked_at"]).timestamp())
                if now - 3600 <= measured_at <= now:
                    self.insert(db, "performance", measured_at, sample)
            # Save the latest health snapshot per five-minute interval.
            bucket = now - now % 300
            for entry in entries:
                if entry["source"] not in ("NextDNS", "OpenWrt", "Zyxel"):
                    continue
                method_rows = []
                if entry["source"] == "NextDNS":
                    dns_rows = dns.get("results")
                    for row in dns_rows if isinstance(dns_rows, list) else ():
                        if not isinstance(row, dict) or not isinstance(row.get("method"), str) or row["method"] not in DNS_METHODS:
                            continue
                        method_rows.append({
                            "method": row["method"],
                            **{key: number(row.get(key), 60000) for key in
                               ("avg_ms", "jitter_ms", "sent", "received")},
                        })
                self.insert(db, "health:" + entry["source"], bucket, {
                    "source": entry["source"], "status": entry["status"], "checked_at": timestamp(now),
                    "results": method_rows,
                })
            for entry in entries:
                source = entry["source"]
                series = "incident:" + source
                previous = db.execute(
                    "SELECT payload FROM samples WHERE series=? ORDER BY stamp DESC LIMIT 1", (series,),
                ).fetchone()
                old = json.loads(previous[0]) if previous else {}
                if previous is None or any(old.get(key) != entry.get(key) for key in DIAGNOSTIC_FIELDS):
                    payload = {key: entry[key] for key in DIAGNOSTIC_FIELDS if key in entry}
                    self.insert(db, series, now, {
                        "source": source, "checked_at": timestamp(now), "observed_at": entry["checked_at"], **payload,
                    })

    @staticmethod
    def insert(db, series, stamp, payload):
        db.execute("""INSERT INTO samples VALUES (?, ?, ?)
                      ON CONFLICT(series, stamp) DO UPDATE SET payload=excluded.payload""",
                   (series, stamp, json.dumps(payload, allow_nan=False)))

    def read(self, series, seconds, limit, now=None):
        now = int(time.time()) if now is None else now
        try:
            with closing(sqlite3.connect(self.path.absolute().as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
                rows = db.execute("""SELECT payload FROM samples
                    WHERE series GLOB ? AND stamp BETWEEN ? AND ?
                    ORDER BY stamp DESC, series LIMIT ?""", (series, now - seconds, now, limit))
                return {"status": "reported", "samples": [json.loads(row[0]) for row in rows]}
        except (OSError, sqlite3.Error, ValueError):
            return {"status": "unavailable", "samples": []}

    def run(self, stop):
        while not stop.wait(5):
            try:
                self.record(int(time.time()))
            except (OSError, sqlite3.Error, ValueError):
                # Live collectors and the ingress remain available if local storage is unavailable.
                continue
