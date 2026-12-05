"""Integrate already-qualified isolated alias and NOR candidates only for stock diagnostic."""
import argparse
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
try:
    from . import lab, stock, stock_strict_memory as strict, stock_nor_candidate as sn, stock_alias_candidate as alias, nor_window_probe as nw, nor_persistence_probe as np
except ImportError:
    import lab, stock, stock_strict_memory as strict, stock_nor_candidate as sn, stock_alias_candidate as alias, nor_window_probe as nw, nor_persistence_probe as np
def run(repo):
    repo=lab.check_upstream(repo);lab.inspect_image();os.umask(0o077)
    raw=nw.source(repo,"models/stock24/strict.cs")
    revised=sn.replace_class(raw,nw.storage_class(raw),np.candidate_class(np.source(repo,"tools/renode-mspi1-pio.cs")))
    with tempfile.TemporaryDirectory(prefix="g2-combined-stock-") as folder:
        root=lab.external(folder,repo)
        stock.download(root/"stock.evenota");stock.extract(repo,root/"stock.evenota",root)
        profile=json.loads((repo/lab.PINS["blackwall"]["profile"]).read_text())
        for role,name in (("sram","sram-fill.bin"),("itcm","itcm-fill.bin")):
            spec=profile["assets"][role];fill=b"\xa5"*spec["bytes"]
            lab.require(strict.digest(fill)==spec["sha256"],"memory fill identity")
            (root/name).write_bytes(fill)
        control,_=strict.derive_profile(profile,repo,root,True)
        for name in ("run.py","board.repl"):
            spec=control["components"][name];lab.require(strict.digest((root/spec["path"]).read_bytes())==spec["sha256"],"diagnostic component identity")
        runtime=(root/control["components"]["run.py"]["path"]).read_bytes()
        board=(root/control["components"]["board.repl"]["path"]).read_bytes()
        sn.component(control,root,"run.py","combined-observer.py",runtime+sn.OBSERVER)
        candidate=copy.deepcopy(control)
        sn.component(candidate,root,"strict.cs","combined-strict.cs",revised)
        sn.component(candidate,root,"board.repl","combined-board.repl",alias.derive_board(board))
        lab.require(candidate["assets"]==control["assets"] and all(candidate["components"][k]==v for k,v in control["components"].items() if k not in ("strict.cs","board.repl")),"unrelated changes")
        stock.emit(stage="stock-combined-derivation",status="diagnostic-only",changes=["two shared RAM aliases","one NOR storage class"],extra_backing_bytes=0,firmware_unchanged=True,trustzone_permissions_verified=False)
        observations=[]
        for tag,prof,is_candidate in (("combined-control",control,False),("combined-candidate",candidate,True)):
            if not strict.execute(repo,root,prof,tag,require_guard=True):
                observations.append(None);continue
            try:
                record=sn.observation(root/tag)
                stock.emit(stage="stock-combined-observation",case=tag,status="observed",**sn.safe_record(record))
                observations.append(sn.validate_record(record,is_candidate))
            except (ValueError,KeyError,TypeError) as exc:
                stock.emit(stage="stock-combined-observation",case=tag,status="failed",reason=sn.failure_code(exc));observations.append(None)
        lab.require(all(x is not None for x in observations),"incomplete qualified observations")
        stock.emit(stage="stock-combined-comparison",status="passed",**sn.compare(*observations),snapshot_import_used=False,full_board_promoted=False,trustzone_permissions_verified=False,physical_device_verified=False)
    return 0
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True)
    try:sys.exit(run(p.parse_args().blackwall))
    except Exception as exc:
        stock.emit(stage="stock-combined-comparison",status="failed",reason=sn.failure_code(exc),physical_device_verified=False);sys.exit(1)
