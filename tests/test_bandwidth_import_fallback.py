from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from control_center.bandwidth_report import report
from control_center.migrate_history import FORMAT_VERSION
from control_center.native_traffic import NativeTrafficHistory


class InvalidImportFallbackTests(unittest.TestCase):
    def test_bad_import_never_hides_valid_native_history_or_modifies_backup(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            native = root / "native.sqlite"
            with closing(sqlite3.connect(native)) as db, db:
                NativeTrafficHistory(native, "host").prepare(db)
                db.execute("INSERT INTO bandwidth_traffic VALUES (?,?,?,?,?,?)",
                           ("2026-12-22T05", "host", "host", "Server", 31, 200))
            native_original = native.read_bytes()
            for variant in ("invalid_version", "corrupt", "missing_table"):
                with self.subTest(variant=variant):
                    imported = root / (variant + ".sqlite")
                    if variant == "corrupt":
                        imported.write_bytes(b"not an sqlite database")
                    else:
                        with closing(sqlite3.connect(imported)) as db, db:
                            db.execute("CREATE TABLE unrelated(a)")
                            if variant == "missing_table":
                                db.execute("PRAGMA user_version=" + str(FORMAT_VERSION))
                    original = imported.read_bytes()
                    for period in ("day", "week", "month", "year"):
                        data = report(imported, date(2026, 12, 22), period, "host",
                                      overlays=[(native, "host")])
                        self.assertTrue(data["import_error"])
                        self.assertTrue(data["combined"])
                        self.assertFalse(data["import_available"])
                        self.assertEqual(sum(r["rx"] for r in data["buckets"]), 31)
                        self.assertEqual(sum(r["tx"] for r in data["buckets"]), 200)
                    manual = report(imported, date(2026, 12, 22), "day", "host")
                    self.assertTrue(manual["import_error"])
                    self.assertEqual(manual["buckets"], [])
                    self.assertEqual(imported.read_bytes(), original)
            self.assertEqual(native.read_bytes(), native_original)

    def test_no_native_sources_is_explicit_unavailable_without_recursion(self):
        with TemporaryDirectory() as work:
            imported = Path(work) / "broken.sqlite"
            imported.write_bytes(b"bad")
            data = report(imported, date(2026, 12, 22), "day", "host", overlays=[])
            self.assertEqual(data["status"], "unavailable")
            self.assertEqual(data["import_error"], "read_error")
            self.assertEqual(data["buckets"], [])
