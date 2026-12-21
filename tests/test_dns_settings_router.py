import unittest
from tempfile import TemporaryDirectory
from control_center.dns_settings import DNSSettings
from control_center.router_monitor import sample
class Tests(unittest.TestCase):
    def test_persistence(self):
        with TemporaryDirectory() as d:
            store=DNSSettings(d)
            result=store.save({"profile":"abcdef","ipv4_primary":"45.90.28.1"})
            self.assertTrue(result["configured"])
            self.assertNotIn("abcdef",str(result))
            self.assertEqual(DNSSettings(d).read()["profile"],"abcdef")
            with self.assertRaises(ValueError):store.save({"profile":"abcdef","ipv4_primary":"127.0.0.1"})
            store.save({"profile":""})
            self.assertFalse(store.public()["configured"])
    def test_ipv6_preference_preserves_profile(self):
        with TemporaryDirectory() as d:
            store = DNSSettings(d)
            store.path.write_text('{"profile":"abcdef"}', encoding="utf-8")
            self.assertTrue(store.public()["test_ipv6"])
            result = store.save({"test_ipv6": False})
            self.assertEqual(result["configured"], True)
            self.assertFalse(DNSSettings(d).public()["test_ipv6"])
            self.assertEqual(DNSSettings(d).read()["profile"], "abcdef")
            with self.assertRaises(ValueError):
                store.save({"test_ipv6": "false"})
    def test_router(self):
        class Client:
            def reading(self):return ("1","openwrt","private","WAN",0,23)
        self.assertEqual(sample(Client())["rx"],0)
        self.assertNotIn("private",str(sample(Client())))
    def test_failure(self):
        class Client:
            def reading(self):raise ValueError("secret")
        self.assertIsNone(sample(Client())["rx"])
        self.assertNotIn("secret",str(sample(Client())))

    def test_router_distinguishes_login_from_read_permissions(self):
        from unittest.mock import patch
        from io import BytesIO
        import json
        from control_center.openwrt_wan import OpenWrt

        def response(data):
            return BytesIO(json.dumps(data).encode())

        replies = [
            ("login", [{"result": [6]}]),
            ("wan_interface", [{"result": [0, {"ubus_rpc_session": "a" * 32}]}, {"result": [6]}]),
            ("wan_device", [{"result": [0, {"ubus_rpc_session": "a" * 32}]},
                            {"result": [0, {"up": True, "l3_device": "eth0"}]}, {"result": [6]}]),
        ]
        for stage, payloads in replies:
            with self.subTest(stage=stage):
                client = OpenWrt({"openwrt_url": "http://192.168.1.1",
                                  "openwrt_username": "router", "openwrt_password": "example"})
                with patch.object(client.opener, "open", side_effect=[response(data) for data in payloads * 2]):
                    report = sample(client)
                self.assertEqual(report["reason"], "access_denied")
                self.assertEqual(report["access_stage"], stage)
                self.assertNotIn("192.168.1.1", str(report))

    def test_router_logs_safe_error_codes_once_until_recovery(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        from control_center.openwrt_wan import OpenWrt
        from control_center.router_monitor import report_failure

        client = OpenWrt({"openwrt_url": "http://192.168.1.1",
                          "openwrt_username": "private-user", "openwrt_password": "private-pass"})
        error = HTTPError("http://192.168.1.1/ubus", 403, "private-response", {}, None)
        with patch.object(client.opener, "open", side_effect=error):
            result = sample(client)
        self.assertEqual(result["code"], 403)
        failure = (result["access_stage"], result["reason"], result["protocol"], result["code"])
        with self.assertLogs("control_center.router_monitor", level="INFO") as logs:
            previous = report_failure(None, "WAN", failure)
            report_failure(previous, "WAN", failure)
            report_failure(previous, "WAN", None)
        self.assertEqual(len(logs.output), 2)
        self.assertIn("stap=login reden=access_denied protocol=http code=403", logs.output[0])
        self.assertIn("meting hersteld", logs.output[1])
        self.assertNotIn("private-", "\n".join(logs.output))
        self.assertNotIn("192.168.1.1", "\n".join(logs.output))
