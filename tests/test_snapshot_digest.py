import hashlib
import io
import tempfile
import unittest
from control_center.migration_upload import receive_upload

class SnapshotDigestTests(unittest.TestCase):
    def test_exact_snapshot(self):
        with tempfile.TemporaryDirectory() as work:
            raw=b"approved"
            result=receive_upload(io.BytesIO(raw),len(raw),"security",work,hashlib.sha256(raw).hexdigest())
            self.assertEqual(result.read_bytes(),raw)
    def test_changed_snapshot(self):
        with tempfile.TemporaryDirectory() as work:
            raw=b"changed"
            with self.assertRaises(ValueError):
                receive_upload(io.BytesIO(raw),len(raw),"security",work,hashlib.sha256(b"approved").hexdigest())
