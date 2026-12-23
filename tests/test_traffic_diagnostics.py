from datetime import datetime
import http.client
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from control_center.native_traffic import NativeTrafficHistory
from control_center.router_monitor import sample
from control_center.server import Handler
from control_center.traffic_diagnostics import coverage, diagnostics


class TrafficDiagnosticsTests(unittest.TestCase):
    def test_persistence_freshness_and_missing_are_distinct_and_read_only(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "history.sqlite"
            now = datetime(2026, 12, 22, 12, 20)
            with sqlite3.connect(path) as db:
                NativeTrafficHistory(path, "app").prepare(db)
                db.executemany("INSERT INTO bandwidth_traffic VALUES (?,?,?,?,?,?)", [
                    ("2026-12-21T23", "app", "private-app", "private label", 1, 2),
                    ("2026-12-22T09", "app", "private-app", "private label", 1, 2),
                    ("2026-12-22T09", "app", "second-app", "second label", 3, 4),
                    ("2026-12-22T12", "peer", "192.168.1.1", "private device", 1, 2),
                ])
            original = path.read_bytes()
            entries = diagnostics([
                ("Apps", path, "app", False), ("IP", path, "peer", False),
                ("Archive", path, "app", True), ("Missing", path.parent / "missing", "app", False),
                ("Empty", path, "host", False),
            ], now)["entries"]
            self.assertEqual([x["status"] for x in entries], ["stale", "recent", "archived", "missing", "empty"])
            self.assertEqual((entries[0]["rows_today"], entries[0]["hours_today"]), (2, 1))
            self.assertIsNone(entries[3]["rows_today"])
            self.assertEqual(entries[4]["rows_today"], 0)
            self.assertNotIn("private-app", str(entries))
            self.assertNotIn("192.168.1.1", str(entries))
            self.assertNotIn(str(path), str(entries))
            self.assertEqual(path.read_bytes(), original)
            self.assertFalse((path.parent / "missing").exists())

    def test_corrupt_storage_is_not_reported_as_empty(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "broken.sqlite"
            path.write_bytes(b"not a database")
            result = coverage(path, "app", datetime.now())
            self.assertEqual(result["status"], "read_error")
            self.assertIsNone(result["rows_today"])

    def test_wan_storage_failure_is_distinct_from_connection_failure(self):
        class Client:
            device = "private-device"
            uptime = 10

            def reading(self):
                return ("generation", "openwrt", "private-source", "WAN", 120, 55)

        class History:
            def record(self, *args):
                raise sqlite3.OperationalError("private path")

        result = sample(Client(), History())
        self.assertEqual(result["status"], "reported")
        self.assertEqual(result["persistence"], "storage_error")
        self.assertEqual(result["rx"], 120)
        self.assertNotIn("private", str(result))

    def test_source_response_and_diagnostics_are_ingress_only(self):
        class LocalHandler(Handler):
            def setup(self):
                super().setup()
                self.client_address = ("172.30.32.2", self.client_address[1])

        for handler, expected in ((Handler, 403), (LocalHandler, 200)):
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                with patch("control_center.server.source_ingress", side_effect=ValueError("private string")):
                    connection.request("GET", "/api/bandwidth/source")
                    response = connection.getresponse()
                    self.assertEqual(response.status, expected)
                    raw = response.read()
                    if expected == 200:
                        self.assertEqual(json.loads(raw), {"status": "unavailable",
                            "reason": "legacy_ingress_unavailable", "path": None})
                with patch("control_center.server.traffic_diagnostics", return_value={"entries": []}):
                    connection.request("GET", "/api/bandwidth/diagnostics.json")
                    response = connection.getresponse()
                    self.assertEqual(response.status, expected)
                    if expected == 200:
                        self.assertIn("attachment", response.getheader("Content-Disposition"))
                    response.read()
            finally:
                connection.close()
                server.shutdown()
                server.server_close()
                thread.join(3)
