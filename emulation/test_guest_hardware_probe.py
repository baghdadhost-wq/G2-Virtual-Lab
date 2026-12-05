import json
import unittest
from emulation import guest_hardware_probe as g
from emulation.test_nor_controller_probe import ControllerTests
class GuestHardwareTests(unittest.TestCase):
    def test_nor_gate(self):
        def log(r,mark):return b"\n".join(mark+json.dumps(x).encode() for x in r)
        base=log(ControllerTests().fixture(False),g.nc.MARK)
        records=[dict(phase=n,ack=n,fault=0,instructions=n*1000) for n in range(2,8)]+[dict(status=64)]
        self.assertTrue(g.assess_nor(base+b"\n"+log(records,g.GUEST_MARK))["guest_mmio_verified"])
        records[2]["ack"]=0
        with self.assertRaises(ValueError):g.assess_nor(base+b"\n"+log(records,g.GUEST_MARK))
    def test_tick_gate(self):
        data=[dict(sample=n,ready=42,ticks=4+n*5,fault=0,cfsr=0,hfsr=0,paused=True,instructions=(n+1)*50000) for n in range(4)]
        def log():return b"\n".join(g.TICK_MARK+json.dumps(x).encode() for x in data)
        self.assertTrue(g.assess_tick(log(),10)["passed"])
        data[2]["ticks"]+=1
        with self.assertRaises(ValueError):g.assess_tick(log(),10)
