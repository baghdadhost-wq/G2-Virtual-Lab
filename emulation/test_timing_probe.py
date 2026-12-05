import json
import struct
import unittest
from emulation import timing_probe as t
class TimingTests(unittest.TestCase):
    def test_budget(self):
        def log(delta,progress=None):
            if progress is None:progress=delta//3
            return b"\n".join(t.MARK+json.dumps(dict(instructions=i,progress=v,paused=True,cfsr=0,hfsr=0)).encode() for i,v in ((10000,3333),(10000+delta,3333+progress)))
        self.assertEqual(t.assess(log(10000),10)["delta"],10000)
        self.assertEqual(t.assess(log(167000),167)["delta"],167000)
        with self.assertRaises(ValueError):t.assess(log(10000),167)
        with self.assertRaises(ValueError):t.assess(log(10000,0),10)
        with self.assertRaises(ValueError):t.assess(log(10000,333),10)
    def test_active_guest(self):
        sp,pc,*ops=struct.unpack("<II6HI",t.program())
        self.assertEqual((sp,pc),(0x2007fb00,0x438009))
        self.assertEqual(ops,[0x4902,0x2000,0x3001,0x6008,0xe7fc,0xbf00,0x20000100])
