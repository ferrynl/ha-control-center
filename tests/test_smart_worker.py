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
from control_center.smart_worker import collect, rawio_available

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
            self.assertEqual(args[:3], [str(self.binary), "-a", "--json=o"])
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

    def make_disk(self, name="sda", vendor="ATA"):
        disk = self.root / name
        (disk / "device").mkdir(parents=True)
        (disk / "queue").mkdir()
        for path, value in (("device/vendor", vendor), ("device/model", "ShiJi 512GB"),
                            ("device/rev", "V0414A0"), ("queue/rotational", "0")):
            (disk / path).write_text(value + "\n", encoding="ascii")
        return disk

    def test_optional_unsupported_log_does_not_discard_real_ata_metrics(self):
        self.make_disk()
        calls = []

        def run(args, **options):
            calls.append(args)
            return completed({
                "model_name": "ShiJi 512GB", "firmware_version": "V0414A0",
                "serial_number": "SECRET-SERIAL", "wwn": {"id": 123},
                "device": {"protocol": "ATA", "name": "/dev/sda"},
                "smart_support": {"available": True, "enabled": True},
                "smartctl": {"messages": [{"string": "Optional error log not supported SECRET-RAW"}]},
                "smart_status": {"passed": False}, "temperature": {"current": 36},
                "power_on_time": {"hours": 15},
                "ata_smart_attributes": {"table": [{"id": 5, "raw": {"value": 0}}]},
            }, 12)  # SMART command bit plus reported failing health bit.

        state, rows = collect(run, self.root, self.binary)
        self.assertEqual(len(calls), 1)
        self.assertEqual(state["reason"], "reported")
        self.assertEqual(rows[0]["passed"], False)
        self.assertEqual(rows[0]["temperature_c"], 36)
        self.assertEqual(rows[0]["reallocated_sectors"], 0)
        self.snapshot_with(state, rows)
        report = read_snapshot(self.snapshot, now=STAMP + 1)
        disk = report["inventory"][0]
        self.assertEqual(disk["model"], "ShiJi 512GB")
        self.assertEqual(disk["firmware"], "V0414A0")
        self.assertEqual(disk["protocol"], "ata")
        self.assertFalse(disk["rotational"])
        self.assertTrue(disk["smart_supported"])
        self.assertTrue(disk["smart_enabled"])
        self.assertTrue(disk["partial_read"])
        self.assertEqual(disk["exit_status"], 12)
        self.assertNotIn("SECRET", self.snapshot.read_text())
        self.assertNotIn("SECRET", json.dumps(report))

    def test_known_ata_fallback_is_bounded_and_read_only(self):
        self.make_disk()
        calls = []

        def run(args, **options):
            calls.append(args)
            self.assertEqual(options, {"capture_output": True, "timeout": 5, "check": False})
            if len(calls) == 1:
                return completed({"smartctl": {"messages": [{"string": "not supported"}]}}, 2)
            return completed({"smart_status": {"passed": True}, "temperature": {"current": 37}})

        state, rows = collect(run, self.root, self.binary)
        self.assertEqual(calls, [[str(self.binary), "-a", "--json=o", "/dev/sda"],
                                 [str(self.binary), "-a", "--json=o", "-d", "ata", "/dev/sda"]])
        self.assertEqual(rows[0]["temperature_c"], 37)
        self.assertEqual(state["inventory"][0]["initial_status"], "unsupported")
        self.assertEqual(state["inventory"][0]["read_method"], "ata")

    def test_scsi_auto_detection_preserves_independent_ata_hardware_hint(self):
        self.make_disk()
        calls = []

        def run(args, **options):
            calls.append(args)
            if len(calls) == 1:
                return completed({
                    "vendor": "ATA", "product": "ShiJi 512GB", "revision": "4A0",
                    "device": {"protocol": "SCSI"}, "serial_number": "PRIVATE-SERIAL",
                }, 0)
            return completed({
                "device": {"protocol": "ATA"},
                "smart_support": {"available": True, "enabled": True},
                "temperature": {"current": 36}, "smart_status": {"passed": True},
            })

        state, rows = collect(run, self.root, self.binary)
        self.assertEqual(calls, [[str(self.binary), "-a", "--json=o", "/dev/sda"],
                                 [str(self.binary), "-a", "--json=o", "-d", "ata", "/dev/sda"]])
        self.assertEqual(state["reason"], "reported")
        self.assertEqual(rows[0]["temperature_c"], 36)
        disk = state["inventory"][0]
        self.assertEqual(disk["protocol"], "ata")
        self.assertEqual(disk["read_method"], "ata")
        self.assertEqual(disk["initial_status"], "unsupported")
        self.assertTrue(disk["smart_supported"])
        self.assertTrue(disk["smart_enabled"])
        self.assertNotIn("PRIVATE-SERIAL", json.dumps(state))

    def test_scsi_auto_detection_without_known_hardware_does_not_guess_ata(self):
        self.make_disk(vendor="USB")
        calls = []

        def run(args, **options):
            calls.append(args)
            return completed({"device": {"protocol": "SCSI"}}, 0)

        state, rows = collect(run, self.root, self.binary)
        self.assertEqual(len(calls), 1)
        self.assertEqual(rows, [])
        self.assertEqual(state["inventory"][0]["protocol"], "scsi")
        self.assertEqual(state["inventory"][0]["read_method"], "auto")

    def test_scsi_auto_detection_with_ata_hint_stays_bounded_if_retry_fails(self):
        self.make_disk()
        calls = []

        def run(args, **options):
            calls.append(args)
            return completed({"device": {"protocol": "SCSI"}}, 0)

        state, rows = collect(run, self.root, self.binary)
        self.assertEqual(len(calls), 2)
        self.assertEqual(rows, [])
        self.assertEqual(state["reason"], "unsupported")
        self.assertEqual(state["inventory"][0]["read_method"], "ata")
        self.assertEqual(state["inventory"][0]["exit_status"], 0)

    def test_scsi_auto_native_ata_open_failure_falls_back_to_sat(self):
        self.make_disk()
        calls = []

        def run(args, **options):
            calls.append(args)
            self.assertEqual(options, {"capture_output": True, "timeout": 5, "check": False})
            if len(calls) == 1:
                return completed({"vendor": "ATA", "product": "ShiJi 512GB",
                                  "revision": "4A0", "device": {"protocol": "SCSI"}})
            if len(calls) == 2:
                return completed({"device": {"protocol": "ATA"},
                                  "smartctl": {"messages": [{"string": "Read Device Identity failed"}]}}, 2)
            return completed({"device": {"protocol": "ATA"}, "serial_number": "PRIVATE-SERIAL",
                              "smart_support": {"available": True, "enabled": True},
                              "smart_status": {"passed": False}, "temperature": {"current": 36}}, 8)

        state, rows = collect(run, self.root, self.binary)
        self.assertEqual(calls, [[str(self.binary), "-a", "--json=o", "/dev/sda"],
                                 [str(self.binary), "-a", "--json=o", "-d", "ata", "/dev/sda"],
                                 [str(self.binary), "-a", "--json=o", "-d", "sat", "/dev/sda"]])
        self.assertEqual(state["reason"], "reported")
        self.assertEqual(state["failed_devices"], 0)
        self.assertEqual(rows[0]["temperature_c"], 36)
        self.assertFalse(rows[0]["passed"])
        self.snapshot_with(state, rows)
        report = read_snapshot(self.snapshot, now=STAMP + 1)
        disk = report["inventory"][0]
        self.assertEqual(disk["protocol"], "ata")
        self.assertEqual(disk["read_method"], "sat")
        self.assertEqual(disk["exit_status"], 8)
        self.assertTrue(disk["smart_enabled"])
        self.assertEqual(disk["initial_status"], "unsupported")
        self.assertNotIn("PRIVATE-SERIAL", self.snapshot.read_text())

    def test_sat_failure_is_final_and_does_not_invent_health(self):
        self.make_disk()
        calls = []

        def run(args, **options):
            calls.append(args)
            if len(calls) == 1:
                return completed({"device": {"protocol": "SCSI"}})
            if len(calls) == 2:
                return completed({"device": {"protocol": "ATA"}}, 2)
            return completed({"smartctl": {"messages": [{"string": "Permission denied PRIVATE"}]}}, 2)

        state, rows = collect(run, self.root, self.binary)
        self.assertEqual(len(calls), 3)
        self.assertEqual(rows, [])
        self.assertEqual(state["reason"], "permission_denied")
        self.assertEqual(state["failed_devices"], 1)
        disk = state["inventory"][0]
        self.assertEqual(disk["read_method"], "sat")
        self.assertEqual(disk["exit_status"], 2)
        self.assertIsNone(disk["smart_supported"])
        self.assertIsNone(disk["smart_enabled"])
        self.assertNotIn("PRIVATE", json.dumps(state))

    def test_sat_retry_excludes_other_failures_and_unconfirmed_ata_hardware(self):
        disk = self.make_disk()
        cases = [
            ("ATA", "SCSI", {"smartctl": {"messages": [{"string": "Permission denied"}]}}, 2, b""),
            ("ATA", "SCSI", {}, 2, b"Operation not permitted"),
            ("ATA", "SCSI", {"smart_support": {"available": False}}, 2, b""),
            ("ATA", "SCSI", {"smart_support": {"enabled": False}}, 2, b""),
            ("ATA", "SCSI", {}, 1, b""),
            ("ATA", "ATA", {}, 2, b""),
            ("USB", "ATA", {}, 2, b""),
        ]
        for vendor, detected, payload, code, stderr in cases:
            with self.subTest(vendor=vendor, detected=detected, payload=payload, code=code, stderr=stderr):
                (disk / "device/vendor").write_text(vendor + "\n")
                calls = []

                def run(args, **options):
                    calls.append(args)
                    if len(calls) == 1:
                        return completed({"device": {"protocol": detected}})
                    result = completed(payload, code)
                    result.stderr = stderr
                    return result

                state, rows = collect(run, self.root, self.binary)
                self.assertEqual(len(calls), 2)
                self.assertEqual(rows, [])
                self.assertEqual(state["inventory"][0]["read_method"], "ata")
                if stderr:
                    self.assertEqual(state["reason"], "permission_denied")

    def test_nvme_fallback_and_unknown_ata_type_not_guessed(self):
        self.make_disk("nvme0n1", "unknown")
        self.make_disk("sda", "USB")
        calls = []

        def run(args, **options):
            calls.append(args)
            if "-d" in args:
                return completed({"nvme_smart_health_information_log": {"temperature": 40, "media_errors": 0}})
            return completed({}, 2)

        state, rows = collect(run, self.root, self.binary)
        self.assertEqual(len(calls), 3)
        self.assertEqual(calls[1], [str(self.binary), "-a", "--json=o", "-d", "nvme", "/dev/nvme0n1"])
        self.assertEqual(calls[2], [str(self.binary), "-a", "--json=o", "/dev/sda"])
        self.assertEqual(rows[0]["media_errors"], 0)
        self.assertEqual(state["failed_devices"], 1)
        self.assertEqual(state["inventory"][1]["read_status"], "command_failed")

    def test_identity_survives_permission_denial_and_disabled_smart_without_retry(self):
        self.make_disk()
        for payload, reason in (({"smartctl": {"messages": [{"string": "Permission denied"}]}}, "permission_denied"),
                                ({"smart_support": {"available": True, "enabled": False}}, "unsupported")):
            calls = []

            def run(args, **options):
                calls.append(args)
                return completed(payload)

            state, rows = collect(run, self.root, self.binary)
            self.assertEqual(len(calls), 1)
            self.assertEqual(rows, [])
            self.snapshot_with(state, rows)
            result = read_snapshot(self.snapshot, now=STAMP + 1)
            self.assertEqual(result["reason"], reason)
            self.assertEqual(result["devices"], [])
            self.assertEqual(result["inventory"][0]["model"], "ShiJi 512GB")
            self.assertEqual(result["inventory"][0]["read_status"], reason)
            self.assertEqual(result["inventory"][0]["smart_enabled"], payload.get("smart_support", {}).get("enabled"))

    def test_live_ata_permission_failure_from_original_text(self):
        self.make_disk()
        calls = []

        def run(args, **options):
            calls.append(args)
            if len(calls) == 1:
                return completed({"smartctl": {"output": [
                    "Probable ATA device behind a SAT layer",
                    "Try an additional '-d ata' or '-d sat' argument."]}}, 0)
            return completed({"smartctl": {"output": [
                "Read Device Identity failed: Permission denied", "SECRET-SERIAL"]}}, 2)

        state, rows = collect(run, self.root, self.binary)
        self.assertEqual(len(calls), 2)
        self.assertEqual(rows, [])
        self.assertEqual(state["reason"], "permission_denied")
        self.assertEqual(state["inventory"][0]["read_method"], "ata")
        self.assertNotIn("SECRET", json.dumps(state))

    def test_plain_stderr_permission_error_is_not_invalid_output(self):
        self.make_disk()

        def run(args, **options):
            return SimpleNamespace(stdout=b"", stderr=b"Operation not permitted PRIVATE", returncode=2)

        state, rows = collect(run, self.root, self.binary)
        self.assertEqual(state["reason"], "permission_denied")
        self.assertEqual(rows, [])
        self.assertNotIn("PRIVATE", json.dumps(state))

    def test_sat_variants_are_bounded_and_stop_on_metrics(self):
        self.make_disk()
        calls = []

        def run(args, **options):
            calls.append(args)
            if len(calls) == 1:
                return completed({"device": {"protocol": "SCSI"}})
            if len(calls) < 5:
                return completed({}, 2)
            return completed({"temperature": {"current": 42}}, 4)

        state, rows = collect(run, self.root, self.binary)
        self.assertEqual([args[4] for args in calls[1:]], ["ata", "sat", "sat,12", "sat,16"])
        self.assertEqual(state["inventory"][0]["read_method"], "sat,16")
        self.assertEqual(rows[0]["temperature_c"], 42)
        self.assertTrue(state["inventory"][0]["partial_read"])
        self.snapshot_with(state, rows)
        self.assertEqual(read_snapshot(self.snapshot, now=STAMP)["inventory"][0]["read_method"], "sat,16")

    def test_rawio_boolean_and_unknown_snapshot_compatibility(self):
        status = self.root / "status"
        for value, expected in (("a80425fb", False), ("a80625fb", True), ("invalid", None)):
            status.write_text("CapEff: " + value + "\n")
            self.assertIs(rawio_available(status), expected)
        self.assertIsNone(rawio_available(self.root / "missing"))
        for value, expected in ((True, True), (False, False), ("yes", None), (1, None)):
            self.snapshot_with({"sys_rawio": value, "reason": "permission_denied", "device_count": 1}, [])
            self.assertIs(read_snapshot(self.snapshot, now=STAMP)["sys_rawio"], expected)

    def test_missing_binary_still_collects_non_health_hardware_identity(self):
        self.make_disk()
        state, rows = collect(sys_block=self.root, binary=self.root / "missing")
        self.assertEqual(state["reason"], "binary_missing")
        self.assertEqual(state["inventory"][0]["model"], "ShiJi 512GB")
        self.assertEqual(rows, [])

    def test_snapshot_sanitizes_identity_and_retains_legacy_compatibility(self):
        state = {"reason": "unsupported", "device_count": 2, "binary_available": True, "inventory": [
            {"device": "../../private", "model": "unsafe"},
            {"device": "sda", "model": "ShiJi 512GB", "vendor": "<script>", "firmware": "x" * 81,
             "serial_number": "PRIVATE-SECRET", "read_status": "reported", "protocol": "ATA",
             "smart_supported": 1, "exit_status": -1, "read_method": "arbitrary"},
            {"device": "sda", "model": "duplicate"},
        ]}
        self.snapshot_with(state, [])
        report = read_snapshot(self.snapshot, now=STAMP + 1)
        self.assertEqual(len(report["inventory"]), 1)
        disk = report["inventory"][0]
        self.assertEqual(disk["model"], "ShiJi 512GB")
        self.assertEqual(disk["protocol"], "ata")
        for key in ("vendor", "firmware", "smart_supported", "exit_status", "read_method"):
            self.assertIsNone(disk[key])
        self.assertEqual(disk["read_status"], "invalid_output")
        self.assertNotIn("PRIVATE-SECRET", json.dumps(report))
        self.assertEqual(read_snapshot(self.snapshot, now=STAMP + 901)["inventory"], [])
        self.snapshot_with({"reason": "reported", "device_count": 1}, [{"device": "sda", "passed": True}])
        legacy = read_snapshot(self.snapshot, now=STAMP + 1)
        self.assertEqual(legacy["inventory"], [])
        self.assertTrue(legacy["devices"][0]["passed"])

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
