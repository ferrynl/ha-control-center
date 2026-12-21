"""Measure live traffic for running HAOS apps through Supervisor."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import sqlite3

from .native_traffic import NativeTrafficHistory
from .storage import size
from .storage_inventory import valid_slug
from .supervisor import get_json, read

INTERVAL = 60
MAX_APPS = 256


def app_reading(app, request):
    slug = app["slug"]
    payload = request(f"/addons/{slug}/stats?one_shot", None)
    if not isinstance(payload, dict) or payload.get("result") != "ok":
        return None
    data = payload.get("data")
    if not isinstance(data, dict):
        return None
    rx, tx = size(data.get("network_rx")), size(data.get("network_tx"))
    # Supervisor also returns a zero pair for containers without network attribution.
    if rx is None or tx is None or not (rx or tx):
        return None
    label = app.get("name")
    return slug, label[:120] if isinstance(label, str) and label.strip() else slug, rx, tx


class AppTraffic(NativeTrafficHistory):
    def __init__(self, path):
        super().__init__(path, "app")

    def run(self, stop):
        with ThreadPoolExecutor(max_workers=8) as pool:
            while not stop.is_set():
                inventory = read("/addons")
                apps = inventory.get("addons") if isinstance(inventory, dict) else None
                if isinstance(apps, list):
                    running = [
                        app for app in apps[:MAX_APPS] if isinstance(app, dict)
                        and app.get("state") == "started" and valid_slug(app.get("slug"))
                    ]
                    recent = pool.map(lambda app: app_reading(app, get_json), running)
                    try:
                        self.record(datetime.now().astimezone(), (row for row in recent if row is not None))
                    except (OSError, sqlite3.Error):
                        pass
                stop.wait(INTERVAL)
