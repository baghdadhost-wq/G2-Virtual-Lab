import copy
import unittest
from emulation import target_display as d
class DisplayTests(unittest.TestCase):
    def fixture(self):
        frame=bytes([1,2])+bytes(d.W*d.H-2);sram=frame+bytes(d.SRAM_SIZE-len(frame));mapped=b"example"
        boot=dict(callback=dict(stopped=True,pc=4478612),pc=12,ticks=99,frame=True,gpu_rejections=0,gpu_fault="",instructions=100,frame_serial=2,nonzero=2)
        touch=dict(stopped=True,overflow=False,pc=12,ticks=99,irq_entries=1,handler_calls=1,event_completed=1,event_chunks=4,cfsr=0,hfsr=0,memory_violations=0,guards=[dict(name=x,accesses=0) for x in d.t.GUARDS])
        rec=dict(address=d.SRAM_BASE,size=d.W*d.H,pc=12,instructions=100,paused=True,frame_serial=2)
        meta=dict(bytes=len(mapped),sha256=d.t.digest(mapped));profile=dict(wake=dict(ui=dict(return_site=4478612)))
        return [boot,touch,rec,frame,sram,mapped,meta,profile]
    def test_real_evidence_requires_all_checks(self):
        args=self.fixture()
        self.assertTrue(d.assess(*args)["passed"])
        for idx,key,value in [(0,"gpu_rejections",1),(0,"nonzero",3),(1,"cfsr",1),(1,"event_chunks",3),(1,"guards",[]),(2,"paused",False),(2,"address",0),(2,"frame_serial",3)]:
            a=copy.deepcopy(args);a[idx][key]=value;self.assertFalse(d.assess(*a)["passed"],key)
        a=self.fixture();a[4]=bytes(d.SRAM_SIZE);self.assertFalse(d.assess(*a)["passed"])
        a=self.fixture();a[5]=b"changed";self.assertFalse(d.assess(*a)["passed"])
    def test_reserved_guard_is_mandatory_and_zero(self):
        args=self.fixture()
        self.assertFalse(d.assess(*args,strict_memory=True)["passed"])
        for value in (1,False,None,-1):
            args[2]["reserved_accesses"]=value
            self.assertFalse(d.assess(*args,strict_memory=True)["passed"])
        args[2]["reserved_accesses"]=0
        result=d.assess(*args,strict_memory=True)
        self.assertTrue(result["passed"])
        self.assertEqual(result["checks_total"],11)
    def test_rewrite_anchors_fail_closed(self):
        self.assertEqual(d.replace_once("x mark y","mark","new"),"x new y")
        for s in ["none","mark mark"]:
            with self.assertRaises(ValueError):d.replace_once(s,"mark","new")
        self.assertEqual(len(d.EXPECTED_CHANGES),9)
if __name__=="__main__":unittest.main()
