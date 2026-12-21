from datetime import date
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from control_center.app_database_worker import collect
from control_center.database_history import DatabaseHistory


class AppDatabaseWorkerTests(unittest.TestCase):
    def test_postgres_growth_survives_reopen(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            cluster = root / "app_postgres" / "data"
            for name in ("base/1", "global", "pg_wal", "pg_tblspc"):
                (cluster / name).mkdir(parents=True)
            (cluster / "PG_VERSION").write_bytes(b"15\n")
            relation = cluster / "base/1/100"
            relation.write_bytes(b"12345")
            (cluster / "global/200").write_bytes(b"678")
            (cluster / "pg_wal/001").write_bytes(b"excluded")
            (cluster / "pg_tblspc/external").symlink_to(root, target_is_directory=True)
            history_path = root / "history.sqlite"
            first = collect(root)["apps"]
            self.assertEqual(first, [{"slug": "app_postgres", "database_bytes": 8, "database_scope": "postgresql"}])
            DatabaseHistory(history_path).record(first, date(2026, 12, 19))
            relation.write_bytes(b"1234567")
            DatabaseHistory(history_path).record(collect(root)["apps"], date(2026, 12, 20))
            report = DatabaseHistory(history_path).read("app_postgres", date(2026, 12, 20))
            self.assertEqual(report["growth"]["1"], 2)

    def test_legacy_history_is_preserved_and_scopes_are_not_compared(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "legacy.sqlite"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE database_daily (slug TEXT, day TEXT, bytes INTEGER, PRIMARY KEY(slug,day))")
                db.execute("INSERT INTO database_daily VALUES ('app_postgres', '2026-12-19', 12)")
            history = DatabaseHistory(path)
            today = date(2026, 12, 20)
            self.assertEqual(history.read("app_postgres", today)["daily"][0]["database_scope"], "legacy")
            history.record([{
                "slug": "app_postgres", "database_bytes": 17, "database_scope": "postgresql",
            }], today)
            report = history.read("app_postgres", today)
            self.assertEqual([row["database_bytes"] for row in report["daily"]], [12, 17])
            self.assertIsNone(report["growth"]["1"])

    def test_sqlite_sidecars_dedupe_and_links_are_unavailable(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "app_sqlite"
            app.mkdir()
            (app / "db.sqlite").write_bytes(b"12345")
            (app / "db.sqlite-wal").write_bytes(b"67")
            os.link(app / "db.sqlite", app / "copy.db")
            self.assertEqual(collect(root)["apps"], [{"slug": "app_sqlite", "database_bytes": 7, "database_scope": "sqlite_candidates"}])
            (app / "bad.db").symlink_to(app / "db.sqlite")
            self.assertEqual(collect(root)["apps"], [{"slug": "app_sqlite", "database_bytes": None}])
