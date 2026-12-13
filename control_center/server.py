"""Administrator ingress-only development shell."""
import json
import os
import sqlite3
from datetime import datetime, timezone
from threading import Event, Thread
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from . import VERSION
from .bandwidth import BandwidthMonitor
from .imported_history import read_import
from .modules import overview
from .migration_inventory import inventory as migration_inventory
from .performance import PerformanceMonitor
from .runtime_security import collect as runtime_security
from .smart_snapshot import read_snapshot
from .storage_history import StorageHistory
from .storage_inventory import valid_slug
from .storage_monitor import StorageMonitor

ROOT = Path(__file__).parent
ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}

class Handler(BaseHTTPRequestHandler):
    bandwidth = BandwidthMonitor()
    performance = PerformanceMonitor()
    storage = StorageMonitor(StorageHistory(os.environ.get(
        "CONTROL_CENTER_HISTORY_PATH", "/data/storage-history.sqlite3"
    )))

    def do_GET(self):
        if self.client_address[0] != "172.30.32.2":
            self.send_error(403)
            return
        path = self.path.partition("?")[0]
        if path == "/api/overview":
            modules = overview()
            for module in modules:
                if module["key"] == "storage":
                    module["status"] = self.storage.snapshot["status"]
                elif module["key"] == "bandwidth":
                    module["status"] = self.bandwidth.snapshot["status"]
                elif module["key"] == "performance":
                    module["status"] = self.performance.snapshot["status"]
                elif module["key"] == "security":
                    module["status"] = "partial"
                elif module["key"] == "backups":
                    module["status"] = self.storage.backups["status"]
            body = self.encode_json({"version": VERSION, "modules": modules})
            kind = "application/json"
        elif path == "/api/performance/history":
            body = self.encode_json({"samples": self.performance.history.read(), "scope": "Last hour in memory; resets on restart"})
            kind = "application/json"
        elif path == "/api/performance":
            body = self.encode_json(self.performance.snapshot)
            kind = "application/json"
        elif path == "/api/security":
            body = self.encode_json(runtime_security())
            kind = "application/json"
        elif path == "/api/migration":
            body = self.encode_json(migration_inventory())
            kind = "application/json"
        elif path == "/api/imported-history":
            body = self.encode_json(read_import(os.environ.get("CONTROL_CENTER_IMPORTED_HISTORY_PATH") or None))
            kind = "application/json"
        elif path == "/api/bandwidth":
            body = self.encode_json(self.bandwidth.snapshot)
            kind = "application/json"
        elif path == "/api/backups":
            body = self.encode_json(self.storage.backups)
            kind = "application/json"
        elif path == "/api/storage/smart":
            body = self.encode_json(read_snapshot(os.environ.get("CONTROL_CENTER_SMART_SNAPSHOT") or None))
            kind = "application/json"
        elif path == "/api/storage":
            body = self.encode_json(self.storage.snapshot)
            kind = "application/json"
        elif path.startswith("/api/storage/history/"):
            slug = path.removeprefix("/api/storage/history/")
            if not valid_slug(slug):
                self.send_error(404)
                return
            try:
                daily = self.storage.history.daily(slug, datetime.now(timezone.utc))
            except (OSError, sqlite3.Error):
                self.send_error(503)
                return
            body = self.encode_json({"daily": daily})
            kind = "application/json"
        elif self.path in ASSETS:
            filename, kind = ASSETS[self.path]
            body = (ROOT / filename).read_bytes()
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'self'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    @staticmethod
    def encode_json(payload):
        return json.dumps(payload).encode()


if __name__ == "__main__":
    stop = Event()
    collectors = [
        Thread(target=monitor.run, args=(stop,), daemon=True)
        for monitor in (Handler.storage, Handler.bandwidth, Handler.performance)
    ]
    with ThreadingHTTPServer(("0.0.0.0", 8099), Handler) as server:
        for collector in collectors:
            collector.start()
        try:
            server.serve_forever()
        finally:
            stop.set()
            for collector in collectors:
                collector.join(12)

