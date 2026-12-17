from concurrent.futures import Future
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from control_center.scan_control import ScanCancelled, ScanJobs, ask_worker, control_socket, peer_is_service


class ScanControlTests(unittest.TestCase):
    def test_single_scan_and_completion(self):
        class Executor:
            def __init__(self):
                self.jobs = []

            def submit(self, task, *args):
                future = Future()
                self.jobs.append((lambda: task(*args), future))
                return future

        executor = Executor()
        jobs = ScanJobs(executor, lambda progress: progress("database", images_total=2), lambda: None, clock=lambda: 100)
        self.assertTrue(jobs.response(b"start\n")["accepted"])
        self.assertFalse(jobs.response(b"start\n")["accepted"])
        self.assertEqual(jobs.response(b"status\n")["state"], "running")
        self.assertEqual(len(executor.jobs), 1)
        executor.jobs[0][0]()
        self.assertEqual(jobs.response(b"status\n")["progress"], {"phase": "database", "phase_started_at": 100, "images_total": 2, "visited": ["discovery", "database"]})
        jobs.update_progress("scan", active_app="demo", cached=False)
        jobs.update_progress("scan", active_app=None, apps=[{"slug": "demo", "state": "failed", "reason": "timeout"}])
        executor.jobs[0][1].set_result({"state": "partial", "scanned": 2, "failed": 1})
        jobs.tick()
        result = jobs.response(b"status\n")
        self.assertEqual(result["state"], "partial")
        self.assertEqual(result["finished_at"], 100)
        self.assertEqual(result["scanned"], 2)
        self.assertEqual([event["event"] for event in result["events"]],
                         ["phase", "phase", "phase", "app_start", "app_end"])
        self.assertEqual(result["events"][-1]["reason"], "timeout")

    def test_managed_jobs_require_a_selection_and_can_stop_or_clear(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event

        started = Event()
        cleared = []

        def scan(progress, apps, cancel):
            self.assertEqual(apps, {"example_app"})
            started.set()
            if cancel.wait(2):
                raise ScanCancelled
            return {"state": "failed"}

        with ThreadPoolExecutor(max_workers=1) as executor:
            jobs = ScanJobs(executor, scan, lambda: None, clear=lambda: cleared.append(True))
            self.assertFalse(jobs.response(b"start\n")["accepted"])
            self.assertFalse(jobs.response(b"select []\n")["accepted"])
            self.assertTrue(jobs.response(b'select ["example_app"]\n')["accepted"])
            self.assertTrue(started.wait(2))
            self.assertFalse(jobs.response(b"clear\n")["accepted"])
            self.assertTrue(jobs.response(b"stop\n")["stopping"])
            with self.assertRaises(ScanCancelled):
                jobs.active.result(timeout=2)
            jobs.tick()
            self.assertEqual(jobs.response(b"status\n")["state"], "cancelled")
            self.assertEqual(jobs.response(b"clear\n")["state"], "cleared")
            self.assertEqual(cleared, [True])

    def test_authorized_socket_round_trip_and_missing_worker(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "scan.sock"
            with patch.dict("os.environ", {"CC_SCAN_SOCKET": str(path)}):
                self.assertEqual(ask_worker("status")["state"], "unavailable")
                with control_socket(path) as listener:
                    def respond():
                        connection, _ = listener.accept()
                        with connection, connection.makefile("rb") as stream:
                            if peer_is_service(connection) and stream.readline(16) == b"status\n":
                                connection.sendall(json.dumps({"state": "idle", "accepted": False}).encode() + b"\n")

                    worker = Thread(target=respond)
                    worker.start()
                    self.assertEqual(ask_worker("status")["state"], "idle")
                    worker.join(2)
                self.assertFalse(path.exists())
