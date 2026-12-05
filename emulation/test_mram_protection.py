import unittest
from emulation import mram_protection as m
class MramProtectionTests(unittest.TestCase):
    def fixture(self,target,width):
        return dict(violations=1,rejected_writes=1,programmed_bytes=0,rom_calls=0,changed_bytes=0,
                    target=target,cfsr=0,hfsr=0,whole_mram_unchanged=True,hardware_accessed=False,
                    store=width,after_sha256=m.EXPECTED_SHA)
    def test_six_reviewed_cases(self):
        self.assertEqual(len(set(m.CASES)),6)
        for target,width in m.CASES:
            self.assertTrue(m.assess(self.fixture(target,width),target,width)["passed"])
    def test_failed_or_incomplete_evidence(self):
        target,width=m.CASES[0]
        for changes in (dict(changed_bytes=1),dict(whole_mram_unchanged=False),dict(rom_calls=1),
                        dict(programmed_bytes=4),dict(rejected_writes=True),dict(after_sha256="0"*64),
                        dict(cfsr=1),dict(hardware_accessed=True),dict(store="half")):
            with self.assertRaises(ValueError):m.assess(dict(self.fixture(target,width),**changes),target,width)
        with self.assertRaises(ValueError):m.assess({},target,width)
        with self.assertRaises(ValueError):m.assess(self.fixture(0,"word"),0,"word")
