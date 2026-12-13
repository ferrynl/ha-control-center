import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from control_center.health_migration import copy_health,pack,unpack

class HealthMigrationTests(unittest.TestCase):
    def test_text_and_compressed_preserved(self):
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"source.db"
            raw=json.dumps({"timestamp":123,"sample":"x"*4000}).encode()
            with closing(sqlite3.connect(path)) as db,db:
                for table in ("router_health","modem_health"):
                    db.execute("CREATE TABLE "+table+" (timestamp INTEGER PRIMARY KEY,payload TEXT NOT NULL)")
                    db.execute("INSERT INTO "+table+" VALUES (?,?)",(123,raw.decode() if table=="router_health" else pack(raw)))
            original=path.read_bytes()
            with closing(sqlite3.connect(":memory:")) as target:
                report=copy_health(path,target)
                for table in report:
                    self.assertTrue(report[table]["verified"])
                    self.assertEqual(report[table]["rows"],1)
                    self.assertLess(report[table]["stored_payload_bytes"],len(raw))
                    value=target.execute("SELECT payload FROM bandwidth_"+table).fetchone()[0]
                    self.assertEqual(unpack(value,98304),raw)
            self.assertEqual(path.read_bytes(),original)

    def test_invalid_compressed_payload(self):
        with self.assertRaises(ValueError):
            unpack(b"HBZ1invalid",32768)
    def test_oversized_payload(self):
        with self.assertRaises(ValueError):
            unpack(pack(b"x"*40000),32768)
