import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from control_center.performance import memory,cpu_ticks,cpu_percent

class PerformanceTests(unittest.TestCase):
    def test_memory_and_no_swap(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"mem"
            p.write_text("MemTotal: 1000 kB\nMemAvailable: 250 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n")
            result=memory(p)
            self.assertEqual(result["ram"]["percent"],75)
            self.assertEqual(result["swap"]["total_bytes"],0)
            self.assertIsNone(result["swap"]["percent"])
    def test_missing_memory(self):
        with TemporaryDirectory() as d:
            self.assertIsNone(memory(Path(d)/"missing")["ram"]["used_bytes"])
    def test_cpu_delta_and_reset(self):
        self.assertEqual(cpu_percent((100,40),(200,65)),75)
        self.assertIsNone(cpu_percent((200,65),(100,40)))
        self.assertIsNone(cpu_percent((100,40),(100,40)))
    def test_guest_ticks_not_double_counted(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"stat"
            p.write_text("cpu 10 2 3 40 5 1 1 0 7 8\n")
            self.assertEqual(cpu_ticks(p),(62,45))
