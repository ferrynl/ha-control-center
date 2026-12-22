"""Measure live traffic for running HAOS apps through Supervisor."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import sqlite3

from .docker_traffic import CONTAINER_ID, SOURCE, snapshot
import re
from .native_traffic import NativeTrafficHistory
from .storage import size

INTERVAL = 30
MAX_APPS = 256


def app_reading(app, request):
    slug = app["slug"]
    path = f"/addons/{slug}/stats"
    has_zero_counters = False
    # Older Supervisor releases and backends can differ in one-shot support.
    for endpoint in (path + "?one_shot", path):
        payload = request(endpoint, None)
        data = payload.get("data") if isinstance(payload, dict) and payload.get("result") == "ok" else None
        if not isinstance(data, dict):
            continue
        rx, tx = size(data.get("network_rx")), size(data.get("network_tx"))
        if rx is None or tx is None:
            continue
        if not (rx or tx):
            has_zero_counters = True
            continue
        label = app.get("name")
        return "sampled", (slug, label[:120] if isinstance(label, str) and label.strip() else slug, rx, tx)
    return ("zero_counters" if has_zero_counters else "stats_unavailable"), None


class AppTraffic(NativeTrafficHistory):
    def __init__(self, path):
        super().__init__(path, "app")
        self.collector = {"status": "starting"}

    def collect(self, pool):
        worker = snapshot()
        if worker and worker.get("status") == "checked":
            rows, generations = [], {}
            candidates = worker.get("rows")
            for row in candidates[:MAX_APPS] if isinstance(candidates, list) else ():
                if not isinstance(row, list) or len(row) != 5:
                    continue
                slug, label, rx, tx, generation = row
                if (not isinstance(slug, str) or not SOURCE.fullmatch(slug) or not isinstance(label, str)
                        or size(rx) is None or size(tx) is None
                        or not isinstance(generation, str) or not CONTAINER_ID.fullmatch(generation)):
                    continue
                rows.append((slug, label[:120], rx, tx))
                generations[slug] = "docker:" + generation
            # Each interface has its own generation/baseline, matching the old
            # HA Bandwidth app_counters/deltas behavior on interface resets.
            interfaces = worker.get("interfaces")
            if isinstance(interfaces, list):
                rows, generations = [], {}
                for row in interfaces[:MAX_APPS * 32]:
                    if not isinstance(row, list) or len(row) != 6:
                        continue
                    slug, label, rx, tx, generation, interface = row
                    if (not isinstance(slug, str) or not SOURCE.fullmatch(slug)
                            or not isinstance(label, str) or size(rx) is None or size(tx) is None
                            or not isinstance(generation, str) or not CONTAINER_ID.fullmatch(generation)
                            or not isinstance(interface, str) or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", interface)):
                        continue
                    baseline = slug + ":" + interface
                    if baseline in generations:
                        continue
                    rows.append((slug, label[:120], rx, tx, baseline))
                    generations[baseline] = "docker:" + generation
            counts = {key: worker[key] for key in ("running", "shared", "unavailable")
                      if type(worker.get(key)) is int and 0 <= worker[key] <= MAX_APPS}
            try:
                at = datetime.fromtimestamp(worker["checked_at"]).astimezone()
                self.record(at, rows, generations=generations)
            except (OSError, sqlite3.Error):
                self.collector = {"status": "storage_error"}
                return
            self.collector = {"status": "docker" if rows else "docker_no_samples",
                              "sampled": len({row[0] for row in rows}), **counts}
            failures = worker.get("failures")
            if isinstance(failures, list):
                self.collector["failures"] = [f for f in failures[:10] if isinstance(f, str) and re.fullmatch(r"[a-z0-9_]{1,64}", f)]
            return

        # Legacy HA Bandwidth used Docker network-interface counters exclusively.
        # Supervisor stats may represent shared namespaces and cannot be substituted.
        self.collector = {"status": "docker_unavailable" if worker else "worker_missing"}
        reason = worker.get("reason") if worker else None
        if isinstance(reason, str) and re.fullmatch(r"[a-z0-9_]{1,64}", reason):
            self.collector["reason"] = reason

    def report(self, day, period, source="", page=1):
        return {**super().report(day, period, source, page), "collector": self.collector}

    def run(self, stop):
        with ThreadPoolExecutor(max_workers=8) as pool:
            while not stop.is_set():
                self.collect(pool)
                stop.wait(INTERVAL)
