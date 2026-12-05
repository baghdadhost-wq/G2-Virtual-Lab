"""Stock v1 boot-to-frame restart with committed NOR only.

Same guarded candidate board and official boot/main in both processes.
Snapshot import before CPU execution, no guest RAM/PC/register edits.
If stock writes no durable non-erased bytes, explicitly report that
limitation, not successful persistence of original guest data.
All snapshots and vendor images remain temporary and private.
"""
import argparse
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
try:
    from . import lab, stock, stock_strict_memory as strict, stock_nor_candidate as sn, nor_window_probe as nw, nor_persistence_probe as np
except ImportError:
    import lab, stock, stock_strict_memory as strict, stock_nor_candidate as sn, nor_window_probe as nw, nor_persistence_probe as np
SIZES={"primary.bin":sn.GEOMETRY["primary_length"],"secondary.bin":sn.GEOMETRY["secondary_length"]}
START=b"m=monitor.Machine;cpu=m['sysbus.cpu'];bus=m.SystemBus\n"
IMPORT=b"""
# Host-side nonvolatile snapshot restoration, before any guest instruction.
if int(cpu.ExecutedInstructions)!=0:raise Exception('NOR import after CPU execution')
restart_w=m['sysbus.guard'].Mspi1Config.Pio.ArrayBacking
if restart_w.SnapshotLoaded or restart_w.AdditionalWindow.SnapshotLoaded:raise Exception('NOR import not fresh')
restart_w.LoadCommittedImage(File.ReadAllBytes('/reference/primary.bin'))
restart_w.AdditionalWindow.LoadCommittedImage(File.ReadAllBytes('/reference/secondary.bin'))
if not (restart_w.SnapshotLoaded and restart_w.AdditionalWindow.SnapshotLoaded):raise Exception('NOR import failed')
Console.WriteLine('G2_STOCK_RESTART_IMPORT '+json.dumps(dict(instructions=int(cpu.ExecutedInstructions),loaded=True)))
Console.Out.Flush()
"""
EXPORT=b"""
# Read-only post-boot snapshot. No guest writes, register or state changes.
restart_before=(int(cpu.PC.RawValue),int(cpu.ExecutedInstructions))
restart_q=m['sysbus.guard'].Mspi1Config.Pio
restart_w=restart_q.ArrayBacking
if not m.IsPaused or restart_q.ProgramBusy or restart_q.EraseBusy:raise Exception('NOR snapshot not quiescent')
for restart_name,restart_window in [('primary.bin',restart_w),('secondary.bin',restart_w.AdditionalWindow)]:
 restart_ok,restart_data=restart_window.TryRead(restart_window.Start,restart_window.Length)
 if not restart_ok or len(restart_data)!=restart_window.Length:raise Exception('NOR snapshot extent')
 File.WriteAllBytes('/work-output/'+restart_name,restart_data)
restart_record=dict(paused=bool(m.IsPaused),unchanged=restart_before==(int(cpu.PC.RawValue),int(cpu.ExecutedInstructions)),loaded=bool(restart_w.SnapshotLoaded and restart_w.AdditionalWindow.SnapshotLoaded),programs=int(restart_q.PageProgramCompletions),program_bytes=int(restart_q.ProgramBytesCommitted),erases=int(restart_q.SectorEraseCompletions),reads=int(restart_q.ArrayReadTransfers),read_bytes=int(restart_q.ArrayBytesRead))
File.WriteAllText('/work-output/stock-restart.json',json.dumps(restart_record))
Console.WriteLine('G2_STOCK_RESTART '+json.dumps(restart_record))
Console.Out.Flush()
"""
KEYS={"paused","unchanged","loaded","programs","program_bytes","erases","reads","read_bytes"}
def runtime(raw,restore,trace=False):
    lab.require(raw.count(START)==1 and IMPORT not in raw and EXPORT not in raw,"runtime anchor")
    result=(raw.replace(START,START+IMPORT,1) if restore else raw)+EXPORT
    if trace:
        result+=b"\\nConsole.WriteLine('G2_NOR_ORIGIN '+json.dumps(dict(words=int(restart_q.OriginGuestWords),bytes=int(restart_q.OriginGuestBytes),non_erased=int(restart_q.OriginNonErasedBytes))))\\nConsole.Out.Flush()\\n".replace(b"\\n",b"\n")
    return result
def validate(d,loaded):
    lab.require(isinstance(d,dict) and set(d)==KEYS and d["paused"] is True and d["unchanged"] is True and d["loaded"] is loaded,"snapshot record state")
    lab.require(all(type(d[k]) is int and d[k]>=0 for k in ("programs","program_bytes","erases","reads","read_bytes")) and d["reads"]>0 and d["read_bytes"]>0,"snapshot counters")
    return d
def images(folder):
    result={}
    for n,size in SIZES.items():
        p=folder/n;lab.require(p.is_file() and not p.is_symlink() and p.stat().st_size==size,"snapshot extent")
        result[n]=p.read_bytes()
    return result
