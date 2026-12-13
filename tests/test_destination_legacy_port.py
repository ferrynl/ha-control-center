import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from control_center.destination_migration import copy_destinations

class DestinationLegacyPortTests(unittest.TestCase):
    def run_copy(self, port, rx=10, protocol=1):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "source.sqlite3"
            with closing(sqlite3.connect(path)) as source, source:
                source.execute("CREATE TABLE app_destinations (app,day,ip,protocol,port,domain,evidence,rx,tx)")
                source.execute("INSERT INTO app_destinations VALUES (?,?,?,?,?,?,?,?,?)", ("app","2026-12-01","192.0.2.1",protocol,port,"","ip",rx,20))
            with closing(sqlite3.connect(":memory:")) as target:
                report = copy_destinations(path, target)
                self.assertEqual(target.execute("SELECT port,rx,tx FROM bandwidth_destinations").fetchone(), (port,rx,20))
                return report

    def test_unknown_port_preserved(self):
        self.assertEqual(self.run_copy(-1)["rx_bytes"], 10)
        self.assertEqual(self.run_copy(-1, protocol=6)["rows"], 1)

    def test_invalid_values_rejected(self):
        for port, rx, protocol in [(-2,10,1),(65536,10,1),(-1,-1,1),(-1,10,256)]:
            with self.subTest(port=port, rx=rx, protocol=protocol):
                with self.assertRaisesRegex(ValueError, "Invalid destination counters"):
                    self.run_copy(port,rx,protocol)
