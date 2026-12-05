import unittest
from emulation import firmware_coupling_audit as f
class CouplingTests(unittest.TestCase):
    def test_inventory(self):
        r=f.inventory(b'guard: Misc.Test @ none\n    responsePc: 0x438010\n    offset: 0x438020\n',b'// if(pc==0x438000)\nif(pc==0x438010)return true;\nif(value==0x438020)return false;')
        self.assertEqual(r["address_attributes"],[dict(owner="guard",key="responsePc",value="0x438010")])
        self.assertEqual(r["conditional_sites"],[dict(line=2,expression="if(pc==0x438010)return true;")])
