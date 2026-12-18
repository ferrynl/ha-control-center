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
