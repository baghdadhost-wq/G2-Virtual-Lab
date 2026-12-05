import json
import struct
import unittest
from emulation import target_firmware as t

class TargetTests(unittest.TestCase):
    def raw(self):
        return struct.pack("<II",t.P["stack"],t.BASE+9)+bytes(48)
    def test_raw_identity(self):
        self.assertEqual(t.identity(self.raw())["bytes"],56)
        for b in [b"",struct.pack("<II",0,t.BASE+9)+bytes(16),struct.pack("<II",t.P["stack"],t.BASE+8)+bytes(16)]:
            with self.assertRaises(ValueError):t.identity(b)
    def test_anchor_mismatch(self):
        r=self.raw();c=bytearray(r);c[10]=1
        self.assertEqual(t.incompatible(r,c,[t.BASE+8,t.BASE+32]),[t.BASE+8])
        self.assertEqual(t.incompatible(r,r,[t.BASE+8]),[])
    def test_app_manifest(self):
        d={"baseSha256":"x","outputSha256":"y","patches":[]}
        self.assertEqual(t.app_patch("export const CFW_PATCH_SET: FirmwarePatchSet = "+json.dumps(d)+";\n"),d)
        with self.assertRaises(ValueError):t.app_patch("export const x = {};")
    def test_native_evidence_is_exact_and_fault_sensitive(self):
        meta=t.identity(self.raw())
        d=dict(loaded_sha256=meta["sha256"],held=True,paused=True,pc=t.P["hold_pc"],instructions=123,cfsr=0,hfsr=0,memory_violations=0,guard_accesses=0,observer_dropped=0)
        log=lambda x:t.MARKER+json.dumps(x)
        self.assertTrue(t.parse_result(log(d),meta)["passed"])
        for k,v in [("held",False),("paused",False),("pc",0),("cfsr",1),("instructions",0),("guard_accesses",1),("observer_dropped",1)]:
            self.assertFalse(t.parse_result(log(dict(d,**{k:v})),meta)["passed"])
        for value in [log(dict(d,loaded_sha256="wrong")),log(d)+"\n"+log(d),"G2_TARGET_STARTUP_ERROR\n"+log(d)]:
            with self.assertRaises(ValueError):t.parse_result(value,meta)
    def test_startup_rewrite_is_length_and_loaded_identity_only(self):
        startup="try:\n    memory_policy=BlackwallMemoryPolicy(m,m['sysbus.cpu'],m['sysbus.main'],m['sysbus.itcm'],3829832)\n    e.StartAll()\n    e.PauseAll()\n"
        r=t.startup_runtime(startup,t.identity(self.raw()))
        self.assertIn("m['sysbus.itcm'],56)",r)
        self.assertIn("mapped main identity mismatch",r)
        self.assertNotIn("SetRegister",r)
        self.assertNotIn("WriteDoubleWord",r)
        self.assertIn("G2_TARGET_PHASE mapped-hash",r)
        self.assertIn("G2_TARGET_PHASE paused-evidence",r)
        compile(r,"<startup>","exec")
        with self.assertRaises(ValueError):t.startup_runtime("try:\n    pass\n",t.identity(self.raw()))
if __name__=="__main__":unittest.main()
