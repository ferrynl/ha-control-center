import json
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from control_center.bandwidth_report import report
from control_center.native_traffic import NativeTrafficHistory
from control_center.zyxel_modem import cellular_counters, read_counter
from control_center.zyxel_monitor import SensorModem, sample
class Tests(unittest.TestCase):
    def test_direct_wan_history_records_deltas_and_ignores_counter_reset(self):
        start = datetime(2026, 12, 27, 8).astimezone()
        client = Mock()
        client.readings.side_effect = [
            [("Cellular WAN 1", "modem", "source", "label", rx, tx)]
            for rx, tx in [(100, 200), (140, 230), (3, 5), (10, 15)]
        ]
        with TemporaryDirectory() as directory:
            history = NativeTrafficHistory(Path(directory) / "wan.sqlite3", "modem")
            for index in range(4):
                with patch("control_center.zyxel_monitor.datetime") as clock:
                    clock.now.return_value = start + timedelta(minutes=index)
                    self.assertEqual(sample(client, history=history)["persistence"], "recorded")
            buckets = history.report(start.date(), "day")["buckets"]
            self.assertEqual(sum(row["rx"] for row in buckets), 47)
            self.assertEqual(sum(row["tx"] for row in buckets), 40)
            comparison = report(None, start.date(), "day", "compare", overlays=[(history.path, "modem")])
            self.assertEqual(sum(row["rx"] for row in comparison["modem_buckets"]), 47)
            self.assertEqual(sum(row["tx"] for row in comparison["modem_buckets"]), 40)

    def test_counters(self):
        data={"ipIface":[{"Name":"WAN","X_ZYXEL_SrvName":"Cellular WAN "+str(i)} for i in (1,2)],"ipIfaceSt":[{"BytesReceived":0,"BytesSent":20},{"BytesReceived":10,"BytesSent":40}]}
        self.assertEqual(cellular_counters(data)["Cellular WAN 1"],(0,20))
        data["ipIfaceSt"].pop()
        with self.assertRaises(ValueError):cellular_counters(data)
    def test_redacted_snapshot(self):
        class Client:
            def readings(self,**kwargs):return [("Cellular WAN 1","modem","private","label",0,10)]
        self.assertEqual(sample(Client())["interfaces"][0]["rx"],0)
        self.assertNotIn("private",str(sample(Client())))
    def test_missing_dependency(self):
        class Client:
            def readings(self,**kwargs):raise ImportError()
        self.assertEqual(sample(Client())["status"],"dependency_missing")

class SensorModemTests(unittest.TestCase):
    def test_partial_reading_keeps_download_and_reports_missing_upload(self):
        modem = SensorModem({"modem_download_entity": "sensor.modem_rx",
                             "modem_upload_entity": "sensor.modem_tx"})
        reading = {"state": "2.5", "attributes": {"unit_of_measurement": "GB", "state_class": "measurement"}}
        with patch.dict("os.environ", {"SUPERVISOR_TOKEN": "fixture"}), patch(
            "control_center.supervisor.http.client.HTTPConnection",
        ) as connection:
            connection.return_value.getresponse.side_effect = [
                Mock(status=200, read=Mock(return_value=json.dumps(reading).encode())),
                Mock(status=404),
            ]
            result = modem.sample()
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["interfaces"][0]["rx"], 2_500_000_000)
        self.assertIsNone(result["interfaces"][0]["tx"])
        self.assertIn("bestaat niet", result["sensor_errors"]["tx"])

    def test_unavailable_state_is_reported_as_a_sensor_error(self):
        with patch.dict("os.environ", {"SUPERVISOR_TOKEN": "fixture"}), patch(
            "control_center.zyxel_modem.supervisor_get", return_value=None,
        ), self.assertRaisesRegex(ValueError, "geen geldige status"):
            read_counter("sensor.modem_rx")


    def test_sensor_diagnostics_preserve_last_success_independently_on_failure(self):
        modem = SensorModem({"modem_download_entity": "sensor.modem_rx",
                             "modem_upload_entity": "sensor.modem_tx"})
        with patch("control_center.zyxel_monitor.read_counter", side_effect=[
            0, 100, 25, ValueError("Sensor unavailable"), ValueError("No API"), 150,
        ]):
            first = modem.sample()
            second = modem.sample()
            third = modem.sample()
        self.assertEqual(first["sensors"]["rx"]["status"], "reported")
        self.assertEqual(first["interfaces"][0]["rx"], 0)
        self.assertEqual(second["sensors"]["tx"]["last_success"], first["sensors"]["tx"]["last_success"])
        self.assertEqual(second["sensors"]["tx"]["reason"], "Sensor unavailable")
        self.assertEqual(second["sensors"]["tx"]["entity"], "sensor.modem_tx")
        self.assertIsNone(second["interfaces"][0]["tx"])
        self.assertEqual(third["sensors"]["tx"]["status"], "reported")
        self.assertIsNone(third["sensors"]["tx"]["reason"])
        self.assertEqual(third["sensors"]["rx"]["last_success"], second["sensors"]["rx"]["last_success"])

    def test_first_failure_has_no_success_timestamp(self):
        modem = SensorModem({"modem_download_entity": "sensor.modem_rx",
                             "modem_upload_entity": "sensor.modem_tx"})
        with patch("control_center.zyxel_monitor.read_counter", side_effect=ValueError("Unavailable")):
            result = modem.sample()
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["interfaces"], [])
        self.assertIsNone(result["sensors"]["rx"]["last_success"])
        self.assertIsNone(result["sensors"]["tx"]["last_success"])

