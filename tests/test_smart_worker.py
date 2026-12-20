import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from control_center.evidence_io import read_evidence
from control_center.smart_snapshot import read_snapshot
from control_center.smart_worker import collect

STAMP = 1797148800


def completed(payload, code=0):
    return SimpleNamespace(stdout=json.dumps(payload).encode(), returncode=code)


class SmartWorkerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.binary = self.root / "smartctl"
        self.binary.touch()
        self.binary.chmod(0o755)
        self.snapshot = self.root / "snapshot.json"

    def snapshot_with(self, state, devices, stamp=STAMP):
        self.snapshot.write_text(json.dumps({
            "schema": 1, "sampled_at": stamp, "diagnostics": state, "devices": devices,
        }), encoding="utf-8")

    def test_fixed_read_only_command_and_filtering(self):
        for name in ("sda", "nvme1n1", "loop0", "sda1"):
            (self.root / name).mkdir()

        def run(args, **options):
            self.assertEqual(args[:3], [str(self.binary), "-a", "-j"])
            self.assertEqual(options["timeout"], 5)
            if args[3].endswith("nvme1n1"):
                return completed({"serial_number": "private", "smart_status": {"passed": False},
                    "nvme_smart_health_information_log": {"temperature": 44, "percentage_used": 0}})
            self.assertTrue(args[3].endswith("sda"))
            return completed({"smart_status": {"passed": True},
                "ata_smart_attributes": {"table": [{"id": 5, "raw": {"value": 2}}]}})

        state, rows = collect(run, self.root, self.binary)
        self.snapshot_with(state, rows)
        report = read_snapshot(self.snapshot, now=STAMP + 25)
        self.assertEqual(report["reason"], "reported")
        self.assertEqual(report["device_count"], 2)
        nvme, ata = report["devices"]
        self.assertFalse(nvme["passed"])
        self.assertEqual(nvme["wear_percent"], 0)
        self.assertEqual(ata["reallocated_sectors"], 2)
        self.assertNotIn("private", self.snapshot.read_text(encoding="utf-8"))

    def test_worker_distinguishes_permission_timeout_and_invalid_output(self):
        (self.root / "sda").mkdir()

        def denied(args, **options):
            return completed({"smartctl": {"messages": [{"string": "Permission denied; private"}]}}, 2)

        def expired(args, **options):
            raise subprocess.TimeoutExpired(args, 5)

        def invalid(args, **options):
            return SimpleNamespace(stdout=b"not json", returncode=0)

        for run, reason in ((denied, "permission_denied"), (expired, "timeout"), (invalid, "invalid_output")):
            with self.subTest(reason=reason):
                state, rows = collect(run, self.root, self.binary)
                self.assertEqual(state["reason"], reason)
                self.assertEqual(rows, [])
                self.assertNotIn("private", json.dumps(state))

    def test_missing_binary_and_no_devices(self):
        self.assertEqual(collect(sys_block=self.root, binary=self.root / "missing")[0]["reason"], "binary_missing")
        self.assertEqual(collect(sys_block=self.root, binary=self.binary)[0]["reason"], "no_devices")

    def test_freshness_and_disabled_worker(self):
        self.assertEqual(read_snapshot(None)["reason"], "disabled")
        self.assertEqual(read_snapshot(self.snapshot)["reason"], "worker_missing")
        self.snapshot_with({"reason": "reported"}, [{"device": "sda", "passed": True}])
        self.assertEqual(read_snapshot(self.snapshot, now=STAMP + 901)["reason"], "stale")
        self.assertEqual(read_snapshot(self.snapshot, now=STAMP - 1)["devices"], [])

    def test_managed_snapshot_requires_trusted_regular_file(self):
        directory = self.root / "managed"
        directory.mkdir(mode=0o755)
        with patch("control_center.smart_snapshot.read_evidence", wraps=read_evidence) as read:
            self.assertEqual(read_snapshot(None, managed_directory=directory)["reason"],
                             "disabled" if os.getuid() == 0 else "permission_denied")
            read.assert_called_once_with(None, "smart.json", 65536, directory_path=directory, owner=0)

        self.snapshot_with({"reason": "reported"}, [{"device": "sda", "passed": True}])
        (directory / "smart.json").symlink_to(self.snapshot)
        self.assertIn(read_snapshot(None, now=STAMP, managed_directory=directory)["reason"],
                      {"invalid_output", "permission_denied"})

    def test_snapshot_drops_invalid_metrics_and_device_names(self):
        self.snapshot_with({"reason": "reported", "binary_available": True, "device_count": 1}, [
            {"device": "../fake", "passed": True},
            {"device": "sda", "temperature_c": 999, "wear_percent": False},
        ])
        report = read_snapshot(self.snapshot, now=STAMP)
        self.assertEqual(report["reason"], "invalid_output")
        self.assertEqual(report["devices"], [])
