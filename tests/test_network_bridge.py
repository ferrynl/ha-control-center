import unittest
from datetime import datetime,timezone
from control_center.network_bridge import collect
from control_center.active_preferences import status

class NetworkBridgeTests(unittest.TestCase):
    def test_existing_router_sensor_periods(self):
        now=datetime(2026,12,13,tzinfo=timezone.utc)
        def reader(entity):
            return {"entity_id":entity,"state":"0","attributes":{"unit_of_measurement":"B"},"last_updated":now.isoformat()}
        result=collect(reader,now)
        self.assertEqual(result["status"],"reported")
        self.assertEqual(len(result["traffic"]),8)
        self.assertEqual(result["traffic"][0]["rx"],0)
        self.assertEqual(result["nextdns_status"],"not_connected")
    def test_unknown_not_zero(self):
        result=collect(lambda _:None)
        self.assertEqual(result["status"],"unavailable")
        self.assertIsNone(result["traffic"][0]["rx"])
    def test_preferences_do_not_enable_collectors(self):
        result=status({"data_budget_source":"openwrt","publish_to_ha":True,"smart_enabled":True})
        self.assertEqual(result["budget"]["source"],"openwrt")
        self.assertEqual(result["pending_preferences"],["publish_to_ha","smart_enabled"])
        self.assertFalse(result["collectors_activated"])
