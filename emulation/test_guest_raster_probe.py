import json,unittest
from emulation import guest_raster_probe as p
class GuestRasterTests(unittest.TestCase):
 def test_gate(self):
    x=dict(mailbox=[0x1234,1,0x40404040,1,1,1,0,2,1,0xa0a0a0a0,0x40404040],accepted=1,rejected=2,completed=1,lists=1,words=24,pending=False,raster_writes=1,pixels=[160]*4+[64]*4,cfsr=0,hfsr=0,paused=True,instructions=72)
    def row(x):return p.MARK+json.dumps(x).encode()
    self.assertEqual(p.assess(row(x)),x)
    for change in (dict(pixels=[160]*8),dict(raster_writes=0),dict(rejected=0),dict(hfsr=1)):
        with self.assertRaises(ValueError):p.assess(row(dict(x,**change)))
