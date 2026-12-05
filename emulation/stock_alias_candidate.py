"""Stock boot-to-frame diagnostic with reference aliases only.

Shared backing is already tested in isolation. This diagnostic does NOT
implement or qualify TrustZone permissions, or promote the candidate board.
"""
import argparse
import copy
import json
import os
from pathlib import Path
import tempfile
import sys
try:
    from . import lab, stock, stock_strict_memory as strict
except ImportError:
    import lab, stock, stock_strict_memory as strict

ALIASES=(("itcm",0x00000000,0x10000000,0x40000),("sram",0x20000000,0x30000000,0x80000))
def derive_board(raw):
    changed=raw
    for name,base,alias,size in ALIASES:
        old=f"{name}: Memory.MappedMemory @ sysbus 0x{base:08x}\n    size: 0x{size:x}".encode()
        new=f"{name}: Memory.MappedMemory @ {{ sysbus 0x{base:08x}; sysbus 0x{alias:08x} }}\n    size: 0x{size:x}".encode()
        lab.require(changed.count(old)==1 and new not in changed,"alias owner mismatch")
        changed=changed.replace(old,new,1)
    lab.require(changed.count(b"Memory.MappedMemory")==raw.count(b"Memory.MappedMemory"),"extra RAM owner")
    return changed
def run(repo):
    repo=lab.check_upstream(repo);lab.inspect_image();os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="g2-stock-alias-") as folder:
        root=lab.external(folder,repo)
        stock.download(root/"stock.evenota");stock.extract(repo,root/"stock.evenota",root)
        profile=json.loads((repo/lab.PINS["blackwall"]["profile"]).read_text())
        for role,name in (("sram","sram-fill.bin"),("itcm","itcm-fill.bin")):
            spec=profile["assets"][role];fill=b"\xa5"*spec["bytes"]
            lab.require(strict.digest(fill)==spec["sha256"],"memory fill identity")
            (root/name).write_bytes(fill)
        control,_=strict.derive_profile(profile,repo,root,True)
        board=control["components"]["board.repl"]
        raw=(root/board["path"]).read_bytes()
        lab.require(strict.digest(raw)==board["sha256"],"reference board identity")
        changed=derive_board(raw)
        candidate=copy.deepcopy(control)
        path=root/"alias-board.repl";path.write_bytes(changed)
        candidate["components"]["board.repl"]={"origin":"private","path":path.name,"sha256":strict.digest(changed)}
        lab.require(candidate["assets"]==control["assets"] and all(candidate["components"][k]==v for k,v in control["components"].items() if k!="board.repl"),"unrelated changes")
        stock.emit(stage="stock-alias-derivation",status="diagnostic-only",changed_declarations=["itcm","sram"],extra_backing_bytes=0,reference_sha256=strict.digest(raw),candidate_sha256=strict.digest(changed),trustzone_permissions_verified=False)
        a=strict.execute(repo,root,control,"alias-control-stock",require_guard=True)
        b=strict.execute(repo,root,candidate,"alias-candidate-stock",require_guard=True)
        stock.emit(stage="stock-alias-comparison",status="passed" if a and b else "failed",control_passed=a,candidate_passed=b,full_board_promoted=False,trustzone_permissions_verified=False,physical_device_verified=False)
        return 0 if a and b else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True)
    try:sys.exit(run(p.parse_args().blackwall))
    except Exception as exc:
        stock.emit(stage="stock-alias-comparison",status="failed",error_type=type(exc).__name__,physical_device_verified=False)
        sys.exit(1)
