"""Compare exact stock v1 boot on a guarded frozen board and isolated NOR candidate.

The only model change is the previously tested public NOR class, whose added
host import API is NOT used by either guest. No new flash geometry, firmware
changes, snapshots or altered CPU timing. No full-board promotion.
"""
import argparse
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
try:
    from . import lab, stock, stock_strict_memory as strict, nor_window_probe as nw, nor_persistence_probe as np
except ImportError:
    import lab, stock, stock_strict_memory as strict, nor_window_probe as nw, nor_persistence_probe as np

FROZEN_SHA="984f16651be3ae0cd95fa3184125ec38318f4f7320f6600bb3651d13eeb6b769"
CANDIDATE_SHA="f75128e64945882f8e922d6d2e9411f1eb2fdfcc6c1ea1200ac1be5559b69529"
MARK="G2_STOCK_NOR "
OBSERVER=b"""
# Observe existing controller counters at the same stopped guest boundary.
nor_before=(int(cpu.PC.RawValue),int(cpu.ExecutedInstructions))
nor_q=m['sysbus.guard'].Mspi1Config.Pio
nor_w=nor_q.ArrayBacking
nor_child=nor_w.AdditionalWindow
nor_record=dict(paused=bool(m.IsPaused),array_reads=int(nor_q.ArrayReads),array_bytes=int(nor_q.ArrayBytesRead),last_array_address=int(nor_q.LastArrayAddress),primary_start=int(nor_w.Start),primary_length=int(nor_w.Length),secondary_start=int(nor_child.Start),secondary_length=int(nor_child.Length))
nor_record['snapshot_api']=hasattr(nor_w,'SnapshotLoaded')
nor_record['snapshot_loaded']=bool(nor_w.SnapshotLoaded or nor_child.SnapshotLoaded) if nor_record['snapshot_api'] else False
nor_record['unchanged']=nor_before==(int(cpu.PC.RawValue),int(cpu.ExecutedInstructions)) and bool(m.IsPaused)
File.WriteAllText('/work-output/nor-candidate.json',json.dumps(nor_record))
Console.WriteLine('G2_STOCK_NOR '+json.dumps(nor_record))
Console.Out.Flush()
"""
GEOMETRY=dict(primary_start=0x1fc0000,primary_length=0x40000,
              secondary_start=0x1400000,secondary_length=0xbc0000)
COUNTERS=("array_reads","array_bytes","last_array_address")

def validate_record(d,candidate):
    lab.require(isinstance(d,dict) and set(d)==set(GEOMETRY)|set(COUNTERS)|{"paused","unchanged","snapshot_api","snapshot_loaded"},"NOR observation schema")
    lab.require(d["paused"] is True and d["unchanged"] is True and d["snapshot_api"] is candidate and d["snapshot_loaded"] is False,"NOR observer/snapshot state")
    lab.require(all(type(d[k]) is int and d[k]==v for k,v in GEOMETRY.items()),"NOR geometry changed")
    lab.require(all(type(d[k]) is int for k in COUNTERS) and d["array_reads"]>0 and d["array_bytes"]>0,"no demonstrated guest NOR array reads")
    lab.require(any(start<=d["last_array_address"]<start+length for start,length in
                    ((GEOMETRY["primary_start"],GEOMETRY["primary_length"]),(GEOMETRY["secondary_start"],GEOMETRY["secondary_length"]))),"last NOR read outside declared windows")
    return d

def compare(a,b):
    validate_record(a,False);validate_record(b,True)
    lab.require(all(a[k]==b[k] for k in COUNTERS),"NOR array read trace differs")
    return {k:a[k] for k in COUNTERS}

def replace_class(raw,old,new):
    lab.require(nw.storage_class(raw)==old and raw.count(old)==1,"frozen NOR class mismatch")
    lab.require(strict.digest(old)==FROZEN_SHA and strict.digest(new)==CANDIDATE_SHA,"unqualified NOR source")
    revised=raw.replace(old,new,1)
    lab.require(revised.replace(new,old,1)==raw and nw.storage_class(revised)==new,"unrelated model change")
    return revised

def component(profile,root,name,filename,raw):
    path=root/filename;path.write_bytes(raw)
    profile["components"][name]={"origin":"private","path":filename,"sha256":strict.digest(raw)}

# Only fixed diagnostic labels and scalar, bounded public model counters may
# enter CI logs. Never log vendor memory, payloads, private paths or raw logs.
OBSERVATION_KEYS=set(GEOMETRY)|set(COUNTERS)|{"paused","unchanged","snapshot_api","snapshot_loaded"}
SAFE_FAILURES={"NOR observation schema","NOR observer/snapshot state","NOR geometry changed",
               "no demonstrated guest NOR array reads","last NOR read outside declared windows",
               "NOR array read trace differs","NOR observation missing","native NOR report/log mismatch"}

