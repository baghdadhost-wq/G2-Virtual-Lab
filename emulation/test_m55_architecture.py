import copy
import unittest
from emulation import m55_architecture as m
class ArchitectureTests(unittest.TestCase):
    def fixture(self):
        return dict(passed=True,apollo510_peripherals_verified=False,stock_firmware_boot_verified=False,
                    hardware_validated=False,installable=False,elf_sha256="a"*64,
                    cases={"cortex-m55":dict(expected_behavior_observed=True,mailbox=m.M55.copy()),
                           "cortex-m4f":dict(expected_behavior_observed=True,mailbox=[0]*7+[6]+[0]*8)})
    def test_gate(self):
        self.assertTrue(m.assess(self.fixture())["passed"])
        for cpu in ("cortex-m55","cortex-m4f"):
            r=self.fixture();r["cases"][cpu]["mailbox"][7]=1
            with self.assertRaises(ValueError):m.assess(r)
        r=self.fixture();r["hardware_validated"]=True
        with self.assertRaises(ValueError):m.assess(r)
        r=self.fixture();r["cases"]["cortex-m55"]["mailbox"][13]=True
        with self.assertRaises(ValueError):m.assess(r)
