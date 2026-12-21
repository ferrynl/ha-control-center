"""Measure live traffic for running HAOS apps through Supervisor."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import sqlite3

from .docker_traffic import CONTAINER_ID, snapshot
from .native_traffic import NativeTrafficHistory
from .storage import size
from .storage_inventory import valid_slug
from .supervisor import get_json, read

INTERVAL = 60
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
                if (not valid_slug(slug) or not isinstance(label, str)
                        or size(rx) is None or size(tx) is None
                        or not isinstance(generation, str) or not CONTAINER_ID.fullmatch(generation)):
                    continue
                rows.append((slug, label[:120], rx, tx))
                generations[slug] = "docker:" + generation
            counts = {key: worker[key] for key in ("running", "shared", "unavailable")
                      if type(worker.get(key)) is int and 0 <= worker[key] <= MAX_APPS}
            try:
                at = datetime.fromtimestamp(worker["checked_at"]).astimezone()
                self.record(at, rows, generations=generations)
            except (OSError, sqlite3.Error):
                self.collector = {"status": "storage_error"}
                return
            self.collector = {"status": "docker", "sampled": len(rows), **counts}
            return

        worker_status = "docker_unavailable" if worker else "worker_missing"
        inventory = read("/addons")
        apps = inventory.get("addons") if isinstance(inventory, dict) else None
        if not isinstance(apps, list):
            self.collector = {"status": "inventory_unavailable", "worker": worker_status}
            return
        running = [
            app for app in apps[:MAX_APPS] if isinstance(app, dict)
            and app.get("state") in ("started", "running", "startup")
            and valid_slug(app.get("slug"))
        ]
        outcomes = list(pool.map(lambda app: app_reading(app, get_json), running))
        counts = {
            "running": len(running),
            **{status: sum(outcome == status for outcome, _ in outcomes)
               for status in ("sampled", "zero_counters", "stats_unavailable")},
        }
        try:
            self.record(datetime.now().astimezone(), (row for _, row in outcomes if row is not None))
        except (OSError, sqlite3.Error):
            self.collector = {"status": "storage_error", **counts}
            return
        self.collector = {"status": "checked", "worker": worker_status, **counts}

    def report(self, day, period, source="", page=1):
        return {**super().report(day, period, source, page), "collector": self.collector}

    def run(self, stop):
        with ThreadPoolExecutor(max_workers=8) as pool:
            while not stop.is_set():
                self.collect(pool)
                stop.wait(INTERVAL)
