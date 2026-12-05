"""Reproduce upstream synthetic MVE/exception/MPU-control smoke on pinned Renode.

The M4F negative control is a separate fixture, not an alternative G2 CPU.
The compiler is recorded, not treated as identical to upstream's LLVM 21.
No board, stock firmware, or physical device is changed or accessed.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
try:
    from . import lab, board_audit, stock
except ImportError:
    import lab, board_audit, stock

SOURCE_PINS={
    "tools/run_renode_m55_probe.py":"570e7347fb471e89ec07327428c8add6bd87b9bc",
    "tests/fixtures/m55-exceptions-smoke.c":"876421d888fe6fa062865de473d49c045137b495",
    "tests/fixtures/m55-exceptions-smoke.ld":"78ef8e234e04b5d4e57db3272373039ea716290e",
    "tests/fixtures/m55-minimal.repl":"b3c2a933075351093e1a36c8f140fdbbeefc64cf",
}
M55=[0x600d,11,14,16,3,15,14,0,0x10000,5,0,4,44,1,1,0]

def assess(report):
    lab.require(report.get("passed") is True and all(report.get(k) is False for k in
        ("apollo510_peripherals_verified","stock_firmware_boot_verified","hardware_validated","installable")),"architecture report scope")
    lab.require(set(report["cases"])=={"cortex-m55","cortex-m4f"},"architecture cases")
    for case in report["cases"].values():
        lab.require(case.get("expected_behavior_observed") is True and len(case["mailbox"])==16
                    and all(type(x) is int for x in case["mailbox"]),"mailbox evidence")
    m=report["cases"]["cortex-m55"]["mailbox"];n=report["cases"]["cortex-m4f"]["mailbox"]
    lab.require(m==M55 and n[:7]==[0]*7 and n[7] in (3,6) and n[8:]==[0]*8,"architecture result mismatch")
    lab.require(isinstance(report.get("elf_sha256"),str) and re.fullmatch("[0-9a-f]{64}",report["elf_sha256"]) is not None,"ELF identity")
    return {"passed":True,"m55_mailbox":m,"negative_m4f_mailbox":n,"elf_sha256":report["elf_sha256"],
            "scope":"synthetic MVE, SVC, PendSV, IRQ0/28, SysTick and MPU enable/disable control only",
            "physical_device_verified":False,"mpu_access_permissions_verified":False,"stock_firmware_boot_verified":False}

def run(repo,clang,lld):
    repo=lab.check_upstream(repo);lab.inspect_image()
    for name,sha in SOURCE_PINS.items():
        p=repo/name
        lab.require(p.is_file() and not p.is_symlink() and board_audit.git_blob_sha(p.read_bytes())==sha,"source identity")
    version=subprocess.check_output([str(clang),"--version"],text=True,timeout=15).splitlines()[0]
    linker=subprocess.check_output([str(lld),"--version"],text=True,timeout=15).splitlines()[0]
    image=subprocess.check_output(["docker","image","inspect","--format","{{.Id}}",lab.PINS["renode"]["image_id"]],text=True,timeout=15).strip()
    with tempfile.TemporaryDirectory(prefix="g2-m55-architecture-") as folder:
        root=Path(folder);root.chmod(0o755);out=root/"probe"
        command=[sys.executable,"-B",str(repo/"tools/run_renode_m55_probe.py"),str(out),
                 "--image",image,"--clang",str(clang),"--lld",str(lld)]
        p=subprocess.run(command,capture_output=True,timeout=240)
        # Synthetic-only output; no vendor material.
        print(p.stdout.decode(errors="replace"));print(p.stderr.decode(errors="replace"))
        if p.returncode:
            for name in ("compiler.log","version.log","cortex-m55.log","cortex-m4f.log"):
                path=out/name
                if path.is_file():print(path.read_text(errors="replace")[-5000:])
            raise ValueError("upstream architecture probe failed")
        result=assess(json.loads((out/"report.json").read_text()))
        lab.require("Renode v1.17.0" in json.loads((out/"report.json").read_text())["version"],"Renode version")
        stock.emit(stage="m55-architecture",status="passed",**result,compiler=version,linker=linker,image_id=image)
    return 0

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True);p.add_argument("--clang",type=Path,required=True);p.add_argument("--lld",type=Path,required=True);a=p.parse_args()
    try:sys.exit(run(a.blackwall,a.clang,a.lld))
    except Exception as exc:
        stock.emit(stage="m55-architecture",status="failed",error_type=type(exc).__name__)
        sys.exit(1)
