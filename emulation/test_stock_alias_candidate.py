import unittest
from emulation import stock_alias_candidate as a
class AliasCandidateTests(unittest.TestCase):
    def test_exact_changes(self):
        raw=b"itcm: Memory.MappedMemory @ sysbus 0x00000000\n    size: 0x40000\nsram: Memory.MappedMemory @ sysbus 0x20000000\n    size: 0x80000\n"
        new=a.derive_board(raw)
        self.assertIn(b"sysbus 0x00000000; sysbus 0x10000000",new)
        self.assertIn(b"sysbus 0x20000000; sysbus 0x30000000",new)
        self.assertEqual(raw.count(b"Memory.MappedMemory"),new.count(b"Memory.MappedMemory"))
        with self.assertRaises(ValueError):a.derive_board(new)
        with self.assertRaises(ValueError):a.derive_board(raw.replace(b"0x80000",b"0x90000"))
