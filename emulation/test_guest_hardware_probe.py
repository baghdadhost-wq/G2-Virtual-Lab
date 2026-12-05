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

    def test_cancel_gate(self):
        def log(r,mark):return b"\n".join(mark+json.dumps(x).encode() for x in r)
        base=log(ControllerTests().fixture(True),g.nc.MARK)
        records=[dict(phase=n,ack=n,fault=0,instructions=n*1000) for n in range(2,6)]
        self.assertTrue(g.assess_cancel(base+b"\n"+log(records,g.GUEST_MARK))["guest_mmio_verified"])
        with self.assertRaises(ValueError):g.assess_cancel(base+b"\n"+log(records[:-1],g.GUEST_MARK))
    def test_switch_gate(self):
        total=0;data=[]
        for n,rate in enumerate((10,167,10,167)):
            total+=rate*5000
            data.append(dict(sample=n,rate=rate,ready=42,ticks=5+n*5,fault=0,cfsr=0,hfsr=0,paused=True,instructions=total))
        def log():return b"\n".join(g.TICK_MARK+json.dumps(x).encode() for x in data)
        self.assertTrue(g.assess_switch(log())["single_process"])
        data[1]["instructions"]-=1
        with self.assertRaises(ValueError):g.assess_switch(log())
    def test_erase_gate(self):
        def log(r,mark):return b"\n".join(mark+json.dumps(x).encode() for x in r)
        base=log(ControllerTests().fixture(False)[:2],g.nc.MARK)
        commands=[dict(phase=n,ack=n,fault=0,instructions=n*1000) for n in range(2,14)]
        commands.insert(6,dict(status=64))
        states=[]
        for phase in ("pending","completed","reset","later"):
            starts,completions,busy,wel,nonff=(1,0,True,True,7) if phase=="pending" else (1,1,False,False,0) if phase=="completed" else (0,0,False,False,0)
            states.append(dict(phase=phase,starts=starts,completions=completions,busy=busy,wel=wel,sector_non_ff=nonff,neighbors=[17,34,51,68,85,102,119,136],guards=0,cfsr=0,hfsr=0))
        def result():return g.assess_erase(base+b"\n"+log(commands,g.GUEST_MARK)+b"\n"+log(states,b"G2_GUEST_ERASE "))
        self.assertEqual(result()["sector_bytes"],4096)
        states[-1]["neighbors"][0]=255
        with self.assertRaises(ValueError):result()

    def test_erase_cancel_gate(self):
        def log(r,mark):return b"\n".join(mark+json.dumps(x).encode() for x in r)
        base=log(ControllerTests().fixture(False)[:2],g.nc.MARK)
        commands=[dict(phase=n,ack=n,fault=0,instructions=n*1000) for n in range(2,14)]
        commands.insert(6,dict(status=64))
        states=[]
        for phase in ("pending","reset","later"):
            pending=phase=="pending"
            states.append(dict(phase=phase,starts=int(pending),completions=0,busy=pending,wel=pending,sector_non_ff=7,neighbors=[17,34,51,68,85,102,119,136],guards=0,cfsr=0,hfsr=0))
        def result():return g.assess_erase(base+b"\n"+log(commands,g.GUEST_MARK)+b"\n"+log(states,b"G2_GUEST_ERASE "),True)
        self.assertTrue(result()["cancel_pending_erase"])
        states[-1]["sector_non_ff"]=0
        with self.assertRaises(ValueError):result()
