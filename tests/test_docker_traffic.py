from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from control_center.app_traffic import AppTraffic
from control_center.docker_traffic import collect


class DockerTrafficTests(unittest.TestCase):
    def test_worker_to_history_preserves_old_data_and_handles_container_restart(self):
        container_id = "a" * 64
        shared_id = "b" * 64
        received, sent, started = 100, 40, "first"
        counts = [
            {"Id": container_id, "Names": ["/app_example"], "State": "running",
             "HostConfig": {"NetworkMode": "hassio"}},
            {"Id": shared_id, "Names": ["/addon_shared"], "State": "running",
             "HostConfig": {"NetworkMode": "host"}},
        ]

        def request(path):
            if path == "/containers/json":
                return counts
            if path == f"/containers/{container_id}/json":
                return {"State": {"Running": True, "StartedAt": started},
                        "Config": {"Labels": {"io.hass.name": "Example"}}}
            self.assertEqual(path, f"/containers/{container_id}/stats?stream=false&one-shot=true")
            return {"networks": {"eth0": {"rx_bytes": received, "tx_bytes": sent},
                                 "eth1": {"rx_bytes": 17, "tx_bytes": 3}}}

        with TemporaryDirectory() as work, ThreadPoolExecutor() as pool:
            history = AppTraffic(Path(work) / "traffic.sqlite3")
            first = datetime(2026, 12, 21, 10).astimezone().timestamp()
            for seconds, rx, tx in [(-120, 10, 5), (-60, 30, 20)]:
                history.record(datetime.fromtimestamp(first + seconds).astimezone(),
                               [("example", "Example", rx, tx)])
            with patch("control_center.app_traffic.snapshot") as snapshot:
                for index, (received, sent, started) in enumerate([
                    (100, 40, "first"), (160, 50, "first"),
                    (300, 80, "restarted"), (325, 90, "restarted"),
                ]):
                    snapshot.return_value = {**collect(pool, request), "checked_at": first + index * 30}
                    history.collect(pool)
            report = history.report(datetime.fromtimestamp(first).date(), "day")
            self.assertEqual(report["collector"]["shared"], 1)
            self.assertEqual(report["rows"], [{"source": "example", "label": "Example", "rx": 105, "tx": 35}])