class SensorDiscoveryAndHistoryTests(unittest.TestCase):
    def test_discovery_only_returns_likely_cumulative_wan_direction_and_unit(self):
        from control_center.zyxel_modem import sensor_candidates, discover_sensors
        def state(entity, unit="GiB", cls="total_increasing", value="10"):
            return {"entity_id": entity, "state": value, "attributes": {
                "unit_of_measurement": unit, "state_class": cls, "friendly_name": "secret-label"}}
        states = [
            state("sensor.zyxel_wan_bytes_received"),
            state("sensor.modem_tx", value="unavailable"),
            state("sensor.router_rx_speed", "MB/s"),
            state("sensor.router_rx_tx"), state("sensor.room_rx"),
            state("sensor.modem_rx_rate", cls="measurement"),
            state("sensor.modem_rx", cls="total", value="secret-value"),
            {"entity_id": [], "attributes": {}},
        ]
        with patch("control_center.zyxel_modem.get_json", return_value=states) as get:
            result = discover_sensors()
            get.assert_called_once_with("/core/api/states", None, max_bytes=4*1024*1024)
        self.assertEqual([x["entity"] for x in result["rx"]],
                         ["sensor.modem_rx", "sensor.zyxel_wan_bytes_received"])
        self.assertEqual(result["tx"], [{"entity": "sensor.modem_tx", "unit": "GiB", "status": "unavailable"}])
        self.assertNotIn("secret", str(result))
        self.assertEqual(sensor_candidates(None)["status"], "unavailable")

    def test_sensor_history_recovery_reset_and_config_switch_do_not_double_count(self):
        settings = {"modem_download_entity": "sensor.modem_rx", "modem_upload_entity": "sensor.modem_tx"}
        start = datetime(2026, 12, 27, 8).astimezone()
        with TemporaryDirectory() as work:
            history = NativeTrafficHistory(Path(work) / "modem.sqlite", "modem")
            modem = SensorModem(settings, history)
            with patch("control_center.zyxel_monitor.read_counter", side_effect=[
                100, 200, 125, 230, 150, ValueError("unavailable"), 160, 260, 165, 270,
                2, 3, 5, 7, 1000, 1000, 1005, 1010,
            ]), patch("control_center.zyxel_monitor.datetime") as clock:
                for index in range(9):
                    if index == 7:
                        # Emulate a mode/configuration change by rebuilding the sensor collector.
                        modem = SensorModem(settings, history)
                    clock.now.return_value = start + timedelta(minutes=index)
                    result = modem.sample()
                    self.assertEqual(result["persistence"], "incomplete_sample" if index == 2 else "recorded")
            buckets = history.report(start.date(), "day")["buckets"]
            self.assertEqual(sum(row["rx"] for row in buckets), 38)
            self.assertEqual(sum(row["tx"] for row in buckets), 54)
            # Old readings and sensor IDs are not mistaken for traffic increments.
            self.assertNotIn("sensor.modem_rx", str(history.report(start.date(), "day")))
