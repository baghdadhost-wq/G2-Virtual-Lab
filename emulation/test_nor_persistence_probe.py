import json
import unittest
from emulation import nor_persistence_probe as n
class NorPersistenceTests(unittest.TestCase):
    def test_exact_images(self):
        data=n.expected()
        self.assertEqual(len(n.assess_images(data,data)),2)
        for name in n.NAMES:
            bad=dict(data);bad[name]=b"\xff"*4096
            with self.assertRaises(ValueError):n.assess_images(data,bad)
        with self.assertRaises(ValueError):n.assess_images({},data)
    def test_phase(self):
        d=dict(phase="write",windows=2,bytes=8192,passed=True)
        log=lambda x:n.TAG+json.dumps(x).encode()+b"\n"
        n.assess_phase(log(d),"write")
        for k,v in (("phase","read"),("bytes",8191),("passed",False),("windows",True)):
            with self.assertRaises(ValueError):n.assess_phase(log(dict(d,**{k:v})),"write")
        with self.assertRaises(ValueError):n.assess_phase(log(d)+log(d),"write")
    def test_candidate_extent(self):
        raw=b"prefix\n"+n.nw.START+b"\n    {\n        public void LoadCommittedImage(byte[] image){}\n    }\n}\n"
        self.assertTrue(n.candidate_class(raw).endswith(b"    }"))
        with self.assertRaises(ValueError):n.candidate_class(raw+b"extra")
