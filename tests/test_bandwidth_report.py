from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3
import tempfile
import unittest

from control_center.bandwidth_report import report
from control_center.migrate_history import FORMAT_VERSION


class BandwidthReportTests(unittest.TestCase):
    def test_calendar_report_and_destination_ownership(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "import.sqlite3"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute(f"PRAGMA user_version = {FORMAT_VERSION}")
                db.execute("CREATE TABLE bandwidth_traffic(hour, kind, source, label, rx, tx)")
                db.executemany("INSERT INTO bandwidth_traffic VALUES (?, ?, ?, ?, ?, ?)", [
                    ("2026-12-13T23", "host", "eth0", "Server", 999, 999),
                    ("2026-12-14T00", "host", "eth0", "Server", 0, 20),
                    ("2026-12-14T05", "host", "eth0", "Server", 6, 8),
                    ("2026-12-14T05", "openwrt", "wan", "Router", 100, 90),
                    ("2026-12-14T05", "app", "example", "Example", 10, 5),
                ])
                db.execute("CREATE TABLE bandwidth_destinations(app, day, ip, protocol, port, domain, evidence, rx, tx)")
                db.executemany("INSERT INTO bandwidth_destinations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [
                    ("@host:eth0", "2026-12-14", "192.0.2.1", 6, 443, "host.test", "", 6, 20),
                    ("example", "2026-12-14", "8.8.8.8", 17, -1, "app.test", "", 99, 99),
                ])
                db.execute("CREATE TABLE bandwidth_ipinfo_cache(ip, asn, as_name, as_domain)")
                db.execute("INSERT INTO bandwidth_ipinfo_cache VALUES ('8.8.8.8', 'AS15169', 'Google LLC', 'google.com')")
            day = date(2026, 12, 14)
            daily = report(path, day, "day", "host", "eth0")
            self.assertEqual(daily["buckets"][0], {"bucket": "2026-12-14T00", "rx": 0, "tx": 20})
            self.assertEqual([row["domain"] for row in daily["destinations"]], ["host.test"])
            self.assertEqual(report(path, day, "week", "host")["buckets"],
                             [{"bucket": "2026-12-14", "rx": 6, "tx": 28}])
            comparison = report(path, day, "day", "compare")
            self.assertEqual(comparison["router_buckets"][0]["rx"], 100)
            self.assertEqual(comparison["modem_buckets"], [])
            missing_app = report(path, date(2026, 12, 20), "day", "app")
            self.assertEqual(missing_app["last"], "2026-12-14T05")
            self.assertEqual(missing_app["rows"], [])
            self.assertIsNone(report(path, day, "day", "device")["last"])
            self.assertIsNone(report(path, day, "day", "app", "different")["last"])
            app = report(path, day, "day", "app", "example")
            self.assertEqual(app["destinations"][0]["port"], -1)
            self.assertEqual(app["destinations"][0]["ipinfo"]["asn"], "AS15169")
            self.assertEqual(report(path, day, "day", "app", "example", page=2)["destinations"], [])

    def test_coverage_dates_exclude_future_and_do_not_claim_day_completeness(self):
        from datetime import date
        from control_center.bandwidth_report import calendar_coverage
        result = calendar_coverage(date(2026, 12, 19), date(2026, 12, 26),
                                   ["2026-12-19", "2026-12-21"], today=date(2026, 12, 22))
        self.assertEqual(result["elapsed_days"], 4)
        self.assertEqual(result["observed_days"], 2)
        self.assertEqual(result["missing_dates"], ["2026-12-20", "2026-12-22"])
        self.assertIn("not complete hourly coverage", result["scope"])

    def test_combined_periods_show_actual_gap_dates_including_year_view(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "old.sqlite3"
            native = Path(work) / "new.sqlite3"
            from control_center.native_traffic import NativeTrafficHistory
            for source, rows in [(path, [("2026-12-17T00", "host", "eth0", "Server", 0, 0)]),
                                 (native, [("2026-12-22T01", "host", "eth0", "Server", 10, 5)])]:
                with closing(sqlite3.connect(source)) as db, db:
                    NativeTrafficHistory(source, "host").prepare(db)
                    db.executemany("INSERT INTO bandwidth_traffic VALUES (?,?,?,?,?,?)", rows)
            original = path.read_bytes()
            day = date(2026, 12, 22)
            overlays = [(native, "host")]
            for period in ("month", "year"):
                result = report(path, day, period, "host", overlays=overlays)
                coverage = result["date_coverage"]
                self.assertEqual(coverage["observed_days"], 2)
                self.assertIn("2026-12-19", coverage["missing_dates"])
                self.assertNotIn("2026-12-17", coverage["missing_dates"])
                self.assertNotIn("2026-12-22", coverage["missing_dates"])
                compare = report(path, day, period, "compare", overlays=overlays)
                self.assertEqual(compare["date_coverage_by_source"]["host"], coverage)
            self.assertEqual(report(path, day, "day", "host", overlays=overlays)["date_coverage"]["observed_days"], 1)
            self.assertEqual(path.read_bytes(), original)
