import contextlib
import hashlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from emulation import lab

class LabTests(unittest.TestCase):
    def fixture(self):
        data=struct.pack("<II",0x20001000,0x1009)+b"original synthetic test data"
        return data,{"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"sp":0x20001000,"reset":0x1009}
    def test_asset_verified(self):
        data,spec=self.fixture()
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"fixture.bin";p.write_bytes(data)
            self.assertEqual(lab.verify_asset(p,spec)["sha256"],spec["sha256"])
    def test_wrong_size(self):
        data,spec=self.fixture()
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"fixture.bin";p.write_bytes(data[:-1])
            with self.assertRaisesRegex(ValueError,"size"):lab.verify_asset(p,spec)
    def test_wrong_hash(self):
        data,spec=self.fixture()
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"fixture.bin";p.write_bytes(data[:-1]+b"x")
            with self.assertRaisesRegex(ValueError,"SHA"):lab.verify_asset(p,spec)
    def test_wrong_vector(self):
        data,spec=self.fixture();spec["reset"]=0x2001
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"fixture.bin";p.write_bytes(data)
            with self.assertRaisesRegex(ValueError,"vector"):lab.verify_asset(p,spec)
    def test_missing_asset(self):
        with self.assertRaisesRegex(ValueError,"missing"):lab.verify_asset("/nonexistent-g2-input",{})
    def test_private_path_rejects_repository(self):
        with self.assertRaisesRegex(ValueError,"outside"):lab.external(lab.ROOT/"firmware/input.bin")
    def test_private_path_outside_accepted(self):
        with tempfile.TemporaryDirectory() as folder:self.assertEqual(lab.external(folder),Path(folder).resolve())
    def test_missing_inputs_blocked_not_passed(self):
        output=io.StringIO()
        with contextlib.redirect_stdout(output):result=lab.preflight(None,None)
        self.assertEqual(result,2);self.assertEqual(json.loads(output.getvalue())["status"],"blocked")
    def profile(self):
        return {"schema":2,"profile_id":"stock24-original-boot-screen-v1","image_id":lab.PINS["renode"]["image_id"],"assets":{k:dict(lab.PINS["stock"][k]) for k in ("boot","main")}}
    def test_profile_pins(self):lab.verify_profile(self.profile())
    def test_profile_mismatch(self):
        p=self.profile();p["assets"]["main"]["reset"]+=2
        with self.assertRaisesRegex(ValueError,"pin mismatch"):lab.verify_profile(p)
    def test_program_vectors_and_thumb_instructions(self):
        p=lab.synthetic_program()
        self.assertEqual(len(p),24);self.assertEqual(struct.unpack("<II",p[:8]),(0x2007fb00,0x438009))
        self.assertEqual(struct.unpack("<I",p[-4:])[0],0x20000000)
        self.assertEqual(struct.unpack("<H",p[10:12])[0],0x4902)
    def test_good_monitor_output(self):lab.verify_smoke_output("0x0000002A\n0x00000055\n0x00000000\n0x00000000\n")
    def test_fault_not_passed(self):
        with self.assertRaisesRegex(ValueError,"evidence"):lab.verify_smoke_output("0x2a\n0x55\n0x1\n0x0\n")
    def test_container_network_and_privilege_limits(self):
        c=lab.smoke_command("/tmp/test");self.assertIn("none",c);self.assertIn("ALL",c);self.assertNotIn("--privileged",c);self.assertIn("never",c)

if __name__=="__main__":unittest.main()
