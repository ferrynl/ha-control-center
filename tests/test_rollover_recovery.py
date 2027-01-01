from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor

from control_center.collector_recovery import RETRY_SECONDS, run_monitor
from control_center.docker_traffic import collect, run
from control_center.native_traffic import NativeTrafficHistory
from control_center.openwrt_wan import RouterRequestError
from control_center.router_monitor import RouterMonitor
from control_center.router_traffic import device_readings

CONFIG = {"openwrt_url": "http://192.168.1.1"}
TABLE = {"columns": ["mac", "ip", "rx_bytes", "tx_bytes"],
         "data": [["01:02:03:04:05:06", "192.0.2.1", 10, 20]]}


class RolloverTests(TestCase):
    def test_inconsistent_or_missing_period_never_returns_counters(self):
        client = Mock(settings=CONFIG, session="a"*32)
        client.call.return_value = {}
        for old, new in (("2026-12-01", "2027-01-01"), ("2028-02-01", "2028-03-01")):
            for after, reason in (([new], "period_changed"), ([], "no_period")):
                with self.subTest(old=old, after=after), patch(
                    "control_center.router_traffic.query_bandwidth",
                    side_effect=[{"periods": [old]}, TABLE, {"periods": after}],
                ):
                    with self.assertRaises(RouterRequestError) as caught:
                        device_readings(client)
                    self.assertEqual(caught.exception.reason, reason)
            with patch("control_center.router_traffic.query_bandwidth",
                       side_effect=[{"periods": [old, new]}, TABLE, {"periods": [new, old]}]):
                self.assertEqual(device_readings(client)[1], new)

    def test_monitor_automatically_retries_missing_period_and_preserves_history(self):
        store = Mock()
        store.collector_config.return_value = CONFIG
        history = Mock()
        monitor = RouterMonitor(store, device_history=history)
        stop = Mock()
        stop.is_set.side_effect = [False, False, False, True]
        with patch.object(monitor.refresh, "wait") as wait, patch(
            "control_center.router_monitor.OpenWrt"
        ), patch("control_center.router_monitor.sample", return_value={"status": "reported"}), patch(
            "control_center.router_monitor.device_readings", side_effect=[
                ("http://router", "2026-12-01", [("device", "Device", 100, 40)]),
                RouterRequestError("bandwidth_periods", "no_period", "json"),
                ("http://router", "2027-01-01", [("device", "Device", 5, 2)]),
            ]
        ):
            monitor.run(stop)
        self.assertEqual(history.record.call_count, 2)
        self.assertEqual(wait.call_count, 3)
        self.assertEqual(monitor.device_diagnostics["period"], "2027-01-01")
        self.assertEqual(monitor.device_status, "reported")
        self.assertNotEqual(history.record.call_args_list[0].args[2], history.record.call_args_list[1].args[2])

    def test_native_history_survives_year_month_and_leap_day_rollover(self):
        for day in (date(2027, 1, 1), date(2027, 2, 1), date(2028, 3, 1)):
            with self.subTest(day=day), TemporaryDirectory() as work:
                history = NativeTrafficHistory(Path(work) / "traffic.sqlite", "device")
                at = datetime.combine(day, datetime.min.time(), timezone.utc)
                for seconds, generation, rx in [(-120, "old", 100), (-60, "old", 120),
                                                  (60, "new", 5), (120, "new", 12)]:
                    history.record(at + timedelta(seconds=seconds), [("device", "Device", rx, rx)], generation)
                previous = history.report(day - timedelta(days=1), "day")
                current = history.report(day, "day")
                self.assertEqual(previous["rows"][0]["rx"], 20)
                self.assertEqual(current["rows"][0]["rx"], 7)

    def test_dst_fold_and_gap_use_elapsed_time_not_wall_clock(self):
        tz = ZoneInfo("Europe/Amsterdam")
        for first, last in (
            (datetime(2027, 3, 28, 1, 59, tzinfo=tz), datetime(2027, 3, 28, 3, 0, tzinfo=tz)),
            (datetime(2027, 10, 31, 2, 59, tzinfo=tz, fold=0), datetime(2027, 10, 31, 2, 0, tzinfo=tz, fold=1)),
        ):
            with self.subTest(first=first), TemporaryDirectory() as work:
                history = NativeTrafficHistory(Path(work) / "traffic.sqlite", "device")
                history.record(first, [("device", "Device", 10, 10)], "same")
                history.record(last, [("device", "Device", 20, 20)], "same")
                self.assertEqual(history.report(last.date(), "day")["rows"][0]["rx"], 10)


class RecoveryTests(TestCase):
    def test_unexpected_monitor_failure_retries_without_sensitive_logging(self):
        stop = Event()
        monitor = Mock()
        monitor.run.side_effect = [RuntimeError("secret credential"), None]
        def wait(seconds):
            self.assertEqual(seconds, RETRY_SECONDS)
            if monitor.run.call_count == 2:
                stop.set()
            return stop.is_set()
        with patch.object(stop, "wait", side_effect=wait), self.assertLogs(
            "control_center.collector_recovery", level="WARNING"
        ) as logs:
            run_monitor(monitor, stop)
        self.assertEqual(monitor.run.call_count, 2)
        self.assertNotIn("secret", str(logs.output))

    def test_stop_does_not_restart_monitor(self):
        stop = Event()
        monitor = Mock()
        monitor.run.side_effect = lambda _: stop.set()
        run_monitor(monitor, stop)
        monitor.run.assert_called_once_with(stop)

    def test_missing_docker_socket_recovers_on_next_sample(self):
        request = Mock(side_effect=[FileNotFoundError(), []])
        with ThreadPoolExecutor() as pool:
            failed = collect(pool, request)
            healthy = collect(pool, request)
        self.assertEqual(failed["reason"], "socket_missing")
        self.assertNotIn("rows", failed)
        self.assertEqual(healthy["status"], "checked")
        self.assertEqual(healthy["rows"], [])

    def test_docker_loop_retries_unexpected_exception(self):
        class EndLoop(BaseException):
            pass
        with TemporaryDirectory() as work, patch(
            "control_center.docker_traffic.collect",
            side_effect=[RuntimeError("secret credential"), {"status": "checked"}],
        ), patch("control_center.docker_traffic.publish_owned") as publish, patch(
            "control_center.docker_traffic.time.sleep", side_effect=[None, EndLoop()]
        ), patch("builtins.print") as output:
            with self.assertRaises(EndLoop):
                run(Path(work))
        publish.assert_called_once_with(Path(work) / "counters.json", {"status": "checked"})
        self.assertNotIn("secret", str(output.call_args_list))
