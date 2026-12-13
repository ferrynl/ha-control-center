import tempfile
import unittest
from pathlib import Path
from control_center.local_migration import open_source, availability

class LocalMigrationTests(unittest.TestCase):
    def test_fixed_source_and_stream(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            (root/"bandwidth.sqlite3").write_bytes(b"sample")
            with open_source("bandwidth",root) as (stream,size):
                self.assertEqual(size,6)
                self.assertEqual(stream.read(),b"sample")
            self.assertEqual(availability(root)["security"]["status"],"unavailable")
            with self.assertRaises(ValueError):
                with open_source("../other",root):
                    pass
    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            (root/"secret").write_bytes(b"secret")
            (root/"security.json").symlink_to(root/"secret")
            self.assertEqual(availability(root)["security"]["status"],"unavailable")

    def test_local_settings_bounds(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            (root/"bandwidth-settings.json").write_bytes(b'{"track_peers":true}')
            with open_source("bandwidth-settings",root) as (stream,size):
                self.assertEqual(stream.read(),b'{"track_peers":true}')
            (root/"security-settings.json").write_bytes(b"x"*65537)
            self.assertEqual(availability(root)["security-settings"]["status"],"unavailable")
