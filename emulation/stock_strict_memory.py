"""Isolated stock v1 boot/display comparison with one reserved RAM window guarded.
Do not change the upstream profile, guest images or historical timed v2 evidence.
The v1 diagnostic uses the same bootloader, native path and semantic audit in both runs.
No silicon fault or whole-board parity claim. All vendor material stays private.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
try:
    from . import lab, stock, memory_reference
except ImportError:
    import lab, stock, memory_reference

def digest(data):
    return hashlib.sha256(data).hexdigest()

OBSERVER = b"""
# Isolated reserved-window read-only diagnostic. No guest state edits.
strict_before=(int(cpu.PC.RawValue),int(cpu.ExecutedInstructions))
strict_record=dict(paused=bool(m.IsPaused),accesses=int(m['sysbus.activationWork'].AccessCount))
strict_record['unchanged']=strict_before==(int(cpu.PC.RawValue),int(cpu.ExecutedInstructions)) and bool(m.IsPaused)
File.WriteAllText('/work-output/reserved-window.json',json.dumps(strict_record))
Console.WriteLine('G2_STOCK_RESERVED '+json.dumps(strict_record))
Console.Out.Flush()
"""

def derive_profile(profile, repo, root, strict):
    lab.verify_profile(profile)
    p=copy.deepcopy(profile)
    # Verify each original component before any diagnostic derivation.
    model={}
    for name,spec in profile["components"].items():
        lab.require(spec["origin"]=="repo","unexpected component origin")
        path=(repo/spec["path"]).resolve()
        lab.require(path.is_relative_to(repo) and path.is_file(),"unexpected component path")
        model[name]=path.read_bytes()
        lab.require(digest(model[name])==spec["sha256"],"original component identity")
    evidence=None
    if strict:
        model,evidence=memory_reference.strict_probe(model)
        model["run.py"]+=OBSERVER
        for name in ("board.repl","run.py"):
            path=root/("strict-"+name)
            path.write_bytes(model[name])
            p["components"][name]={"origin":"private","path":path.name,"sha256":digest(model[name])}
    # Each run has identical exact stock images and synthetic memory fill inputs.
    for role,name in (("boot","boot.bin"),("main","main.bin"),("sram","sram-fill.bin"),("itcm","itcm-fill.bin")):
        p["assets"][role]["path"]=name
    return p,evidence

def assess_guard(record):
    return (isinstance(record,dict) and set(record)=={"paused","accesses","unchanged"}
            and record["paused"] is True and record["unchanged"] is True
            and type(record["accesses"]) is int and record["accesses"]==0)

def execute(repo,root,profile,tag,require_guard=False):
    path=root/(tag+"-profile.json")
    path.write_text(json.dumps(profile,ensure_ascii=False,indent=2)+"\n")
    output=root/tag
    command=[sys.executable,"-B",str(repo/"tools/run_original_boot_screen.py"),"--profile",str(path),
             "--private-root",str(root),"--output",str(output),"--scenario","normal"]
    code=stock.private_run(command,repo,root/(tag+".log"),900)
    audit=root/(tag+"-audit")/"report.json"
    if not audit.is_file():
        stock.emit(stage=tag,status="failed",reason="audit missing",exit_code=code)
        return False
    result=stock.summarize(audit)
    passed=code==0 and result["execution_passed"] and result["semantic_passed"] and result["checks_total"]>0 and result["checks_passed"]==result["checks_total"]
    guard=None
    if tag=="strict-stock" or require_guard:
        guard_path=output/"exports/reserved-window.json"
        if guard_path.is_file() and guard_path.stat().st_size<=4096:
            guard=json.loads(guard_path.read_text())
            log=output/"renode.log"
            lab.require(log.is_file() and log.stat().st_size<=32*1024*1024,"missing or excessive native log")
            records=[line.split("G2_STOCK_RESERVED ",1)[1] for line in log.read_text(errors="replace").splitlines() if "G2_STOCK_RESERVED " in line]
            guard_ok=len(records)==1 and json.JSONDecoder().raw_decode(records[0])[0]==guard and assess_guard(guard)
        else:guard_ok=False
        passed=passed and guard_ok
        result["reserved_guard_zero"]=guard_ok
    for role,name in (("boot","boot.bin"),("main","main.bin")):
        lab.verify_asset(root/name,lab.PINS["stock"][role])
    stock.emit(stage=tag,status="passed" if passed else "failed",exit_code=code,**result,
               physical_device_verified=False,scope="explicit stock v1 bootloader-to-frame diagnostic")
    return passed

def run(repo):
    repo=lab.check_upstream(repo);lab.inspect_image();os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="g2-stock-strict-") as folder:
        root=lab.external(folder,repo)
        stock.download(root/"stock.evenota");stock.extract(repo,root/"stock.evenota",root)
        profile=json.loads((repo/lab.PINS["blackwall"]["profile"]).read_text())
        for role,name in (("sram","sram-fill.bin"),("itcm","itcm-fill.bin")):
            spec=profile["assets"][role]
            raw=b"\xa5"*spec["bytes"]
            lab.require(digest(raw)==spec["sha256"],"memory fill identity")
            (root/name).write_bytes(raw)
        control,_=derive_profile(profile,repo,root,False)
        strict,evidence=derive_profile(profile,repo,root,True)
        stock.emit(stage="stock-reserved-derivation",status="diagnostic-only",**evidence)
        if not execute(repo,root,control,"control-stock"):return 1
        return 0 if execute(repo,root,strict,"strict-stock") else 1

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--blackwall",required=True,type=Path)
    try:sys.exit(run(parser.parse_args().blackwall))
    except Exception as exc:
        stock.emit(stage="stock-strict",status="failed",error_type=type(exc).__name__,physical_device_verified=False)
        sys.exit(1)
