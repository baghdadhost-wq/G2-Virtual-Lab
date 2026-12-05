import json
import unittest
from emulation import timing_probe as t
class TimingTests(unittest.TestCase):
    def test_budget(self):
        def log(delta):
            return b"\n".join(t.MARK+json.dumps(dict(instructions=i,paused=True,cfsr=0,hfsr=0)).encode() for i in (10000,10000+delta))
        self.assertEqual(t.assess(log(10000),10)["delta"],10000)
        self.assertEqual(t.assess(log(167000),167)["delta"],167000)
        with self.assertRaises(ValueError):t.assess(log(10000),167)
