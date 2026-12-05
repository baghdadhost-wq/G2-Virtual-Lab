import struct
import unittest
from emulation import ram_boundary_probe as p, memory_reference as m

class RamBoundaryTests(unittest.TestCase):
    def test_reference_endpoints(self):
        self.assertEqual(p.ADDRESSES,(0,0x3fffc,0x20000000,0x2007fffc,0x20080000,0x2037fffc))
        self.assertNotIn(p.MAILBOX,p.ADDRESSES)
        self.assertTrue(m.inspect_board(p.board().encode())["canonical_ram_matches"])
        self.assertFalse(m.inspect_board(p.board().encode())["reserved_mapped_memory"])
    def test_guest_literal_targets(self):
        raw=p.guest()
        self.assertEqual(struct.unpack_from("<II",raw),(0x2007fb00,p.BASE+9))
        literals=(*p.ADDRESSES,p.MAILBOX)
        offset=len(raw)-4*len(literals)
        self.assertEqual(struct.unpack_from("<"+"I"*len(literals),raw,offset),literals)
        actual=[]
        for pos in range(8,offset,2):
            opcode=struct.unpack_from("<H",raw,pos)[0]
            if opcode&0xf800==0x4800:
                target=((pos+4)&~3)+(opcode&255)*4
                self.assertGreaterEqual(target,offset)
                actual.append(struct.unpack_from("<I",raw,target)[0])
        self.assertEqual(actual,[*p.ADDRESSES,p.MAILBOX,*p.ADDRESSES])
    def test_evidence_rejects_faults_and_corruption(self):
        expected=[*p.VALUES,*p.VALUES,0,0]
        def out(values):return "".join(f"0x{x:08x}\n" for x in values).encode()
        self.assertTrue(p.assess(out(expected))["passed"])
        for i in range(len(expected)):
            bad=expected.copy();bad[i]^=1
            with self.assertRaises(ValueError):p.assess(out(bad))
        with self.assertRaises(ValueError):p.assess(b"This machine has aborted\n"+out(expected))
