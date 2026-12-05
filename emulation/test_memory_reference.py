import unittest
from emulation import memory_reference as m

BASE = (b"itcm: Memory.MappedMemory @ sysbus 0x0\n    size: 0x40000\n"
        b"sram: Memory.MappedMemory @ sysbus 0x20000000\n    size: 0x80000\n"
        b"system_sram: Memory.MappedMemory @ sysbus 0x20080000\n    size: 0x300000\n")
class MemoryReferenceTests(unittest.TestCase):
    def test_reference(self):
        r = m.inspect_board(BASE + m.EXTRA)
        self.assertTrue(r["canonical_ram_matches"])
        self.assertEqual(r["reference_ram_bytes"], 3932160)
        self.assertEqual(r["reserved_mapped_memory"], ["activationWork"])
    def test_diagnostic_changes_only_one_region(self):
        raw = BASE + m.EXTRA
        original = {"board.repl": raw, "run.py": b"unchanged"}
        changed, evidence = m.strict_probe(original)
        self.assertEqual(changed["run.py"], original["run.py"])
        self.assertEqual(original["board.repl"], raw)
        self.assertEqual(changed["board.repl"], BASE + m.GUARD)
        self.assertEqual(evidence["removed_writable_bytes"], 65536)
        self.assertEqual(m.inspect_board(changed["board.repl"])["reserved_mapped_memory"], [])
    def test_unexpected_ram_rejected(self):
        with self.assertRaisesRegex(ValueError, "unexpected"):
            m.strict_probe({"board.repl": BASE.replace(b"0x300000", b"0x400000") + m.EXTRA})
    def test_second_reserved_mapping_rejected(self):
        with self.assertRaisesRegex(ValueError, "unexpected"):
            m.strict_probe({"board.repl": BASE + m.EXTRA + b"extra: Memory.MappedMemory @ sysbus 0x22000000\n    size: 0x1000\n"})
    def test_missing_anchor_rejected(self):
        with self.assertRaisesRegex(ValueError, "anchor"):
            m.strict_probe({"board.repl": BASE + m.EXTRA.replace(b"size: 0x10000", b"size: 0x20000")})
    def test_reserved_overlap_not_only_start(self):
        r = m.inspect_board(BASE + b"straddle: Memory.MappedMemory @ sysbus 0x2037f000\n    size: 0x2000\n")
        self.assertEqual(r["reserved_mapped_memory"], ["straddle"])
