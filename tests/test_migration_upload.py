import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from control_center.migration_upload import preview_upload, LIMITS

class UploadTests(unittest.TestCase):
    def test_preview_and_cleanup(self):
        raw=json.dumps({"schema_version":3,"history":[{"sampled_at":1797148800,"cpu":5}]}).encode()
        with TemporaryDirectory() as d:
            result=preview_upload(io.BytesIO(raw),len(raw),"security",d)
            self.assertEqual(result["performance_rows"],1)
            self.assertEqual(list(Path(d).iterdir()),[])
    def test_rejects_bad_source_and_size(self):
        with TemporaryDirectory() as d:
            for source,length in (("../x",1),("security",0),("security",LIMITS["security"]+1)):
                with self.assertRaises(ValueError):
                    preview_upload(io.BytesIO(b"x"),length,source,d)
    def test_incomplete_upload_cleanup(self):
        with TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                preview_upload(io.BytesIO(b"x"),2,"security",d)
            self.assertEqual(list(Path(d).iterdir()),[])
