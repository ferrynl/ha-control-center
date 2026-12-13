import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from control_center.migrate_history import preview

class PreviewTests(unittest.TestCase):
    def test_preview_counts_and_preserves_input(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            source=root/"security.json"
            original=json.dumps({"schema_version":3,"history":[{"sampled_at":1797148800,"cpu":5}]}).encode()
            source.write_bytes(original)
            self.assertEqual(preview(root,security=source)["performance_rows"],1)
            self.assertEqual(source.read_bytes(),original)
            self.assertEqual(list(root.iterdir()),[source])
    def test_invalid_preview_leaves_no_files(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            source=root/"security.json"
            source.write_text('{"schema_version":3,"history":[{"sampled_at":1,"cpu":101}]}')
            with self.assertRaises(ValueError):
                preview(root,security=source)
            self.assertEqual(list(root.iterdir()),[source])
