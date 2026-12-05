import hashlib
import unittest
from emulation import native_frame as n
class NativeFrameTests(unittest.TestCase):
    def sample(self):
        p=bytes(i%16 for i in range(n.W*n.H))
        a={"schema":"blackwall-faceclaw-audit/1","profile":"faceclaw38-main-reset","evidence_level":"versioned","execution_provenance":"recorded","execution_passed":True,"semantic_checks_passed":True,"framebuffer_source":"native-record","full_boot_verified":False,"physical_device_verified":False,"frame":{"width":n.W,"height":n.H,"sha256":hashlib.sha256(p).hexdigest(),"nonzero":sum(v!=0 for v in p),"matches_stopped_sram":True},"stop":{"cfsr":0,"hfsr":0,"memory_violations":0,"guard_accesses":0}}
        t={"irq_entries":1,"handler_calls":1,"event_completed":1,"event_chunks":4,"stopped":True,"overflow":False}
        return p,a,t
    def test_valid(self):
        x=n.envelope(*self.sample());self.assertEqual(x["scope"]["lens_identity"],"unassigned");self.assertEqual(x["width"],576)
    def test_wrong_hash(self):
        p,a,t=self.sample();a["frame"]["sha256"]="0"*64
        with self.assertRaises(ValueError):n.envelope(p,a,t)
    def test_bad_event(self):
        p,a,t=self.sample();t["event_chunks"]=3
        with self.assertRaises(ValueError):n.envelope(p,a,t)
    def test_bad_provenance(self):
        p,a,t=self.sample();a["evidence_level"]="historical"
        with self.assertRaises(ValueError):n.envelope(p,a,t)
    def test_fault(self):
        p,a,t=self.sample();a["stop"]["hfsr"]=1
        with self.assertRaises(ValueError):n.envelope(p,a,t)
    def test_no_false_scope(self):
        p,a,t=self.sample();a["full_boot_verified"]=True
        with self.assertRaises(ValueError):n.envelope(p,a,t)
