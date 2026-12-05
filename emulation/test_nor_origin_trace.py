import unittest
from emulation import nor_origin_trace as t
class OriginTraceTests(unittest.TestCase):
    def test_bounds(self):
        self.assertTrue(t.assess(dict(words=2,bytes=5,non_erased=1),True)["restored_non_erased_guest_read_verified"])
        self.assertFalse(t.assess(dict(words=2,bytes=5,non_erased=0),True)["restored_non_erased_guest_read_verified"])
        for r in (dict(words=2,bytes=9,non_erased=1),dict(words=2,bytes=5,non_erased=6),dict(words=True,bytes=1,non_erased=0)):
            with self.assertRaises(ValueError):t.assess(r,True)
        with self.assertRaises(ValueError):t.assess(dict(words=1,bytes=1,non_erased=1),False)
    def test_reversible(self):
        raw=b"public void LoadCommittedImage(byte[] image)\n"+b"\n".join(old for old,new in t.PATCHES)
        revised=t.derive(raw)
        self.assertIn(b"OriginNonErasedBytes",revised)
        with self.assertRaises(ValueError):t.derive(raw+raw)
