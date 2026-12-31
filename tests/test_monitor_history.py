import tempfile
import unittest
from pathlib import Path

from control_center.monitor_history import MonitorHistory, timestamp


class MonitorHistoryTests(unittest.TestCase):
    def test_retains_normalized_samples_and_status_changes_across_restart(self):
        state = {
            "Performance": {"status": "reported", "checked_at": timestamp(900), "cpu": 0,
                            "ram": {"percent": 38}},
            "NextDNS": {"status": "reported", "results": [
                {"method": "doh", "avg_ms": 14, "jitter_ms": 1, "secret": "excluded"}
            ]},
        }
        monitors = {name: lambda name=name: state[name] for name in state}
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "monitor-history.sqlite3"
            history = MonitorHistory(path, monitors)
            history.record(900)
            history.record(905)
            state["NextDNS"] = {"status": "unavailable", "results": []}
            history.record(1200)
            restarted = MonitorHistory(path, monitors)
            changes = restarted.read("incident:NextDNS", 3600, 10, now=1200)
            self.assertEqual([row["status"] for row in changes["samples"]], ["unavailable", "reported"])
            health = restarted.read("health:*", 3600, 10, now=1200)
            self.assertEqual(health["samples"][1]["results"][0]["avg_ms"], 14)
            self.assertNotIn("secret", health["samples"][1]["results"][0])
            self.assertEqual(restarted.read("performance", 3600, 10, now=1200)["samples"][0]["cpu"], 0)
            restarted.record(4860)
            self.assertEqual(restarted.read("performance", 7200, 10, now=4860)["samples"], [])
            state["Performance"]["checked_at"] = timestamp(4860)
            restarted.record(4860)
            self.assertEqual(len(restarted.read("performance", 7200, 10, now=4860)["samples"]), 1)

    def test_device_incidents_and_reason_changes_survive_restart_without_secrets(self):
        state = {"status": "reported", "checked_at": timestamp(900),
                 "device_diagnostics": {"status": "unavailable", "reason": "access_denied",
                                        "access_stage": "bandwidth_counters", "code": 403,
                                        "checked_at": timestamp(900), "secret": "secret-value"}}
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "monitor-history.sqlite3"
            history = MonitorHistory(path, {"OpenWrt": lambda: state})
            history.record(900)
            history.record(905)
            state["device_diagnostics"]["reason"] = "timeout"
            state["device_diagnostics"]["code"] = None
            history.record(910)
            state["device_diagnostics"]["reason"] = "secret-value"
            state["device_diagnostics"]["access_stage"] = "secret-value"
            state["device_diagnostics"]["checked_at"] = "secret-value"
            history.record(915)
            reopened = MonitorHistory(path, {"OpenWrt": lambda: state})
            rows = reopened.read("incident:OpenWrt devices", 3600, 10, now=915)["samples"]
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[1]["reason"], "timeout")
            self.assertEqual(rows[2]["reason"], "access_denied")
            self.assertEqual(rows[2]["code"], 403)
            self.assertNotIn("secret-value", str(rows))
            self.assertNotIn("secret-value", str(reopened.current()))

    def test_bad_collector_does_not_hide_other_incidents(self):
        def bad():
            raise ValueError("private message")
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "monitor-history.sqlite3"
            history = MonitorHistory(path, {"Performance": bad, "NextDNS": lambda: {
                "status": "reported", "results": [None, {"method": []}, {"method": "doh", "avg_ms": 3}]
            }, "OpenWrt": lambda: {"status": "reported", "persistence": "storage_error"}})
            history.record(900)
            rows = history.read("incident:*", 3600, 10, now=900)["samples"]
            self.assertEqual(len(rows), 3)
            self.assertNotIn("private message", str(rows))
            self.assertEqual(next(row for row in rows if row["source"] == "OpenWrt")["reason"], "history_write")

    def test_app_collector_normalization_rejects_raw_worker_data(self):
        state = {"status": "docker", "unavailable": 2, "sampled": 3, "failures": ["private"]}
        history = MonitorHistory("unused", {"App traffic": lambda: state})
        row = history.current()[0]
        self.assertEqual(row["status"], "partial")
        self.assertEqual(row["reason"], "incomplete_app_coverage")
        state.update(status="docker_unavailable", reason="docker_http_403")
        row = history.current()[0]
        self.assertEqual(row["reason"], "docker_http_error")
        self.assertEqual(row["code"], 403)
        state["reason"] = "docker_http_secret"
        self.assertNotIn("secret", str(history.current()))
