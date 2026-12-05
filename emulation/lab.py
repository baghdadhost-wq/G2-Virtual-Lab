#!/usr/bin/env python3
"""No vendor firmware is bundled. CPU smoke uses a locally generated Thumb program."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

if __package__:
    from .board_audit import audit_checkout
else:
    from board_audit import audit_checkout

ROOT = Path(__file__).resolve().parents[1]
PINS = json.loads((ROOT / "emulation/pins.json").read_text())

def require(ok, message):
    if not ok:
        raise ValueError(message)

def external(path, *roots):
    path = Path(path).expanduser().resolve()
    for root in (ROOT, *roots):
        require(not path.is_relative_to(Path(root).resolve()), "private inputs/outputs must be outside repositories")
    return path

def verify_asset(path, spec):
    path = Path(path)
    require(path.is_file(), "missing firmware input")
    require(path.stat().st_size == spec["bytes"], "firmware size mismatch")
    with path.open("rb") as f:
        vectors = f.read(8)
        f.seek(0)
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    require(digest == spec["sha256"], "firmware SHA-256 mismatch")
    if "sp" in spec:
        require(len(vectors) == 8 and struct.unpack("<II", vectors) == (spec["sp"], spec["reset"]), "firmware vector mismatch")
    return {"bytes": spec["bytes"], "sha256": digest}

def verify_profile(profile):
    require(profile["schema"] == 2 and profile["profile_id"] == "stock24-original-boot-screen-v1", "profile identity mismatch")
    require(profile["image_id"] == PINS["renode"]["image_id"], "Renode identity mismatch")
    for role in ("boot", "main"):
        for field in ("bytes", "sha256", "address", "sp", "reset"):
            require(profile["assets"][role][field] == PINS["stock"][role][field], "stock profile pin mismatch: "+role+"/"+field)

def check_upstream(repo):
    repo = Path(repo).resolve()
    head = subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()
    require(head == PINS["blackwall"]["revision"], "Blackwall revision mismatch")
    dirty = subprocess.check_output(["git","-C",str(repo),"status","--porcelain","--untracked-files=no"],text=True).strip()
    require(not dirty, "Blackwall tracked files modified")
    verify_profile(json.loads((repo / PINS["blackwall"]["profile"]).read_text()))
    audit_checkout(repo)
    return repo

def synthetic_program():
    # Vector table then original Thumb program:
    # movs r0,42; ldr r1,literal; str r0,[r1]; movs r0,85;
    # str r0,[r1,#4]; b .; literal SRAM base.
    return struct.pack("<II6HI",0x2007fb00,0x438009,0x202a,0x4902,0x6008,0x2055,0x6048,0xe7fe,0x20000000)

def inspect_image():
    p=PINS["renode"]
    result=subprocess.check_output(["docker","image","inspect",p["image"],"--format","{{.Id}} {{.Os}}/{{.Architecture}}"],text=True).strip()
    require(result == p["image_id"]+" "+p["platform"], "unexpected local Renode image identity")

def smoke_command(folder):
    p=PINS["renode"]
    return ["docker","run","--rm","--pull","never","--platform",p["platform"],"--network","none","--memory","1g","--cpus","1","--pids-limit","128","--cap-drop","ALL","--security-opt","no-new-privileges","--mount",f"type=bind,source={folder},target=/work,readonly",p["image"],"--disable-gui","--console","-p","-e","quit","/work/smoke.resc"]

def verify_smoke_output(output):
    # Renode monitor prints each memory read as a standalone hex value.
    vals=[int(x,16) for x in re.findall(r"(?im)^\s*(?:0x)([0-9a-f]{1,8})\s*$",output)]
    require(any(vals[i:i+4]==[42,85,0,0] for i in range(len(vals))), "missing CPU write / fault-register evidence")

def smoke():
    inspect_image()
    with tempfile.TemporaryDirectory(prefix="g2-synthetic-") as folder:
        p=Path(folder)
        # Only original synthetic public fixtures are mounted here. Docker runs
        # without DAC override, so allow traversal of this temporary directory.
        p.chmod(0o755)
        (p/"program.bin").write_bytes(synthetic_program())
        for name in ("smoke.repl","smoke.resc"):
            (p/name).write_bytes((ROOT/"emulation"/name).read_bytes())
        proc=subprocess.run(smoke_command(p),capture_output=True,text=True,timeout=120)
        output=proc.stdout+"\n"+proc.stderr
        print(output) # synthetic program only; no proprietary input
        require(proc.returncode==0,"Renode execution failed")
        verify_smoke_output(output)
    print(json.dumps({"status":"passed","kind":"synthetic-cortex-m55","firmware_boot_tested":False,"writes":[42,85],"cfsr":0,"hfsr":0}))

def preflight(boot,main):
    if not boot or not main:
        print(json.dumps({"status":"blocked","reason":"matching lawful stock boot and main files not supplied","firmware_boot_tested":False}))
        return 2
    result={role:verify_asset(external(path),PINS["stock"][role]) for role,path in (("boot",boot),("main",main))}
    print(json.dumps({"status":"inputs_verified","assets":result,"firmware_boot_tested":False}))
    return 0

def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("smoke")
    up=sub.add_parser("check-upstream");up.add_argument("checkout")
    pre=sub.add_parser("preflight");pre.add_argument("--boot");pre.add_argument("--main")
    args=parser.parse_args()
    try:
        if args.action=="smoke":smoke()
        elif args.action=="check-upstream":
            check_upstream(args.checkout)
            print(json.dumps({"status":"profile_verified","revision":PINS["blackwall"]["revision"],"firmware_boot_tested":False}))
        else:return preflight(args.boot,args.main)
        return 0
    except (ValueError,OSError,subprocess.SubprocessError,KeyError) as exc:
        print("ERROR:",str(exc),file=sys.stderr)
        return 1

if __name__=="__main__":sys.exit(main())
