import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from control_center.destination_migration import copy_destinations

class DestinationsTest(unittest.TestCase):
    def test_exact_rows_and_no_secondary_index(self):
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"source.db"
            rows=[("app","2026-12-01","1.2.3.4",6,443,"example.org","dns",123,456),
                  ("app","2026-12-02","1.2.3.4",6,443,"example.org","dns",10,20)]
            with closing(sqlite3.connect(path)) as db,db:
                db.execute("CREATE TABLE app_destinations(app TEXT,day TEXT,ip TEXT,protocol INTEGER,port INTEGER,domain TEXT,evidence TEXT,rx INTEGER,tx INTEGER)")
                db.executemany("INSERT INTO app_destinations VALUES (?,?,?,?,?,?,?,?,?)",rows)
            original=path.read_bytes()
            with closing(sqlite3.connect(":memory:")) as target:
                report=copy_destinations(path,target)
                self.assertEqual(report,{"rows":2,"rx_bytes":133,"tx_bytes":476,"verified":True})
                self.assertEqual(target.execute("SELECT * FROM bandwidth_destinations ORDER BY day").fetchall(),rows)
                self.assertEqual(len(target.execute("PRAGMA index_list(bandwidth_destinations)").fetchall()),1)
            self.assertEqual(path.read_bytes(),original)
