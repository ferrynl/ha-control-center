import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from control_center.migrate_history import migrate

class MigrationEvidenceTests(unittest.TestCase):
    def test_exact_traffic_totals_and_sizes(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            source=root/"source.sqlite3"
            with closing(sqlite3.connect(source)) as db, db:
                db.execute("CREATE TABLE traffic (hour TEXT,kind TEXT,source TEXT,label TEXT,rx INTEGER,tx INTEGER)")
                db.executemany("INSERT INTO traffic VALUES (?,?,?,?,?,?)",[
                    ("2026-12-01T01","app","a","A",123,456),
                    ("2026-12-01T02","app","a","A",10,20)])
            original=source.read_bytes()
            report=migrate(root/"result.sqlite3",bandwidth=source)
            self.assertTrue(report["traffic_verified"])
            self.assertEqual(report["traffic_rx_bytes"],133)
            self.assertEqual(report["traffic_tx_bytes"],476)
            self.assertEqual(report["source_bytes"],len(original))
            self.assertEqual(report["imported_bytes"],(root/"result.sqlite3").stat().st_size)
            self.assertEqual(source.read_bytes(),original)
