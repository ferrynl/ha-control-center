from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

from control_center.bandwidth import collect_bandwidth, state_value
from control_center.supervisor import read_bandwidth_state

NOW = datetime(2026, 12, 13, 9, tzinfo=timezone.utc)
ENTITY = "sensor.ha_bandwidth_host_day_rx"


def sensor(entity=ENTITY, value="2048", unit="B", stamp=NOW):
    return {"entity_id": entity, "state": value, "attributes": {"unit_of_measurement": unit},
            "last_reported": stamp.isoformat()}


class BandwidthTests(unittest.TestCase):
    def test_partial_coverage_preserves_measured_zero(self):
        def read(entity):
            if entity == ENTITY:
                return sensor(entity, "0")

        result = collect_bandwidth(read, now=NOW)
        self.assertEqual(result["status"], "partial")
        host, router, modem = result["traffic"]
        self.assertEqual(host["rx"], 0)
        self.assertEqual(host["rx_sampled_at"], NOW.isoformat())
        self.assertIsNone(host["tx"])
        self.assertIsNone(router["rx"])
        self.assertIsNone(modem["tx"])

    def test_full_and_unavailable_coverage(self):
        counts = collect_bandwidth(sensor, now=NOW)
        self.assertEqual(counts["status"], "reported")
        self.assertEqual(collect_bandwidth(lambda _: None, now=NOW)["status"], "unavailable")

    def test_values_require_byte_units_expected_identity_and_fresh_reports(self):
        for payload in [
            sensor(unit="MB"), sensor("sensor.other"), sensor(value="unavailable"), sensor(value="9223372036854775808"),
            sensor(stamp=NOW - timedelta(seconds=241)), sensor(stamp=NOW + timedelta(seconds=60)),
            sensor(stamp=NOW.replace(tzinfo=None)),
        ]:
            with self.subTest(payload=payload):
                self.assertEqual(state_value(payload, ENTITY, NOW), (None, None))

    def test_older_core_timestamp_fallback(self):
        payload = sensor()
        payload["last_updated"] = payload.pop("last_reported")
        self.assertEqual(state_value(payload, ENTITY, NOW), (2048, NOW.isoformat()))

    @patch("control_center.supervisor.get_json")
    def test_only_default_bandwidth_paths_are_queried(self, request):
        self.assertIsNone(read_bandwidth_state("sensor.other"))
        request.assert_not_called()
        read_bandwidth_state(ENTITY, token="fixture")
        request.assert_called_once_with("/core/api/states/" + ENTITY, "fixture")
