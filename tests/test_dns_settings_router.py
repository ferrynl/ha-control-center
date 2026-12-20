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
