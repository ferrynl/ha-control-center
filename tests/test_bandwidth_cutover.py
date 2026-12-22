from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import http.client
import json
from http.server import ThreadingHTTPServer
from threading import Thread
import tempfile
import unittest
from unittest.mock import patch

from control_center.app_traffic import AppTraffic
from control_center.bandwidth_report import report
from control_center.ipinfo import IPInfo, public_ip
from control_center.native_traffic import NativeTrafficHistory
from control_center.wan_history import WanHistory
from control_center.server import Handler
from control_center.migration_store import MigrationStore


class CutoverTests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name)
        self.imported = self.root / "import.sqlite"
        self.native = self.root / "native.sqlite"
        self.day = date(2026, 12, 22)
        with closing(sqlite3.connect(self.imported)) as db, db:
            history = NativeTrafficHistory(self.imported, "app")
            history.prepare(db)
            db.executemany("INSERT INTO bandwidth_traffic VALUES (?,?,?,?,?,?)", [
                ("2026-12-01T00", "app", "addon_example", "Example", 50, 25),
                ("2026-12-21T23", "app", "addon_example", "Example", 90, 12),
                ("2026-12-22T00", "app", "addon_example", "Example", 10, 4),
                ("2026-12-22T00", "host", "eth0", "Server", 2, 1),
                ("2026-12-22T00", "openwrt", "wan", "Router", 100, 50),
                ("2026-12-21T23", "peer", "8.8.8.8", "Google", 8, 2),
            ])
            db.execute("CREATE TABLE bandwidth_ipinfo_cache(ip,asn,as_name,as_domain)")
            db.execute("INSERT INTO bandwidth_ipinfo_cache VALUES ('8.8.8.8','AS15169','Google','google.com')")

    def test_import_continuity_for_day_week_month_year_and_selected_app(self):
        history = NativeTrafficHistory(self.native, "app")
        with closing(sqlite3.connect(self.native)) as db, db:
            history.prepare(db)
            db.executemany("INSERT INTO bandwidth_traffic VALUES (?,?,?,?,?,?)", [
                ("2026-12-01T12", "app", "example", "Example", 999, 999),  # compacted day
                ("2026-12-22T00", "app", "example", "Example", 500, 500),  # overlap
                ("2026-12-22T01", "app", "example", "Example", 20, 6),
            ])
        original = self.imported.read_bytes()
        for period, expected in (("day", 30), ("week", 120), ("month", 170), ("year", 170)):
            data = report(self.imported, self.day, period, "app", "example",
                          overlays=[(self.native, "app")])
            self.assertTrue(data["combined"])
            self.assertEqual(sum(row["rx"] for row in data["buckets"]), expected)
            self.assertEqual(data["rows"][0]["source"], "example")
            self.assertEqual(data["first"], "2026-12-01T00")
        self.assertEqual(self.imported.read_bytes(), original)

    def test_host_never_uses_router_and_wan_continues_import(self):
        wan = WanHistory(self.root / "wan.sqlite")
        at = datetime(2026, 12, 22, 1).timestamp()
        wan.record(at, "wan", 100, 1000, 100)
        wan.record(at+30, "wan", 130, 1020, 110)
        host = report(self.imported, self.day, "day", "host", overlays=[(wan.path, "openwrt")])
        self.assertEqual(host["buckets"], [{"bucket": "2026-12-22T00", "rx": 2, "tx": 1}])
        router = report(self.imported, self.day, "day", "openwrt", overlays=[(wan.path, "openwrt")])
        self.assertEqual(sum(row["rx"] for row in router["buckets"]), 120)

    def test_server_recovers_backup_hour_from_local_ip_history_without_double_counting(self):
        peer = self.root / "peers.sqlite"
        host = self.root / "host.sqlite"
        for path, kind, rows in (
            (peer, "peer", [
                ("2026-12-22T00", "peer", "8.8.8.8", "IP", 100, 100),
                ("2026-12-22T05", "peer", "8.8.8.8", "Backup", 10, 2680000000),
                ("2026-12-22T05", "peer", "1.1.1.1", "IP", 20, 3),
                ("2026-12-22T12", "peer", "8.8.8.8", "IP", 600, 50),
                ("2026-12-22T13", "peer", "8.8.8.8", "IP", 100, 10),
            ]),
            (host, "host", [
                ("2026-12-22T12", "host", "eth0", "Server", 30, 2),
                ("2026-12-22T13", "host", "eth0", "Server", 120, 20),
            ]),
        ):
            with closing(sqlite3.connect(path)) as db, db:
                NativeTrafficHistory(path, kind).prepare(db)
                db.executemany("INSERT INTO bandwidth_traffic VALUES (?,?,?,?,?,?)", rows)
        overlays = [(host, "host"), (peer, "peer_host"), (peer, "peer")]
        originals = [p.read_bytes() for p in (self.imported, host, peer)]
        for period in ("day", "week", "month", "year"):
            result = report(self.imported, self.day, period, "host", overlays=overlays)
            self.assertEqual(result["status"], "reported")
            self.assertEqual(result["estimated_host_hours"], 2)
            self.assertEqual(sum(r["rx"] for r in result["buckets"]), 752)
            self.assertEqual(sum(r["tx"] for r in result["buckets"]), 2680000074)
            compare = report(self.imported, self.day, period, "compare", overlays=overlays)
            self.assertEqual(compare["buckets"], result["buckets"])
        self.assertEqual([p.read_bytes() for p in (self.imported, host, peer)], originals)
        filtered = report(self.imported, self.day, "day", "host", "observed-ip", overlays=overlays)
        self.assertEqual(sum(r["rx"] for r in filtered["buckets"]), 630)

    def test_ipinfo_cache_lookup_on_native_rows_and_safe_token_storage(self):
        lookup = IPInfo(self.root / "ipinfo.sqlite")
        data = {"rows": [{"source": "8.8.8.8"}, {"source": "1.1.1.1"}, {"source": "192.168.1.1"}]}
        lookup.decorate(data, self.imported, peer=True)
        self.assertEqual(data["rows"][0]["ipinfo"]["asn"], "AS15169")
        self.assertEqual(data["rows"][1]["lookup_ip"], "1.1.1.1")
        self.assertIsNone(data["rows"][2]["lookup_ip"])
        lookup.save_token("test123")
        with patch("control_center.ipinfo.fetch_ipinfo", return_value={"asn": "AS13335"}) as fetch:
            self.assertEqual(lookup.lookup("1.1.1.1", lookup.token(), self.imported)["asn"], "AS13335")
            self.assertEqual(lookup.lookup("1.1.1.1", lookup.token(), self.imported)["asn"], "AS13335")
            self.assertEqual(fetch.call_count, 1)
            with self.assertRaises(ValueError):
                lookup.lookup("192.168.1.1", lookup.token(), self.imported)
        self.assertIsNone(public_ip("127.0.0.1"))

    def test_docker_missing_does_not_store_supervisor_traffic(self):
        history = AppTraffic(self.native)
        with patch("control_center.app_traffic.snapshot", return_value=None):
            history.collect(None)
        self.assertEqual(history.collector["status"], "worker_missing")
        self.assertFalse(self.native.exists())

    def test_ingress_report_and_ipinfo_endpoints(self):
        root = self.root
        class LocalHandler(Handler):
            ipinfo = IPInfo(root / "local-ipinfo.sqlite")
            migration_store = MigrationStore(root)
            app_traffic = AppTraffic(root / "app.sqlite")
            device_traffic = NativeTrafficHistory(root / "device.sqlite", "device")
            wan_history = WanHistory(root / "wan.sqlite")

            def setup(self):
                super().setup()
                self.client_address = ("172.30.32.2", self.client_address[1])

        server = ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        try:
            with patch.dict("os.environ", {"CONTROL_CENTER_IMPORTED_HISTORY_PATH": str(self.imported)}):
                connection.request("GET", "/api/bandwidth/report?kind=peer&date=2026-12-21&mode=auto")
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                row = json.loads(response.read())["rows"][0]
                self.assertEqual(row["lookup_ip"], "8.8.8.8")
                self.assertEqual(row["ipinfo"]["asn"], "AS15169")

                connection.request("GET", "/api/ipinfo?ip=8.8.8.8")
                response = connection.getresponse()
                self.assertEqual(json.loads(response.read())["asn"], "AS15169")

                connection.request("POST", "/api/ipinfo/settings",
                                   body=json.dumps({"token": "testSecret123"}),
                                   headers={"Content-Type": "application/json", "X-CC-IPInfo": "save"})
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                self.assertNotIn(b"testSecret123", response.read())
                self.assertEqual(LocalHandler.ipinfo.token(), "testSecret123")

                connection.request("POST", "/api/ipinfo/settings",
                                   body=json.dumps({"token": "anotherToken"}),
                                   headers={"Content-Type": "application/json"})
                response = connection.getresponse()
                self.assertEqual(response.status, 400)
                response.read()
                self.assertEqual(LocalHandler.ipinfo.token(), "testSecret123")
        finally:
            connection.close()
            server.shutdown()
            server.server_close()
            thread.join(3)

    def test_upgrade_preserves_previous_app_history_without_mixing_counters(self):
        root = self.root
        previous = root / "app-traffic.sqlite3"
        new = root / "app-traffic-docker.sqlite3"
        with closing(sqlite3.connect(previous)) as db, db:
            NativeTrafficHistory(previous, "app").prepare(db)
            db.executemany("INSERT INTO bandwidth_traffic VALUES (?,?,?,?,?,?)", [
                ("2026-12-22T00", "app", "app_example", "Example", 999, 999),
                ("2026-12-23T00", "app", "addon_example", "Example", 600, 30),
                ("2026-12-23T01", "app", "example", "Example", 400, 20),
            ])
        original = previous.read_bytes()
        imported_original = self.imported.read_bytes()

        class UpgradeHandler(Handler):
            ipinfo = IPInfo(root / "ipinfo-upgrade.sqlite")
            migration_store = MigrationStore(root)
            previous_app_traffic = previous
            app_traffic = AppTraffic(new)

            def setup(self):
                super().setup()
                self.client_address = ("172.30.32.2", self.client_address[1])

        server = ThreadingHTTPServer(("127.0.0.1", 0), UpgradeHandler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        def get(period="day", mode="auto"):
            connection.request("GET", f"/api/bandwidth/report?kind=app&date=2026-12-23&period={period}&mode={mode}")
            response = connection.getresponse()
            self.assertEqual(response.status, 200)
            return json.loads(response.read())
        try:
            with patch.dict("os.environ", {"CONTROL_CENTER_IMPORTED_HISTORY_PATH": str(self.imported)}):
                # Before the new collector writes any delta, preserve the
                # pre-upgrade hours in the automatic report.
                first = get()
                self.assertTrue(first["combined"])
                self.assertEqual(first["app_history_sources"]["previous_app"]["rx"], 1000)
                self.assertEqual(sum(row["rx"] for row in first["buckets"]), 1000)
                self.assertEqual(first["collector"]["status"], "starting")
                self.assertFalse(new.exists())
                # The month includes both stores but excludes the overlapping
                # old app hour, even when its slug has a different prefix.
                month = get("month")
                self.assertTrue(month["combined"])
                self.assertEqual(month["app_history_sources"]["previous_app"]["rx"], 1000)
                self.assertEqual(sum(row["rx"] for row in month["buckets"]), 1150)
                with closing(sqlite3.connect(new)) as db, db:
                    NativeTrafficHistory(new, "app").prepare(db)
                    db.executemany("INSERT INTO bandwidth_traffic VALUES (?,?,?,?,?,?)", [
                        ("2026-12-23T00", "app", "example", "Example", 777, 7),
                        ("2026-12-23T00", "app", "other", "Other app", 30, 3),
                        ("2026-12-23T12", "app", "example", "Example", 20, 2),
                    ])
                current = get()
                self.assertFalse(current.get("unverified", False))
                self.assertEqual(sum(row["rx"] for row in current["buckets"]), 1050)
                self.assertEqual(current["app_history_sources"]["previous_app"]["rx"], 1000)
                self.assertEqual(current["app_history_sources"]["native"]["rx"], 50)
                self.assertEqual({row["source"]: row["rx"] for row in current["rows"]},
                                 {"example": 1020, "other": 30})
                for period in ("week", "month", "year"):
                    self.assertEqual(sum(row["rx"] for row in get(period)["buckets"]),
                                     1150 if period == "week" else 1200)
                self.assertEqual(sum(row["rx"] for row in get(mode="unverified")["buckets"]), 1000)
            self.assertEqual(previous.read_bytes(), original)
            self.assertEqual(self.imported.read_bytes(), imported_original)
        finally:
            connection.close()
            server.shutdown()
            server.server_close()
            thread.join(3)

    def test_interface_reset_does_not_discard_other_interface(self):
        history = AppTraffic(self.native)
        at = datetime(2026, 12, 22, 1, tzinfo=timezone.utc)
        identities = {"example:eth0": "generation0", "example:eth1": "generation1"}
        history.record(at, [("example", "Example", 100, 20, "example:eth0"),
                            ("example", "Example", 200, 30, "example:eth1")], generations=identities)
        history.record(at+timedelta(seconds=30), [("example", "Example", 110, 22, "example:eth0"),
                           ("example", "Example", 1, 1, "example:eth1")], generations=identities)
        self.assertEqual(history.report(at.date(), "day")["rows"][0]["rx"], 10)


if __name__ == "__main__":
    unittest.main()
