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

    def test_negative_guest_literals(self):
        for operation in (0x6808,0x6008):
            data=g.negative_guest(operation)
            self.assertEqual(struct.unpack_from("<II",data,32),(0x40010414,0x20000000))
            self.assertEqual(struct.unpack_from("<H",data,22)[0],operation)
    def test_negative_evidence(self):
        import json
        def log(**changes):
            data=dict(rejected_reads=1,rejected_writes=0,sentinel=0,instructions=100,pre_instructions=100,ready=42,flag=1,paused=True)
            data.update(changes)
            return b"This machine has aborted\n"+g.NEG_MARKER+json.dumps(data).encode()+b"\n"
        for case in ("unknown","partial","reset"):
            self.assertTrue(g.assess_negative(log(),case)["passed"])
        self.assertTrue(g.assess_negative(log(rejected_reads=0,rejected_writes=1),"write")["passed"])
        for changes in (dict(sentinel=85),dict(rejected_reads=0),dict(instructions=0),dict(pre_instructions=0),dict(ready=0),dict(flag=0),dict(rejected_reads=True),dict(paused=False)):
            with self.assertRaises(ValueError):g.assess_negative(log(**changes),"unknown")
        for output in (b"",log()+log(),b"Could not compile\n"+log(),b"Out of memory.\n"+log(),log().replace(b"This machine has aborted\n",b"")):
            with self.assertRaises(ValueError):g.assess_negative(output,"unknown")
