from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from control_center.migrate_history import migrate
from control_center.imported_history import read_import


class HistoryMigrationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.bandwidth = self.root / "bandwidth.sqlite3"
        self.security = self.root / "security.json"
        self.output = self.root / "history.sqlite3"
        self.hour = "2026-10-25T02"

    def bandwidth_backup(self, received=0):
        with closing(sqlite3.connect(self.bandwidth)) as db, db:
            db.execute("""
                CREATE TABLE traffic (
                    hour TEXT, kind TEXT, source TEXT, label TEXT,
                    rx INTEGER NOT NULL, tx INTEGER NOT NULL,
                    PRIMARY KEY (hour, kind, source)
                ) WITHOUT ROWID
            """)
            db.execute("INSERT INTO traffic VALUES (?, 'host', 'eth0', 'Host', ?, 10)", (self.hour, received))
            db.execute("CREATE TABLE configuration (password TEXT)")
            db.execute("INSERT INTO configuration VALUES ('private')")

    def security_export(self, samples):
        self.security.write_text(
            json.dumps({"schema_version": 3, "history": samples, "token": "private"}),
            encoding="utf-8",
        )

    def test_imports_supported_rows_without_modifying_sources(self):
        self.bandwidth_backup()
        self.security_export([{"sampled_at": 1797148800, "cpu": 0, "ram": None, "swap": 3}])
        originals = [path.read_bytes() for path in (self.bandwidth, self.security)]
        result = migrate(self.output, self.bandwidth, self.security)
        self.assertEqual(result, {
            "format_version": 1,
            "bandwidth_rows": 1,
            "performance_rows": 1,
            "traffic_verified": True,
            "traffic_rx_bytes": 0,
            "traffic_tx_bytes": 10,
            "source_bytes": sum(len(raw) for raw in originals),
            "imported_bytes": self.output.stat().st_size,
            "scope": "Traffic and performance only; other source tables are not imported.",
            "bandwidth_coverage": {
                "imported_tables": {"traffic": 1},
                "unsupported_table_count": 1,
                "unsupported_tables": ["configuration"],
            },
        })
        self.assertEqual([path.read_bytes() for path in (self.bandwidth, self.security)], originals)
        imported = read_import(self.output)
        self.assertEqual(imported["status"], "reported")
        self.assertEqual(imported["bandwidth"][0]["hour"], self.hour)
        self.assertEqual(imported["performance"][0]["cpu"], 0)
        self.assertIsNone(imported["performance"][0]["ram"])
        with closing(sqlite3.connect(self.output)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (1,))
            self.assertEqual(db.execute("SELECT hour, rx, tx FROM bandwidth_traffic").fetchone(), (self.hour, 0, 10))
            self.assertEqual(db.execute("SELECT cpu, ram, swap FROM security_performance").fetchone(), (0, None, 3))
            self.assertEqual(
                db.execute("SELECT name FROM sqlite_schema WHERE type = 'table' ORDER BY name").fetchall(),
                [("bandwidth_traffic",), ("security_performance",)],
            )

    def test_bad_second_source_rolls_back_first_source(self):
        self.bandwidth_backup()
        self.security_export([{"sampled_at": 1797148800, "cpu": 102}])
        with self.assertRaises(ValueError):
            migrate(self.output, self.bandwidth, self.security)
        self.assertFalse(self.output.exists())

    def test_duplicate_performance_measurements_are_counted_once(self):
        sample = {"sampled_at": 1797148800, "cpu": 35}
        self.security_export([sample, sample])
        self.assertEqual(migrate(self.output, security=self.security)["performance_rows"], 1)

    def test_conflicting_duplicates_are_rejected(self):
        sample = {"sampled_at": 1797148800, "cpu": 35}
        self.security_export([sample, {**sample, "cpu": 36}])
        with self.assertRaises(ValueError):
            migrate(self.output, security=self.security)
        self.assertFalse(self.output.exists())

    def test_negative_byte_count_is_rejected(self):
        self.bandwidth_backup(received=-1)
        with self.assertRaises(ValueError):
            migrate(self.output, bandwidth=self.bandwidth)
        self.assertFalse(self.output.exists())

    def test_sqlite_sidecar_is_rejected(self):
        self.bandwidth_backup()
        self.bandwidth.with_name(self.bandwidth.name + "-wal").touch()
        with self.assertRaisesRegex(ValueError, "standalone"):
            migrate(self.output, bandwidth=self.bandwidth)

    def test_unavailable_or_mismatched_import_does_not_create_a_database(self):
        self.assertEqual(read_import(None)["status"], "not_configured")
        self.assertEqual(read_import(self.output)["status"], "unavailable")
        self.assertFalse(self.output.exists())
        with closing(sqlite3.connect(self.output)):
            pass
        self.assertEqual(read_import(self.output)["status"], "unsupported_version")

    def test_existing_destination_is_unchanged(self):
        self.output.write_bytes(b"existing history")
        self.security_export([])
        with self.assertRaises(FileExistsError):
            migrate(self.output, security=self.security)
        self.assertEqual(self.output.read_bytes(), b"existing history")
