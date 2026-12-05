import unittest
from emulation import parallel_stage_probe as p
class ParallelStageTests(unittest.TestCase):
    def test_all_lanes(self):
        self.assertEqual({x[0] for x in p.CASES.values()},{"S02","S03","S04","S05","S06"})
    def test_no_silent_success(self):
        for case in p.CASES:
            with self.assertRaises(ValueError):p.validate(case,{"passed":False})
    def test_gpu(self):
        good=dict(passed=True,checks=dict(packing=1,texture=1),hardware_validated=False)
        self.assertEqual(p.validate("gpu",good)["checks"]["packing"],1)
        good["hardware_validated"]=True
        with self.assertRaises(ValueError):p.validate("gpu",good)
    def test_adaptation(self):
        old="/opt/homebrew/opt/llvm@21/bin/clang /opt/homebrew/opt/lld@21/bin/ld.lld"
        self.assertEqual(p.adapt(old,"reset-aware","clang","lld","image"),"clang lld")
        with self.assertRaises(ValueError):p.adapt("unknown","reset-aware","clang","lld","image")
