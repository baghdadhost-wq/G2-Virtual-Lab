import unittest
from emulation import batch_gap_audit as a
class GapTests(unittest.TestCase):
    def test_security(self):
        self.assertEqual(a.security_inventory(b"// SAU\nIDAU = value\nsecureState = false\nunsafe\n"),[2,3])
    def test_fail_closed(self):
        with self.assertRaises(ValueError):a.classify(dict(address_attribute_differences=[dict(owner="unknown",key="x")]))
        with self.assertRaises(ValueError):a.classify(dict(address_attribute_differences=[]))
    def test_classification(self):
        rows=[dict(owner=k,key=str(n)) for n,k in enumerate(list(a.OWNERS)*3)][:23]
        self.assertEqual(sum(len(v["attributes"]) for v in a.classify(dict(address_attribute_differences=rows)).values()),23)
