import json
import struct
import unittest
import tempfile
from pathlib import Path
import sys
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
        d=dict(mapped_bytes=meta["bytes"],held=True,paused=True,pc=t.P["hold_pc"],instructions=123,cfsr=0,hfsr=0,memory_violations=0,guard_accesses=0,observer_dropped=0)
        log=lambda x:t.MARKER+json.dumps(x)
        self.assertTrue(t.parse_result(log(d),meta,self.raw())["passed"])
        for k,v in [("held",False),("paused",False),("pc",0),("cfsr",1),("instructions",0),("guard_accesses",1),("observer_dropped",1)]:
            self.assertFalse(t.parse_result(log(dict(d,**{k:v})),meta,self.raw())["passed"])
        for value in [log(dict(d,mapped_bytes=1)),log(d)+"\n"+log(d),"G2_TARGET_STARTUP_ERROR\n"+log(d)]:
            with self.assertRaises(ValueError):t.parse_result(value,meta,self.raw())
        with self.assertRaises(ValueError):t.parse_result(log(d),meta,self.raw()[:-1]+b"x")
    def test_startup_rewrite_is_length_and_loaded_identity_only(self):
        startup="try:\n    memory_policy=BlackwallMemoryPolicy(m,m['sysbus.cpu'],m['sysbus.main'],m['sysbus.itcm'],3829832)\n    e.StartAll()\n    e.PauseAll()\n"
        r=t.startup_runtime(startup,t.identity(self.raw()))
        self.assertIn("m['sysbus.itcm'],56)",r)
        self.assertIn("mapped-main.bin",r)
        self.assertNotIn("System.Security.Cryptography",r)
        self.assertNotIn("SetRegister",r)
        self.assertNotIn("WriteDoubleWord",r)
        self.assertIn("G2_TARGET_PHASE mapped-hash",r)
        self.assertIn("G2_TARGET_PHASE paused-evidence",r)
        self.assertLess(r.index("e.StartAll()"),r.index("bus.ReadBytes"))
        self.assertIn("mapped read changed stopped CPU",r)
        compile(r,"<startup>","exec")
        with self.assertRaises(ValueError):t.startup_runtime("try:\n    pass\n",t.identity(self.raw()))
    def test_native_console_pipe_stays_open_until_child_exits(self):
        code="import select,sys; assert not select.select([sys.stdin],[],[],.1)[0]; print('console-open')"
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);log=root/"native.log"
            self.assertEqual(t.native_console_run([sys.executable,"-c",code],root,log,3),0)
            self.assertEqual(log.read_text().strip(),"console-open")
    def test_display_profile_never_approves_other_image(self):
        raw=struct.pack("<II",t.P["stack"],t.BASE+9)+bytes(1024)
        profile={"main_sha256":t.digest(raw),"wake":{"raw_sha256":t.digest(raw)}}
        profile["points"]={"code-"+str(i):t.BASE+16+i*16 for i in range(50)}
        runtime="for tag,address in [(60,0x438010),(61,0x438020),(62,0x438030),(63,0x438040),(64,0x438050)]:trace.Watch(tag,address)"
        model={"touch-profile.json":json.dumps(profile).encode(),"run.py":runtime.encode()}
        same=t.display_profile_audit(model,raw,raw)
        self.assertEqual(same["points"],55)
        self.assertTrue(same["all_anchors_equal"])
        self.assertFalse(same["candidate_profile_approved"])
        changed=bytearray(raw);changed[16]=1
        result=t.display_profile_audit(model,raw,bytes(changed))
        self.assertFalse(result["all_anchors_equal"])
        self.assertEqual(result["changed"],[{"point":"runtime.hook-60","address":"0x438010"},{"point":"touch.points.code-0","address":"0x438010"}])
        self.assertFalse(result["native_display_tested"])
        with self.assertRaises(ValueError):t.display_profile_audit(model,raw[1:],raw)
if __name__=="__main__":unittest.main()
