import unittest
from emulation import ram_alias_probe as a
class AliasTests(unittest.TestCase):
    def test_mapping(self):
        self.assertIn("sysbus 0x00000000; sysbus 0x10000000",a.board())
        self.assertIn("sysbus 0x20000000; sysbus 0x30000000",a.board())
        self.assertEqual(a.board().count("Memory.MappedMemory"),a.rb.board().count("Memory.MappedMemory"))
    def test_evidence(self):
        log=lambda v:"".join(f"0x{x:08x}\n" for x in v).encode()
        self.assertTrue(a.assess(log(a.expected()))["passed"])
        for i in range(len(a.expected())):
            vals=a.expected();vals[i]^=1
            with self.assertRaises(ValueError):a.assess(log(vals))
