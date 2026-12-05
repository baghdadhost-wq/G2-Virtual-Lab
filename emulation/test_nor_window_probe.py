import json
import unittest
from emulation import nor_window_probe as n
class NorWindowTests(unittest.TestCase):
    def records(self):
        a=dict(passed=True,count=31,checks=["reset-preserves-bytes","split-program-no-partial-change","split-erase-no-partial-change"]+["check"]*28)
        b=dict(passed=True,count=6,checks=["first-program","second-program","and-only","ones-do-not-restore","committed-reset-retains","erase-restores"])
        return a,b
    def log(self,a,b):
        return n.MARKER+json.dumps(a).encode()+b"\n"+n.EXTRA_MARKER+json.dumps(b).encode()+b"\n"
    def test_gate(self):
        a,b=self.records();self.assertTrue(n.assess(self.log(a,b))["passed"])
        for key,value in (("passed",False),("count",30),("checks",[])):
            with self.assertRaises(ValueError):n.assess(self.log(dict(a,**{key:value}),b))
        with self.assertRaises(ValueError):n.assess(self.log(a,dict(b,checks=b["checks"][::-1])))
        with self.assertRaises(ValueError):n.assess(self.log(a,b)+b"This machine has aborted")
    def test_source_extraction(self):
        raw=b"prefix\n"+n.START+b"\n    {\n        // body\n    }\n}\n\nnamespace Next { }"
        self.assertEqual(n.storage_class(raw),n.START+b"\n    {\n        // body\n    }")
        self.assertEqual(n.driver(b"DRIVER='BLACKWALL_NOR_ADDITIONAL_UNIT test'"),"BLACKWALL_NOR_ADDITIONAL_UNIT test")
        with self.assertRaises(ValueError):n.storage_class(b"")
        with self.assertRaises(ValueError):n.driver(b"DRIVER='unknown'")
