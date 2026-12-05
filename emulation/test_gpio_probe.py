import struct
import unittest
from emulation import gpio_probe as g

class GpioProbeTests(unittest.TestCase):
    def test_guest_literals(self):
        self.assertEqual(struct.unpack_from("<III",g.guest(),28),(0x40010414,0x20000000,0x40010404))
    def test_evidence(self):
        report=g.assess(b"0x91234567\n0x91234567\n0x08000001\n0x0\n0x0\n")
        self.assertTrue(report["passed"])
        self.assertFalse(report["physical_device_verified"])
    def test_wrong_input(self):
        with self.assertRaises(ValueError):g.assess(b"0x91234567\n0x0\n0x08000001\n0x0\n0x0\n")
    def test_fault(self):
        with self.assertRaises(ValueError):g.assess(b"0x91234567\n0x91234567\n0x08000001\n0x1\n0x0\n")
    def test_monitor_error(self):
        with self.assertRaises(ValueError):g.assess(b"Could not compile\n0x91234567\n0x91234567\n0x08000001\n0x0\n0x0\n")
