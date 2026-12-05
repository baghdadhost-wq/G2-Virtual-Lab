import json
import unittest
from emulation import guest_nor_restart as r
class RestartTests(unittest.TestCase):
    def test_read_gate(self):
        row=dict(phase="read",paused=True,loaded=True,words=[0x06050403,7,0x0201],reads=2,bytes=7,starts=0,completions=0,rx=0,fault=0,cfsr=0,hfsr=0,guards=0,instructions=5000)
        def log():return r.MARK+json.dumps(row).encode()
        self.assertEqual(r.assess_read(log())["bytes"],7)
        row["words"][0]=0xffffffff
        with self.assertRaises(ValueError):r.assess_read(log())
    def test_full_images(self):
        a=r.expected()
        self.assertEqual(sum(map(len,a.values())),12582912)
        self.assertEqual(len(r.assess_images(a,a)),2)
        b=dict(a);b["primary.bin"]=b"\xff"*len(a["primary.bin"])
        with self.assertRaises(ValueError):r.assess_images(a,b)
