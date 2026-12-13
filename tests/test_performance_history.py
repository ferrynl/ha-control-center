import unittest
from control_center.performance_history import PerformanceHistory

class HistoryTests(unittest.TestCase):
    def test_limit_and_order(self):
        h=PerformanceHistory(2)
        for i in range(3):
            h.record({"checked_at":str(i),"cpu":i})
        self.assertEqual([x["cpu"] for x in h.read()],[1,2])
    def test_missing_is_not_zero(self):
        h=PerformanceHistory()
        h.record({"checked_at":"a","cpu":0,"ram":{"percent":float("nan")},"swap":None})
        self.assertEqual(h.read()[0],{"checked_at":"a","cpu":0,"ram":None,"swap":None})
    def test_read_does_not_mutate_history(self):
        h=PerformanceHistory()
        h.record({"checked_at":"a","cpu":12})
        h.read()[0]["cpu"]=90
        self.assertEqual(h.read()[0]["cpu"],12)
