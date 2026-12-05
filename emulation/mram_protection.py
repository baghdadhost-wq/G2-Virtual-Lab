"""Reproduce pinned Blackwall's isolated MRAM direct-store negative tests.

No stock or modified firmware bytes, physical access or actual ROM behavior.
The upstream runner and protected-memory implementation are unmodified;
test scope is a synthetic 4 MiB fixture, not measured board capacity.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
try:
    from . import lab, stock, board_audit
except ImportError:
    import lab, stock, board_audit

SOURCE_PINS={
    "tools/verify_direct_mram_store.py":"42da4c32024970ad14d12fd224808967ec0744d6",
    "tools/renode-recovery-writer-fixture.cs":"2734f8e3b32c7c34e40a5114527eeb1a8a9a2864",
}
CASES=((0x410000,"word"),(0x438000,"word"),(0x438010,"word"),(0x7fe000,"word"),(0x410000,"byte"),(0x410000,"half"))
EXPECTED_SHA=hashlib.sha256(b"\xa5"*0x400000).hexdigest()

def assess(d,target,width):
    lab.require((target,width) in CASES,"unreviewed MRAM test")
    expected={"violations":1,"rejected_writes":1,"programmed_bytes":0,"rom_calls":0,"changed_bytes":0,
              "target":target,"cfsr":0,"hfsr":0}
    lab.require(all(type(d.get(k)) is int and d[k]==v for k,v in expected.items()),"MRAM rejection evidence differs")
    lab.require(d.get("whole_mram_unchanged") is True and d.get("hardware_accessed") is False and
                d.get("store")==width and d.get("after_sha256")==EXPECTED_SHA,
                "MRAM contents or scope differs")
    return {"target":hex(target),"width":width,"passed":True,"rejected_writes":1,"changed_bytes":0,
            "rom_calls":0,"programmed_bytes":0,"fixture_bytes":0x400000,"after_sha256":EXPECTED_SHA,
            "cfsr":0,"hfsr":0,"scope":"pinned upstream isolated protected-MRAM synthetic direct-store test",
            "physical_device_verified":False,"full_board_verified":False}

def run(repo):
    repo=lab.check_upstream(repo);lab.inspect_image()
    for name,sha in SOURCE_PINS.items():
        p=repo/name
        lab.require(p.is_file() and not p.is_symlink() and board_audit.git_blob_sha(p.read_bytes())==sha,
                    "upstream MRAM source identity")
    os.umask(0o077)
    # The upstream runner requires outputs beneath Path.home()/Library/Application Support/Blackwall.
    # Use a fresh temporary HOME, root-owned on the disposable ARM64 runner, and no secrets.
    with tempfile.TemporaryDirectory(prefix="g2-mram-protection-") as folder:
        root=lab.external(folder,repo)
        private=root/"Library/Application Support/Blackwall"
        private.mkdir(parents=True)
        original=os.environ.get("HOME")
        os.environ["HOME"]=str(root)
        try:
            for index,(target,width) in enumerate(CASES):
                case=private/f"case-{index}"
                command=[sys.executable,"-B",str(repo/"tools/verify_direct_mram_store.py"),str(case),
                         "--target",hex(target),"--store",width]
                code=stock.private_run(command,repo,root/f"case-{index}.log",120)
                if code!=0:
                    stock.emit(stage="mram-protection",case=index,status="failed",exit_code=code)
                    return 1
                path=case/"report.json"
                lab.require(path.is_file() and path.stat().st_size<=65536,"MRAM report missing or oversized")
                report=assess(json.loads(path.read_text()),target,width)
                stock.emit(stage="mram-protection",case=index,status="passed",**report)
            stock.emit(stage="mram-protection-summary",status="passed",cases=len(CASES),physical_device_verified=False)
            return 0
        finally:
            if original is None:os.environ.pop("HOME",None)
            else:os.environ["HOME"]=original

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--blackwall",required=True,type=Path)
    try:sys.exit(run(parser.parse_args().blackwall))
    except Exception as exc:
        stock.emit(stage="mram-protection",status="failed",error_type=type(exc).__name__,physical_device_verified=False)
        sys.exit(1)
