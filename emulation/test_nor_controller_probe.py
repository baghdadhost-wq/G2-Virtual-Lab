import json
import unittest
from emulation import nor_controller_probe as n
class ControllerTests(unittest.TestCase):
    def fixture(self,cancel):
        rows=[]
        for phase in (["pending","reset","later"] if cancel else ["pending","completed","reset","later"]):
            durable=not cancel and phase!="pending"
            starts,completions,committed,busy,wel=(1,0,0,True,True) if phase=="pending" else (1,1,7,False,False) if phase=="completed" else (0,0,0,False,False)
            rows.append(dict(phase=phase,starts=starts,completions=completions,committed=committed,busy=busy,wel=wel,page=[3,4,5,6,7,255] if durable else [255]*6,tail=[255,255,1,2] if durable else [255]*4,cfsr=0,hfsr=0,guards=0))
        return rows
    def test_contract(self):
        def log(rows):return b"\n".join(n.MARK+json.dumps(r).encode() for r in rows)
        for cancel in (False,True):
            rows=self.fixture(cancel)
            self.assertTrue(n.assess(log(rows),cancel)["passed"])
            bad=self.fixture(cancel);bad[-1]["page"][0]^=1
            with self.assertRaises(ValueError):n.assess(log(bad),cancel)
            bad=self.fixture(cancel);bad[0]["completions"]=1
            with self.assertRaises(ValueError):n.assess(log(bad),cancel)