def safe_record(d):
    if not isinstance(d,dict):return {}
    return {k:v for k,v in d.items() if k in OBSERVATION_KEYS and
            (type(v) is bool or type(v) is int and 0<=v<=0xffffffff)}

def failure_code(exc):
    return str(exc) if type(exc) is ValueError and str(exc) in SAFE_FAILURES else type(exc).__name__

def observation(folder):
    p=folder/"exports/nor-candidate.json";log=folder/"renode.log"
    lab.require(p.is_file() and p.stat().st_size<=4096 and log.is_file() and log.stat().st_size<=32*1024*1024,"NOR observation missing")
    d=json.loads(p.read_text())
    rows=[line.split(MARK,1)[1] for line in log.read_text(errors="replace").splitlines() if MARK in line]
    lab.require(len(rows)==1 and json.JSONDecoder().raw_decode(rows[0])[0]==d,"native NOR report/log mismatch")
    return d

def run(repo):
    repo=lab.check_upstream(repo);lab.inspect_image();os.umask(0o077)
    raw=nw.source(repo,"models/stock24/strict.cs")
    old=nw.storage_class(raw)
    new=np.candidate_class(np.source(repo,"tools/renode-mspi1-pio.cs"))
    revised=replace_class(raw,old,new)
    with tempfile.TemporaryDirectory(prefix="g2-stock-nor-") as folder:
        root=lab.external(folder,repo)
        stock.download(root/"stock.evenota");stock.extract(repo,root/"stock.evenota",root)
        profile=json.loads((repo/lab.PINS["blackwall"]["profile"]).read_text())
        for role,name in (("sram","sram-fill.bin"),("itcm","itcm-fill.bin")):
            spec=profile["assets"][role];fill=b"\xa5"*spec["bytes"]
            lab.require(strict.digest(fill)==spec["sha256"],"memory fill identity")
            (root/name).write_bytes(fill)
        baseline,_=strict.derive_profile(profile,repo,root,True)
        spec=baseline["components"]["run.py"]
        runtime=(root/spec["path"]).read_bytes()
        lab.require(strict.digest(runtime)==spec["sha256"],"runtime identity")
        component(baseline,root,"run.py","nor-observed-runtime.py",runtime+OBSERVER)
        candidate=copy.deepcopy(baseline)
        component(candidate,root,"strict.cs","nor-candidate-strict.cs",revised)
        lab.require(baseline["assets"]==candidate["assets"] and all(baseline["components"][k]==candidate["components"][k] for k in baseline["components"] if k!="strict.cs"),"unexpected comparison inputs")
        stock.emit(stage="stock-nor-derivation",status="diagnostic-only",changed_model_class="BlackwallNorReadWindow",frozen_class_sha256=FROZEN_SHA,candidate_class_sha256=CANDIDATE_SHA,board_unchanged=True,firmware_unchanged=True)
        if not strict.execute(repo,root,baseline,"nor-control-stock",require_guard=True):return 1
        # Collect both independent semantic runs even if one observation
        # fails. Comparison still fails closed; no criterion is weakened.
        observations=[]
        for tag,prof,is_candidate in (("nor-control-stock",baseline,False),("nor-candidate-stock",candidate,True)):
            if not strict.execute(repo,root,prof,tag,require_guard=True):
                observations.append(None)
                continue
            try:
                observed=observation(root/tag)
                stock.emit(stage="stock-nor-observation",case=tag,status="observed",**safe_record(observed))
                observations.append(validate_record(observed,is_candidate))
            except (ValueError,KeyError,TypeError) as exc:
                stock.emit(stage="stock-nor-observation",case=tag,status="failed",reason=failure_code(exc))
                observations.append(None)
        if any(x is None for x in observations):
            stock.emit(stage="stock-nor-comparison",status="failed",reason="incomplete qualified observations")
            return 1
        a,b=observations
        stock.emit(stage="stock-nor-comparison",status="passed",**compare(a,b),
                   geometry_unchanged=True,guest_array_reads_verified=True,snapshot_import_used=False,
                   guest_restart_verified=False,full_board_promoted=False,physical_device_verified=False)
    return 0

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True)
    try:sys.exit(run(p.parse_args().blackwall))
    except Exception as exc:
        stock.emit(stage="stock-nor-comparison",status="failed",error_type=type(exc).__name__,reason=failure_code(exc),physical_device_verified=False)
        sys.exit(1)
