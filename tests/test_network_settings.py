import tempfile
import unittest
from pathlib import Path

from control_center.network_settings import NetworkSettings


class NetworkSettingsTests(unittest.TestCase):
    def test_router_persists_private_settings_and_scopes_password_reuse(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "router.json"
            store = NetworkSettings(path, "router")
            data = {"mode": "direct", "url": "http://192.168.1.1", "username": "monitor", "password": "private"}
            self.assertEqual(store.public(), {"mode": "environment"})
            self.assertNotIn("password", store.save(data))
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(store.save({**data, "password": "", "interface": "wan2"})["interface"], "wan2")
            self.assertEqual(store.collector_config()["openwrt_password"], "private")
            for change in ({"url": "http://192.168.1.2"}, {"username": "other"}):
                with self.assertRaises(ValueError):
                    store.save({**data, **change, "password": ""})
            with self.assertRaises(ValueError):
                store.save({**data, "url": "http://8.8.8.8"})

    def test_modem_requires_distinct_sensors_or_trusted_https_scheme(self):
        with tempfile.TemporaryDirectory() as folder:
            store = NetworkSettings(Path(folder) / "modem.json", "modem")
            data = {"mode": "sensors", "download": "modem_rx", "upload": "sensor.modem_tx"}
            self.assertEqual(store.save(data)["download"], "sensor.modem_rx")
            self.assertEqual(store.collector_config()["modem_upload_entity"], "sensor.modem_tx")
            with self.assertRaises(ValueError):
                store.save({**data, "download": "modem_tx"})
            with self.assertRaises(ValueError):
                store.save({"mode": "direct", "url": "http://192.168.1.1", "username": "admin", "password": "secret"})
            self.assertEqual(store.save({"mode": "disabled"}), {"mode": "disabled"})
