import io
import json
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from control_center.migration_store import MigrationStore

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=MigrationStore(self.tmp.name)
        self.raw=json.dumps({"schema_version":3,"history":[{"sampled_at":1797148800,"cpu":5}]}).encode()

    def upload(self):
        return self.store.import_upload(io.BytesIO(self.raw),len(self.raw),"security")

    def test_import_survives_restart_and_rollback(self):
        self.assertEqual(self.upload()["performance_rows"],1)
        self.assertEqual(MigrationStore(self.tmp.name).read()["performance"][0]["cpu"],5)
        original=self.store.path("security").read_bytes()
        self.store.toggle("security")
        self.assertEqual(self.store.read()["status"],"not_configured")
        self.assertTrue(self.store.status()["security"]["archived"])
        self.store.toggle("security",restore=True)
        self.assertEqual(self.store.path("security").read_bytes(),original)

    def test_no_overwrite_active_or_archived(self):
        self.upload()
        with self.assertRaises(FileExistsError): self.upload()
        self.store.toggle("security")
        with self.assertRaises(FileExistsError): self.upload()

    def test_invalid_upload_leaves_no_database(self):
        with self.assertRaises(ValueError):
            self.store.import_upload(io.BytesIO(b"{}"),2,"security")
        self.assertEqual(list(Path(self.tmp.name).iterdir()),[])

    def test_two_sources_coexist(self):
        self.upload()
        path=Path(self.tmp.name)/"legacy"
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE traffic (hour TEXT,kind TEXT,source TEXT,label TEXT,rx INTEGER,tx INTEGER)")
            db.execute("INSERT INTO traffic VALUES ('2026-12-01T10','host','eth0','Host',10,20)")
        raw=path.read_bytes()
        self.store.import_upload(io.BytesIO(raw),len(raw),"bandwidth")
        self.assertEqual(len(self.store.read()["bandwidth"]),1)
        self.assertEqual(len(self.store.read()["performance"]),1)
        self.store.toggle("bandwidth")
        self.assertEqual(len(self.store.read()["performance"]),1)

    def test_local_preview_reuses_validated_database(self):
        result = self.store.preview_local(io.BytesIO(self.raw), len(self.raw), "security")
        candidate = self.store._candidate("security")
        self.assertTrue(candidate.exists())
        original = candidate.read_bytes()
        from unittest.mock import patch
        with patch("control_center.migration_store.receive_upload", side_effect=AssertionError("unexpected second copy")):
            imported = self.store.import_local(io.BytesIO(self.raw), len(self.raw), "security", result["snapshot_sha256"])
        self.assertEqual(imported["performance_rows"], 1)
        self.assertEqual(self.store.path("security").read_bytes(), original)
        self.assertFalse(candidate.exists())

    def test_local_preview_rejects_changed_snapshot(self):
        result = self.store.preview_local(io.BytesIO(self.raw), len(self.raw), "security")
        changed = self.raw + b" "
        with self.assertRaisesRegex(ValueError, "Snapshot changed"):
            self.store.import_local(io.BytesIO(changed), len(changed), "security", result["snapshot_sha256"])
        self.assertFalse(self.store.path("security").exists())
