import unittest,json
from emulation import guest_ring_probe as p
class GuestRingTests(unittest.TestCase):
    def test_gate(self):
        x=dict(mailbox=[0x1234,1,0,1,1,1,0,2,1],accepted=1,rejected=2,completed=1,lists=1,words=4,pending=False,raster_writes=0,cfsr=0,hfsr=0,paused=True,instructions=99)
        def blob(x):return p.MARK+json.dumps(x).encode()
        self.assertEqual(p.assess(blob(x)),x)
        for change in (dict(instructions=0),dict(rejected=1),dict(cfsr=1),dict(raster_writes=1),dict(mailbox=[0]*9)):
            with self.assertRaises(ValueError):p.assess(blob(dict(x,**change)))
        with self.assertRaises(ValueError):p.assess(b"")
