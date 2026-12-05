import unittest
from emulation import chip_identity_audit as a
class IdentityAuditTests(unittest.TestCase):
    def fixture(self):
        return "".join(owner+": Test.Model @ none\n"+"".join("    "+field+": value\n" for field in fields) for owner,fields in a.FIELDS.items()).encode()
    def test_inventory(self):
        raw=self.fixture()
        r=a.assess(raw,raw)
        self.assertTrue(r["same_inventory"])
        self.assertFalse(r["physical_device_verified"])
        different=raw.replace(b"chipRevision: value",b"chipRevision: different")
        self.assertEqual(a.assess(raw,different)["differences"],["guard.chipRevision"])
        with self.assertRaises(ValueError):a.inventory(raw.replace(b"chipRevision: value",b"unknown: value"))
