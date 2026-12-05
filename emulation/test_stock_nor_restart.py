import unittest
from emulation import stock_nor_restart as s
class StockRestartTests(unittest.TestCase):
    def test_runtime(self):
        raw=s.START+b"cpu.Foo()\n"
        self.assertEqual(s.runtime(raw,False),raw+s.EXPORT)
        self.assertEqual(s.runtime(raw,True),s.START+s.IMPORT+b"cpu.Foo()\n"+s.EXPORT)
        with self.assertRaises(ValueError):s.runtime(b"",True)
    def test_record(self):
        row=dict(paused=True,unchanged=True,loaded=False,programs=0,program_bytes=0,erases=0,reads=1,read_bytes=7)
        self.assertEqual(s.validate(row,False),row)
        with self.assertRaises(ValueError):s.validate(row,True)
        raw={n:b"\xff"*size for n,size in s.SIZES.items()}
        self.assertFalse(s.persistence_scope(row,raw)["first_guest_durable_write_observed"])
        raw["primary.bin"]=b"\x00"+raw["primary.bin"][1:]
        self.assertFalse(s.persistence_scope(row,raw)["first_guest_durable_write_observed"])
        row.update(programs=1,program_bytes=1)
        self.assertTrue(s.persistence_scope(row,raw)["first_guest_durable_write_observed"])
        self.assertFalse(s.persistence_scope(row,raw)["application_data_consumption_verified"])
