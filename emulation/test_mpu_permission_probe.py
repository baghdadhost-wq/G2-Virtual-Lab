import unittest
from emulation import mpu_permission_probe as m
class MpuTests(unittest.TestCase):
    def test_control_and_fault(self):
        rw=[0x600d,5,m.OLD,0x51,0,0,0,0,m.NEW,8,m.NEW,0,0]
        ro=[0xfa17,5,m.OLD,0x51,4,0x82,0,m.TARGET,m.OLD,8,m.OLD,0x82,0]
        self.assertTrue(m.assess(rw,False)["passed"])
        self.assertTrue(m.assess(ro,True)["passed"])
        with self.assertRaises(ValueError):m.assess(rw,True)
        for i in range(len(ro)):
            bad=ro.copy();bad[i]=0 if i==9 else bad[i]^1
            with self.assertRaises(ValueError):m.assess(bad,True)

    def test_execute_control_and_fault(self):
        allow=[0x600d,5,m.CODE,0x51,0,0,0,0,42,8,m.CODE,0,0]
        deny=[0xfa17,5,m.CODE,0x51,4,1,0,0,0,8,m.CODE,1,0]
        self.assertTrue(m.assess_execute(allow,False)["passed"])
        self.assertTrue(m.assess_execute(deny,True)["passed"])
        with self.assertRaises(ValueError):m.assess_execute(allow,True)
        for i in range(len(deny)):
            if i==7:continue # MMFAR not valid for IACCVIOL
            bad=deny.copy();bad[i]=0 if i==9 else bad[i]^1
            with self.assertRaises(ValueError):m.assess_execute(bad,True)
        deny[7]=0x12345678
        self.assertTrue(m.assess_execute(deny,True)["passed"])

    def test_privilege_control_and_fault(self):
        rw=[0x600d,5,m.OLD,0x51,0,0,0,0,m.NEW,8,m.NEW,0,0]
        ro=[0xfa17,5,m.OLD,0x51,4,0x82,0,m.TARGET,m.OLD,8,m.OLD,0x82,0]
        self.assertTrue(m.assess_privilege(rw,False)["passed"])
        self.assertTrue(m.assess_privilege(ro,True)["passed"])
        for i in (3,9):
            bad=ro.copy();bad[i]=0x50 if i==3 else 3
            with self.assertRaises(ValueError):m.assess_privilege(bad,True)
        with self.assertRaises(ValueError):m.assess_privilege(rw,True)
