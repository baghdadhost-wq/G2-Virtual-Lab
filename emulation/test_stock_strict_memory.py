import copy
import tempfile
from pathlib import Path
import unittest
from emulation import stock_strict_memory as s, lab, memory_reference as m

class StockStrictTests(unittest.TestCase):
    def test_guard(self):
        base=dict(paused=True,accesses=0,unchanged=True)
        self.assertTrue(s.assess_guard(base))
        for change in (dict(accesses=1),dict(accesses=False),dict(paused=False),dict(unchanged=False),dict(other=0)):
            self.assertFalse(s.assess_guard(dict(base,**change)))
        self.assertFalse(s.assess_guard({}))
    def test_derivation_keeps_original_assets_and_other_components(self):
        with tempfile.TemporaryDirectory() as f:
            root=Path(f);repo=root/"source";repo.mkdir();work=root/"work";work.mkdir()
            board=(b"itcm: Memory.MappedMemory @ sysbus 0x0\n    size: 0x40000\n"
                   b"sram: Memory.MappedMemory @ sysbus 0x20000000\n    size: 0x80000\n"
                   b"system_sram: Memory.MappedMemory @ sysbus 0x20080000\n    size: 0x300000\n"+m.EXTRA)
            p=dict(schema=2,profile_id="stock24-original-boot-screen-v1",image_id=lab.PINS["renode"]["image_id"],
                   assets={k:dict(lab.PINS["stock"][k]) for k in ("boot","main")},components={})
            p["assets"].update(sram=dict(bytes=0),itcm=dict(bytes=0))
            for name,raw in (("board.repl",board),("run.py",b"# original\n"),("strict.cs",b"original")):
                (repo/name).write_bytes(raw)
                p["components"][name]=dict(origin="repo",path=name,sha256=s.digest(raw))
            before=copy.deepcopy(p)
            control,_=s.derive_profile(p,repo,work,False)
            strict,e=s.derive_profile(p,repo,work,True)
            self.assertEqual(p,before)
            self.assertEqual(control["assets"],strict["assets"])
            self.assertEqual(control["components"]["strict.cs"],strict["components"]["strict.cs"])
            self.assertEqual((repo/"board.repl").read_bytes(),board)
            self.assertEqual((work/"strict-board.repl").read_bytes(),board.replace(m.EXTRA,m.GUARD))
            self.assertEqual(e["removed_writable_bytes"],65536)
            (repo/"strict.cs").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"identity"):s.derive_profile(p,repo,work,False)
