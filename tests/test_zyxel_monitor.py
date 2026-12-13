import unittest
from control_center.zyxel_modem import cellular_counters
from control_center.zyxel_monitor import sample
class Tests(unittest.TestCase):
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
