import unittest
from emulation import faceclaw as f
class FaceclawAuditTests(unittest.TestCase):
    def fixture(self):
        return {"schema":"blackwall-faceclaw-audit/1","profile":"faceclaw38-main-reset","evidence_level":"versioned","execution_provenance":"recorded","execution_passed":True,"semantic_checks_passed":True,"framebuffer_source":"native-record","frame":{"width":576,"height":288,"nonzero":1,"matches_stopped_sram":True},"stop":{"guard_accesses":0,"cfsr":0,"hfsr":0,"memory_violations":0},"full_boot_verified":False,"physical_device_verified":False}
    def test_valid_summary(self):self.assertTrue(f.audit_summary(self.fixture())["passed"])
    def test_historical_rejected(self):
        a=self.fixture();a["evidence_level"]="historical";self.assertFalse(f.audit_summary(a)["passed"])
    def test_wrong_frame_rejected(self):
        a=self.fixture();a["frame"]["matches_stopped_sram"]=False;self.assertFalse(f.audit_summary(a)["passed"])
    def test_fault_rejected(self):
        a=self.fixture();a["stop"]["cfsr"]=1;self.assertFalse(f.audit_summary(a)["passed"])
    def test_full_boot_claim_rejected(self):
        a=self.fixture();a["full_boot_verified"]=True;self.assertFalse(f.audit_summary(a)["passed"])
    def test_no_raw_data_in_summary(self):
        a=self.fixture();a["raw"]="private";a["frame"]["sha256"]="private";s=f.audit_summary(a);self.assertNotIn("raw",s);self.assertNotIn("frame",s)
    def test_pin_vector(self):self.assertEqual(f.P["reset"],0x601a3f)
if __name__=="__main__":unittest.main()
