from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from control_center.native_traffic import NativeTrafficHistory
from unittest.mock import patch
from control_center.peer_traffic_worker import OUTGOING, packet_counter, select_interface
from control_center.router_traffic import device_counters


class NativeTrafficSourceTests(unittest.TestCase):
    def test_ip_metadata_direction_and_lengths(self):
        ethernet = bytes(12) + bytes.fromhex("0800")
        ipv4 = bytes.fromhex("450000280000000000000000") + ip_address("192.0.2.1").packed + ip_address("198.51.100.2").packed
        self.assertEqual(packet_counter(ethernet + ipv4, OUTGOING), ("198.51.100.2", 40))
        self.assertEqual(packet_counter(ethernet + ipv4, 0), ("192.0.2.1", 40))
        self.assertIsNone(packet_counter(ethernet + ipv4[:15], 0))
        tagged = bytes(12) + bytes.fromhex("8100000186dd")
        ipv6 = bytes.fromhex("6000000000140640") + ip_address("2001:db8::1").packed + ip_address("2001:db8::2").packed
        self.assertEqual(packet_counter(tagged + ipv6, OUTGOING), ("2001:db8::2", 60))

    def test_device_aggregation_and_accounting_period_reset(self):
        mac = "01:02:03:04:05:06"
        payload = {"columns": ["mac", "ip", "tx_bytes", "rx_bytes"],
                   "data": [[mac, "192.0.2.4", 12, 20], [mac, "2001:db8::1", 6, 8]]}
        hints = {mac: {"name": "Test device"}}
        self.assertEqual(list(device_counters(payload, hints)), [(mac, "Test device", 28, 18)])
        at = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
        with TemporaryDirectory() as work:
            history = NativeTrafficHistory(Path(work) / "device.sqlite", "device")
            history.record(at, list(device_counters(payload, hints)), "first")
            history.record(at + timedelta(minutes=1), [(mac, "Test device", 40, 20)], "new")
            history.record(at + timedelta(minutes=2), [(mac, "Test device", 50, 25)], "new")
            self.assertEqual(history.report(at.date(), "day", mac)["buckets"],
                             [{"bucket": "2026-12-21T12", "rx": 10, "tx": 5}])

    def test_peer_deltas_are_recorded_without_import(self):
        now = datetime.now().astimezone()
        hour = now.strftime("%Y-%m-%dT%H")
        with TemporaryDirectory() as work:
            history = NativeTrafficHistory(Path(work) / "peers.sqlite", "peer")
            history.record_deltas({(hour, "198.51.100.5"): (14, 8)})
            history.record_deltas({(hour, "198.51.100.5"): (5, 1)})
            rows = history.report(now.date(), "day")["rows"]
            self.assertEqual(rows, [{"source": "198.51.100.5", "label": "198.51.100.5", "rx": 19, "tx": 9}])


class InterfaceSelectionTests(unittest.TestCase):
    def test_auto_uses_ipv6_default_when_ipv4_has_no_default(self):
        ipv6 = "00000000000000000000000000000000 00 00000000000000000000000000000000 00 fe800000000000000000000000000001 00000100 00000000 00000000 00000003 eth0"
        with patch("control_center.peer_traffic_worker.Path.read_text", side_effect=["Iface Destination", ipv6]):
            self.assertEqual(select_interface("auto"), "eth0")
