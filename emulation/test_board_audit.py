import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from emulation import board_audit as audit

A = b"cpu: CPU.CortexM @ sysbus\n    cpuType: cortex-m55\nsram: Memory.MappedMemory @ sysbus 0x20000000\n    size: 0x80000\n"
B = A.replace(b"0x80000", b"0x800000")

class BoardAuditTests(unittest.TestCase):
    def test_equal_does_not_prove_physical_parity(self):
        report = audit.compare(A, A)
        self.assertTrue(report["declarations_equal"])
        self.assertEqual(report["physical_parity"], "unverified")
        self.assertEqual(report["shared_board_qualification"], "blocked")
    def test_expanded_ram_detected(self):
        report = audit.compare(A, B)
        self.assertEqual(report["changed_declarations"], ["sram"])
        self.assertEqual(report["stock_mapped_regions"]["sram"]["bytes"], 524288)
        self.assertEqual(report["faceclaw_mapped_regions"]["sram"]["bytes"], 8388608)
        self.assertFalse(report["declarations_equal"])
    def test_missing_device_detected(self):
        report = audit.compare(A, A.split(b"sram:")[0])
        self.assertEqual(report["stock_only"], ["sram"])
    def test_attribute_change_detected(self):
        self.assertEqual(audit.compare(A, A.replace(b"m55", b"m33"))["changed_declarations"], ["cpu"])
    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit.blocks(A+A)
    def test_unsupported_region_size_rejected(self):
        with self.assertRaisesRegex(ValueError, "size"):
            audit.compare(A, A.replace(b"size: 0x80000", b"size: unknown"))
    def test_blob_exact_bytes_and_missing_input(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            pins = {"stock24": audit.git_blob_sha(A), "faceclaw38": audit.git_blob_sha(B)}
            for name, data in (("stock24", A), ("faceclaw38", B)):
                p = root / "models" / name / "board.repl"
                p.parent.mkdir(parents=True)
                p.write_bytes(data)
            with patch.object(audit, "BOARD_PINS", pins):
                self.assertFalse(audit.audit_checkout(root)["declarations_equal"])
                p.write_bytes(B+b"\n")
                with self.assertRaisesRegex(ValueError, "identity mismatch"):
                    audit.audit_checkout(root)
                p.unlink()
                with self.assertRaisesRegex(ValueError, "missing"):
                    audit.audit_checkout(root)
