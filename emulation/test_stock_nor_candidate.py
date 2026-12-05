import unittest
from emulation import stock_nor_candidate as n
class StockNorCandidateTests(unittest.TestCase):
    def fixture(self,candidate):
        return dict(n.GEOMETRY,array_reads=3,array_bytes=12,last_array_address=0x1fc0000,
                    paused=True,unchanged=True,snapshot_api=candidate,snapshot_loaded=False)
    def test_compare(self):
        a,b=self.fixture(False),self.fixture(True)
        self.assertEqual(n.compare(a,b)["array_reads"],3)
        for key,val in (("array_reads",0),("array_bytes",13),("last_array_address",0),("primary_length",1),
                        ("paused",False),("snapshot_api",False),("snapshot_loaded",True),("unchanged",False)):
            with self.assertRaises(ValueError):n.compare(a,dict(b,**{key:val}))
        with self.assertRaises(ValueError):n.validate_record(dict(a,array_reads=True),False)
    def test_reject_unqualified_source(self):
        with self.assertRaises(ValueError):n.replace_class(b"",b"",b"")
