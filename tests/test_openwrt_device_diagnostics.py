import json
import unittest
from io import BytesIO
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from control_center.openwrt_wan import AccessDenied, OpenWrt, RouterRequestError
from control_center.router_monitor import RouterMonitor
from control_center.router_traffic import (
    COUNTERS_COMMAND, PERIODS_COMMAND, device_counters, device_readings, query_bandwidth,
)

CONFIG = {"openwrt_url": "http://192.168.1.1", "openwrt_username": "test", "openwrt_password": "secret"}
TABLE = {"columns": ["mac", "ip", "rx_bytes", "tx_bytes"],
         "data": [["01:02:03:04:05:06", "192.0.2.1", 10, 20]]}


class DeviceDiagnosticsTests(unittest.TestCase):
    def test_explicit_cgi_permission_and_missing_endpoint_errors(self):
        for code, reason in [(403, "access_denied"), (404, "method_missing"), (500, "http_error")]:
            opener = Mock()
            opener.open.side_effect = HTTPError("http://router/", code, "secret body", {}, None)
            for command, stage in [(PERIODS_COMMAND, "bandwidth_periods"), (COUNTERS_COMMAND, "bandwidth_counters")]:
                with self.assertRaises(RouterRequestError) as caught:
                    query_bandwidth(opener, CONFIG["openwrt_url"], "a"*32, command)
                self.assertEqual((caught.exception.reason, caught.exception.stage), (reason, stage))
                self.assertNotIn("secret", str(caught.exception))

    def test_ubus_missing_method_and_timeout_are_distinct(self):
        client = OpenWrt(CONFIG)
        for code, reason in [(3, "method_missing"), (4, "method_missing"), (8, "timeout")]:
            with patch.object(client.opener, "open", return_value=BytesIO(json.dumps({"result": [code]}).encode())):
                with self.assertRaises(RouterRequestError) as caught:
                    client.call(CONFIG["openwrt_url"], "a"*32, "network.device", "status", {})
            self.assertEqual(caught.exception.reason, reason)

    def test_single_refresh_recovers_from_expired_session(self):
        client = Mock(settings=CONFIG, session="a"*32)
        client.call.return_value = {}
        with patch("control_center.router_traffic.query_bandwidth", side_effect=[
            AccessDenied("bandwidth_periods", "http", 403), {"periods": ["2026-12-01"]}, TABLE, {"periods": ["2026-12-01"]},
        ]):
            _, period, rows = device_readings(client)
        self.assertEqual(period, "2026-12-01")
        self.assertEqual(rows[0][2:], (10, 20))
        client.login.assert_called_once()

    def test_bad_rows_abort_whole_sample_and_empty_is_explicit(self):
        for bad in ([["short"]], [["01:02:03:04:05:06", "192.0.2.1", -1, 0]]):
            with self.assertRaises(ValueError):
                list(device_counters({**TABLE, "data": TABLE["data"]+bad}, {}))
        self.assertEqual(list(device_counters({**TABLE, "data": []}, {})), [])
        client = Mock(settings=CONFIG, session="a"*32)
        client.call.return_value = {}
        for periods, reason in [([], "no_period"), (["invalid"], "invalid_response")]:
            with patch("control_center.router_traffic.query_bandwidth", return_value={"periods": periods}):
                with self.assertRaises(RouterRequestError) as caught:
                    device_readings(client)
                self.assertEqual(caught.exception.reason, reason)

    def test_wan_can_be_healthy_while_devices_fail_without_writing(self):
        store = Mock()
        store.collector_config.return_value = CONFIG
        history = Mock()
        monitor = RouterMonitor(store, device_history=history)
        stop = Mock()
        stop.is_set.side_effect = [False, False, True]
        with patch.object(monitor.refresh, "wait"), patch("control_center.router_monitor.OpenWrt"), patch(
            "control_center.router_monitor.sample", return_value={"status": "reported"},
        ), patch("control_center.router_monitor.device_readings", side_effect=[
            ("http://router", "2026-12-01", [("device", "label", 10, 20)]),
            AccessDenied("bandwidth_counters", "http", 403),
        ]):
            monitor.run(stop)
        self.assertEqual(history.record.call_count, 1)
        self.assertEqual(monitor.snapshot["status"], "reported")
        diagnostic = monitor.snapshot["device_diagnostics"]
        self.assertEqual(diagnostic["status"], "unavailable")
        self.assertEqual(diagnostic["reason"], "access_denied")
        self.assertTrue(diagnostic["last_recorded"])
        self.assertNotIn("secret", str(diagnostic))


if __name__ == "__main__":
    unittest.main()
