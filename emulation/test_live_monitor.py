import struct
import unittest
from emulation import live_monitor as m
class MonitorTests(unittest.TestCase):
    def test_synthetic_guest_branch_and_literal(self):
        b=m.guest()
        self.assertEqual(len(b),24)
        self.assertEqual(struct.unpack("<II6HI",b),(0x2007fb00,0x438009,0x4902,0x6808,0x3001,0x6048,0xe7fb,0xbf00,0x20000000))
    def test_monitor_output_and_strict_reply(self):
        self.assertEqual(m.parse_values(b"\x1b[32m 0x00000012\x1b[0m\r"),18)
        for line in [b"sysbus ReadDoubleWord 0x20000004",b"0x12 log",b"0x100000000",b"noise"]:
            self.assertIsNone(m.parse_values(line))
        self.assertEqual(m.verify_reply(17,[18,0,0]),18)
        for r in [[18,1,0],[19,0,0],[18,0],[18,0,0,0]]:
            with self.assertRaises(ValueError):m.verify_reply(17,r)
    def test_input_and_command_surface(self):
        for x in [-1,0xffffffff,True,"0\nquit",1.5]:
            with self.assertRaises(ValueError):m.commands(x)
        self.assertIn("0x00000011",m.commands(17))
        self.assertEqual(len(m.commands(17).splitlines()),5)
        c=m.docker_command("/tmp/fixture","g2-live-test")
        self.assertIn("none",c);self.assertIn("ALL",c);self.assertIn("-i",c)
        self.assertNotIn("--privileged",c)
if __name__=="__main__":unittest.main()
