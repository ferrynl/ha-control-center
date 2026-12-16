import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from control_center.migrate_history import migrate
from control_center.imported_history import read_import

class SecurityMigrationIntegration(unittest.TestCase):
    def test_scoped_verified_history(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            path=root/"security.json"
            row={"sampled_at":123,"build":{"version":"1","sha":None},"checks":{"non_root":"ok"},"cve":{"status":"unavailable"},"apps":{"reported":1},"inventory_status":"available","secret":"excluded"}
            path.write_text(json.dumps({"schema_version":3,"history":[{"sampled_at":123,"cpu":5,"ram":10,"swap":0}],"security_history":[row]}))
            before=path.read_bytes()
            output=root/"result.db"
            result=migrate(output,security=path)
            self.assertEqual(result["security_history"],{"rows":1,"verified":True})
            with closing(sqlite3.connect(output)) as target:
                payload=json.loads(target.execute("SELECT payload FROM security_observations").fetchone()[0])
                self.assertNotIn("secret",payload)
                self.assertEqual(payload["checks"],{"non_root":"ok"})
                self.assertEqual(target.execute("SELECT cpu,ram,swap FROM security_performance").fetchone(),(5,10,0))
            observed = read_import(output)["security_observations"]
            self.assertEqual(observed, [{"sampled_at": 123, **payload}])
            self.assertEqual(path.read_bytes(),before)
    def test_invalid_security_history_does_not_publish(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            source=root/"security.json"
            source.write_text(json.dumps({"schema_version":3,"history":[],"security_history":[{"sampled_at":1}]}))
            with self.assertRaises(ValueError):
                migrate(root/"result.db",security=source)
            self.assertFalse((root/"result.db").exists())
