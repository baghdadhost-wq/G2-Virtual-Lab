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

    def test_new_cases(self):
        for case in ("pmic-gpio","uart2-rx"):
            self.assertEqual(p.validate(case,dict(passed=True,count=2,checks=["a","b"]))["checks"],2)
            with self.assertRaises(ValueError):p.validate(case,dict(passed=True,count=2,checks=["a"]))
        expected={name:dict(passed=True,expected={"count":1},observed={"count":1}) for name in ("counter-only","lfrc-div1k","lfrc-div16k","counter-wrap")}
        self.assertEqual(p.validate("watchdog-extended",dict(passed=True,cases=expected,hardware_validated=False))["cases"],4)
        expected["counter-wrap"]["observed"]["count"]=0
        with self.assertRaises(ValueError):p.validate("watchdog-extended",dict(passed=True,cases=expected,hardware_validated=False))