def observation(folder,restore):
    p=folder/"exports/stock-restart.json";log=folder/"renode.log"
    lab.require(p.is_file() and p.stat().st_size<=4096 and log.is_file() and log.stat().st_size<=32*1024*1024,"snapshot evidence missing")
    d=validate(json.loads(p.read_text()),restore)
    lines=log.read_text(errors="replace").splitlines()
    def records(tag):return [json.JSONDecoder().raw_decode(line.split(tag,1)[1])[0] for line in lines if tag in line]
    lab.require(records("G2_STOCK_RESTART ")==[d],"snapshot log mismatch")
    lab.require(records("G2_STOCK_RESTART_IMPORT ")==([dict(instructions=0,loaded=True)] if restore else []),"snapshot import witness")
    return d
def persistence_scope(record,snapshot):
    lab.require(set(snapshot)==set(SIZES) and all(len(snapshot[n])==s for n,s in SIZES.items()),"snapshot bytes")
    non_erased=sum(len(raw)-raw.count(b"\xff") for raw in snapshot.values())
    # An erased starting fixture and observed durable program count plus
    # changed bytes establish a write, not that the second boot consumes
    # particular application data. No claim of full stock persistence.
    return dict(first_snapshot_non_erased_bytes=non_erased,first_guest_durable_write_observed=record["programs"]>0 and record["program_bytes"]>0 and non_erased>0,application_data_consumption_verified=False)
def run(repo,trace=False):
    repo=lab.check_upstream(repo);lab.inspect_image();os.umask(0o077)
    raw=nw.source(repo,"models/stock24/strict.cs")
    revised=sn.replace_class(raw,nw.storage_class(raw),np.candidate_class(np.source(repo,"tools/renode-mspi1-pio.cs")))
    if trace:
        try:from . import nor_origin_trace as origin
        except ImportError:import nor_origin_trace as origin
        revised=origin.derive(revised)
    with tempfile.TemporaryDirectory(prefix="g2-stock-restart-") as folder:
        root=lab.external(folder,repo)
        stock.download(root/"stock.evenota");stock.extract(repo,root/"stock.evenota",root)
        profile=json.loads((repo/lab.PINS["blackwall"]["profile"]).read_text())
        for role,name in (("sram","sram-fill.bin"),("itcm","itcm-fill.bin")):
            spec=profile["assets"][role];fill=b"\xa5"*spec["bytes"]
            lab.require(strict.digest(fill)==spec["sha256"],"memory fill identity");(root/name).write_bytes(fill)
        base,_=strict.derive_profile(profile,repo,root,True)
        spec=base["components"]["run.py"];original=(root/spec["path"]).read_bytes()
        lab.require(strict.digest(original)==spec["sha256"],"runtime identity")
        sn.component(base,root,"strict.cs","restart-strict.cs",revised)
        first=copy.deepcopy(base);second=copy.deepcopy(base)
        sn.component(first,root,"run.py","restart-first.py",runtime(original,False,trace))
        sn.component(second,root,"run.py","restart-second.py",runtime(original,True,trace))
        lab.require(first["assets"]==second["assets"] and all(first["components"][k]==v for k,v in second["components"].items() if k!="run.py"),"unrelated changes")
        if not strict.execute(repo,root,first,"stock-first",require_guard=True):return 1
        a=observation(root/"stock-first",False)
        before=images(root/"stock-first"/"exports")
        scope=persistence_scope(a,before)
        stock.emit(stage="stock-restart-first",status="observed",**a,**scope)
        for name,data in before.items():
            with (root/name).open("xb") as f:f.write(data)
        if not strict.execute(repo,root,second,"stock-restarted",require_guard=True):return 1
        b=observation(root/"stock-restarted",True)
        after=images(root/"stock-restarted"/"exports")
        lab.require(images(root)==before and images(root/"stock-first"/"exports")==before,"source snapshot mutated")
        if trace:
            for tag,loaded in (("stock-first",False),("stock-restarted",True)):
                lines=(root/tag/"renode.log").read_text(errors="replace").splitlines()
                records=[json.JSONDecoder().raw_decode(x.split("G2_NOR_ORIGIN ",1)[1])[0] for x in lines if "G2_NOR_ORIGIN " in x]
                lab.require(len(records)==1,"origin record missing or duplicate")
                result=origin.assess(records[0],loaded)
                stock.emit(stage="stock-origin-read",case=tag,status="observed",**result)
                if loaded:
                    lab.require(result["restored_non_erased_guest_read_verified"],"restored non-erased FIFO bytes not demonstrated")
        # Stock is allowed to update storage on the second boot. Report
        # change count, never demand unchanged data or fake equivalence.
        changed=sum(sum(x!=y for x,y in zip(before[n],after[n])) for n in SIZES)
        stock.emit(stage="stock-nor-restart",status="passed",snapshot_bytes=sum(SIZES.values()),changed_bytes_after_second_boot=changed,first=a,second=b,**scope,separate_processes=True,only_committed_nor_transferred=True,original_images_unchanged=True,physical_device_verified=False,full_board_promoted=False)
    return 0
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True);p.add_argument("--trace",action="store_true");args=p.parse_args()
    try:sys.exit(run(args.blackwall,args.trace))
    except Exception as exc:
        stock.emit(stage="stock-nor-restart",status="failed",error_type=type(exc).__name__,physical_device_verified=False);sys.exit(1)
