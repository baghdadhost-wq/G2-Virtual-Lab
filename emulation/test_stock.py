import json
from pathlib import Path
import tempfile
import unittest
from emulation import stock
class StockTests(unittest.TestCase):
    def test_vendor_pin(self):
        self.assertTrue(stock.trusted_url(stock.BUNDLE["url"]))
        self.assertEqual(len(stock.BUNDLE["sha256"]),64)
    def test_disallow_other_hosts_or_paths(self):
        for url in ("http://cdn.evenreal.co/firmware/a0d486afe862a9121657477b98667c95.bin","https://cdn.evenreal.co.evil.invalid/firmware/a0d486afe862a9121657477b98667c95.bin","https://cdn.evenreal.co/other","https://cdn.evenreal.co/firmware/a0d486afe862a9121657477b98667c95.bin?x=1"):
            self.assertFalse(stock.trusted_url(url))
    def test_redirect_refused(self):
        with self.assertRaises(ValueError):stock.NoRedirect().redirect_request(None,None,302,"",{},"https://other.invalid")
    def test_summary_does_not_expose_raw_fields(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"audit.json";p.write_text(json.dumps({"execution_passed":True,"passed":True,"semantic_validation":{"passed":True,"checks":[{"passed":True,"secret":"guest memory"}]},"firmware":"secret"}))
            self.assertEqual(stock.summarize(p),{"execution_passed":True,"semantic_passed":True,"checks_passed":1,"checks_total":1})
    def test_failed_audit_not_success(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"audit.json";p.write_text(json.dumps({"execution_passed":True,"passed":False,"semantic_validation":{"passed":False,"checks":[{"passed":False}]}}))
            self.assertFalse(stock.summarize(p)["semantic_passed"])
    def test_bad_bundle_rejected_before_parser(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.bin";p.write_bytes(b"not vendor firmware")
            with self.assertRaisesRegex(ValueError,"hash mismatch"):stock.extract(Path(d),p,Path(d))
if __name__=="__main__":unittest.main()
