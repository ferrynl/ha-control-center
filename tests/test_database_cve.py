import unittest
from datetime import date,timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
from control_center.database_history import DatabaseHistory
from control_center.cve_inventory import normalize
class Tests(unittest.TestCase):
    def test_growth(self):
        with TemporaryDirectory() as d:
            h=DatabaseHistory(Path(d)/"db")
            now=date(2026,12,13)
            for offset,value in [(30,10),(7,20),(1,30),(0,40)]:
                h.record([{"slug":"app_a","database_bytes":value}],now-timedelta(days=offset))
            self.assertEqual(h.read("app_a",now)["growth"],{"1":10,"7":20,"30":30})
    def test_missing_is_not_zero(self):
        with TemporaryDirectory() as d:
            h=DatabaseHistory(Path(d)/"db")
            now=date(2026,12,13)
            h.record([{"slug":"app_a","database_bytes":None}],now)
            self.assertIsNone(h.read("app_a",now)["growth"]["1"])
    def test_cve_unknown_and_stale(self):
        row={"slug":"app_a","digest":"sha256:"+"a"*64,"status":"failed","counts":{}}
        self.assertEqual(normalize({"sampled_at":10,"apps":[row]},11)["apps"][0]["status"],"unknown")
        self.assertEqual(normalize({"sampled_at":10,"apps":[row]},90000)["status"],"stale")
    def test_cve_findings(self):
        row={"slug":"app_a","digest":"sha256:"+"a"*64,"status":"completed","counts":{"critical":0,"high":2,"medium":0,"low":0,"unknown":0}}
        self.assertEqual(normalize({"sampled_at":10,"apps":[row]},11)["apps"][0]["status"],"findings")
