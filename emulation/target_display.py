"""Exact /45 candidate display scenario; reuse reviewed native guest and model.
Retire only version-specific observation hooks, never guest code or hardware checks.
Full native display qualification is distinct from startup and full boot.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid
try:
    from . import lab,stock,target_firmware as t
except ImportError:
    import lab,stock,target_firmware as t
EXPECTED_CHANGES={
 "runtime.hook-60":0x7d3c00,"runtime.hook-61":0x7d3c14,
 "runtime.hook-62":0x7d3c74,"runtime.hook-63":0x7d3c7e,"runtime.hook-64":0x7d3c8e,
 "touch.flow.forward":0x7d5824,"touch.ui.parser_boundary":0x44484a,
 "touch.wake.hook_fallback":0x7d3c7e,"touch.wake.scheduler_call_target":0x7d3c00
}
MARKER="G2_TARGET_DISPLAY "
W,H=576,288
SRAM_BASE,SRAM_SIZE=0x20000000,0x380000
def require(ok,msg):lab.require(ok,msg)
def replace_once(text,before,after):
    require(text.count(before)==1,"reviewed runtime anchor missing")
    return text.replace(before,after,1)
def revised_model(model,reference,candidate,raw,strict_memory=False):
    # For the exact observed pair only, the nine changed references are
    # observation-only in the selected normal/gate scenario. The parser
    # boundary would be a stop in the UI scenario; that scenario is forbidden.
    audit=t.display_profile_audit(model,reference,candidate)
    changes={x["point"]:int(x["address"],16) for x in audit["changed"]}
    require(audit["points"]==59 and audit["matched"]==50 and changes==EXPECTED_CHANGES,"unexpected display profile change")
    meta=t.identity(raw)
    require(meta["sha256"] in (t.faceclaw.P["sha256"],t.P["observed_raw_candidate"]["sha256"]),"unreviewed display candidate")
    p=json.loads(model["touch-profile.json"])
    require(p["mode"]=="normal" and p["end_mode"]=="gate" and p["reply_mode"]=="valid" and p["pulse"] is True,"unsupported scenario")
    require(p["wake"]["ui"]["return_site"]==4478612,"unexpected return boundary")
    # Explicit new scenario identity; do not alter the immutable upstream file.
    p["main_sha256"]=p["wake"]["raw_sha256"]=meta["sha256"]
    del p["flow"]["forward"]
    del p["wake"]["hook_fallback"]
    del p["wake"]["scheduler_call_target"]
    del p["ui"]["parser_boundary"]
    source=model["run.py"].decode()
    length="memory_policy=BlackwallMemoryPolicy(m,m['sysbus.cpu'],m['sysbus.main'],m['sysbus.itcm'],3829832)"
    source=replace_once(source,length,length.replace("3829832",str(meta["bytes"])))
    source=replace_once(source,"(26,'forward'),","")
    source=replace_once(source,",(39,'parser_boundary')","")
    source=replace_once(source,
       "    if p['case']=='cfw':\n        for tag,address in [(60,0x7d3c00),(61,0x7d3c14),(62,0x7d3c74),(63,0x7d3c7e),(64,0x7d3c8e)]:trace.Watch(tag,address)\n","")
    # The selected normal gate path was already the first conditional branch.
    # Make that boundary explicit: no reference to the obsolete UI stop point.
    source=replace_once(source,"wake['wake_gate'] if p['end_mode']=='gate' else (p['ui']['parser_boundary'] if p['end_mode']=='ui' else flow['receive_return'])","wake['wake_gate']")
    anchor="    File.WriteAllText('/work-output/touch.json',json.dumps(result));Console.WriteLine('BLACKWALL_TOUCH_RUNTIME '+json.dumps(result))\n"
    observer=(
      "    if not m.IsPaused:raise ValueError('native frame not paused')\n"
      "    frame_gpu=g.GpuCommandDevice\n"
      "    before_pc=int(cpu.PC.RawValue);before_instructions=int(cpu.ExecutedInstructions)\n"
      "    frame_address=int(frame_gpu.CompleteScreenAddress)\n"
      "    frame_size=len(frame_gpu.CompleteScreenFrameBytes)\n"
      "    if frame_size!=165888 or not 0x20000000<=frame_address<=0x20380000-frame_size:raise ValueError('native frame extent')\n"
      f"    mapped=b.ReadBytes({t.BASE},{meta['bytes']},True)\n"
      f"    if len(mapped)!={meta['bytes']}:raise ValueError('native main extent')\n"
      "    File.WriteAllBytes('/work-output/mapped-main.bin',mapped)\n"
      "    if not m.IsPaused or before_pc!=int(cpu.PC.RawValue) or before_instructions!=int(cpu.ExecutedInstructions):raise ValueError('read changed paused CPU')\n"
      "    frame_record=dict(address=frame_address,size=frame_size,pc=before_pc,instructions=before_instructions,paused=True,frame_serial=int(frame_gpu.CompleteScreenCaptures))\n"
      f"    Console.WriteLine('{MARKER}'+json.dumps(frame_record));Console.Out.Flush()\n"
    )
    if strict_memory:
        observer=replace_once(observer, f"    Console.WriteLine('{MARKER}'+json.dumps(frame_record));Console.Out.Flush()\n", "    frame_record['reserved_accesses']=int(m['sysbus.activationWork'].AccessCount)\n"+f"    Console.WriteLine('{MARKER}'+json.dumps(frame_record));Console.Out.Flush()\n")
    source=replace_once(source,anchor,anchor+observer)
    result=dict(model)
    result["run.py"]=source.encode()
    result["touch-profile.json"]=json.dumps(p,sort_keys=True).encode()
    return result
def read_file(root,name,limit):
    path=root/name
    require(path.is_file() and path.resolve()==path and path.stat().st_size<=limit,"invalid private evidence file")
    return path.read_bytes()
def logged(log,prefix):
    values=[x[len(prefix):] for x in log.splitlines() if x.startswith(prefix)]
    require(len(values)==1,"missing or duplicate native marker")
    return json.loads(values[0])
def assess(boot,touch,record,frame,sram,mapped,meta,profile,strict_memory=False):
    # Native boot/render and touch evidence are checked together, not inferred
    # from the presence of a PNG or a successful exit.
    checks={
      "mapped_main":len(mapped)==meta["bytes"] and t.digest(mapped)==meta["sha256"],
      "paused":record.get("paused") is True and type(record.get("instructions")) is int and record["instructions"]>0,
      "callback":boot.get("callback",{}).get("stopped") is True and boot.get("callback",{}).get("pc")==profile["wake"]["ui"]["return_site"],
      "same_context":boot.get("pc")==touch.get("pc")==record.get("pc") and boot.get("ticks")==touch.get("ticks"),
      "touch":touch.get("stopped") is True and touch.get("overflow") is False and all(type(touch.get(k)) is int and touch[k]==v for k,v in (("irq_entries",1),("handler_calls",1),("event_completed",1),("event_chunks",4))),
      "faults":all(type(touch.get(k)) is int and touch[k]==0 for k in ("cfsr","hfsr","memory_violations")),
      "guards":isinstance(touch.get("guards"),list) and len(touch["guards"])==len(t.GUARDS) and {x.get("name") for x in touch["guards"]}==set(t.GUARDS) and all(type(x.get("accesses")) is int and x["accesses"]==0 for x in touch["guards"]),
      "gpu":boot.get("frame") is True and boot.get("gpu_rejections")==0 and boot.get("gpu_fault")=="" and boot.get("instructions",0)>0 and type(record.get("frame_serial")) is int and record["frame_serial"]>0 and record["frame_serial"]==boot.get("frame_serial"),
      "frame":len(frame)==W*H and len(set(frame))>1 and max(frame,default=255)<=15 and boot.get("nonzero")==sum(x!=0 for x in frame) and record.get("size")==W*H,
    }
    address=record.get("address")
    checks["stopped_sram"]=type(address) is int and SRAM_BASE<=address<=SRAM_BASE+SRAM_SIZE-W*H and len(sram)==SRAM_SIZE and len(frame)==W*H and sram[address-SRAM_BASE:address-SRAM_BASE+W*H]==frame
    if strict_memory:
        checks["reserved_guard"]=type(record.get("reserved_accesses")) is int and record["reserved_accesses"]==0
    return {"passed":all(checks.values()),"checks":checks,"checks_passed":sum(checks.values()),"checks_total":len(checks),"mapped_sha256":t.digest(mapped),"pixels_compared":len(frame),"frame_sha256":t.digest(frame),"nonzero":sum(v!=0 for v in frame),"scope":"native main reset to touch/wake/fallback frame; version-specific trace-only exclusions","full_boot_verified":False,"physical_device_verified":False,"custom_hud_verified":False}
def execute(root,model,raw,strict_memory=False):
    meta=t.identity(raw);root.mkdir(mode=0o700);exports=root/"exports";exports.mkdir(mode=0o700)
    for name,data in model.items():(root/name).write_bytes(data)
    (root/"main.bin").write_bytes(raw)
    for name,size in (("sram-fill.bin",0x380000),("itcm-fill.bin",0x40000)):(root/name).write_bytes(b"\xa5"*size)
    p=lab.PINS["renode"];name="g2-display-"+uuid.uuid4().hex
    command=["docker","run","--rm","-i","--name",name,"--pull","never","--platform",p["platform"],
       "--network","none","--memory","768m","--cpus","1","--pids-limit","128","--cap-drop","ALL","--security-opt","no-new-privileges",
       "--mount",f"type=bind,source={root},target=/work,readonly","--mount",f"type=bind,source={exports},target=/work-output",
       p["image"],"--disable-gui","--console","-p","-e","quit","/work/probe.resc"]
    try:
        code=t.native_console_run(command,root,root/"native.log",420)
        log=read_file(root,"native.log",16*1024*1024).decode(errors="replace")
        markers={k:sum(line.startswith(k) for line in log.splitlines()) for k in (MARKER,"BLACKWALL_TOUCH_RUNTIME ","BLACKWALL_TOUCH_RUNTIME_ERROR ","BLACKWALL_RUNTIME_ERROR ")}
        stock.emit(stage="display-native-diagnostics",candidate_sha256=meta["sha256"],exit_code=code,markers=markers)
        require(code==0 and markers[MARKER]==1 and markers["BLACKWALL_TOUCH_RUNTIME "]==1 and not markers["BLACKWALL_TOUCH_RUNTIME_ERROR "] and not markers["BLACKWALL_RUNTIME_ERROR "] and not any(x in log for x in ("There was an error executing","Could not compile")),"native display execution failed")
        boot=json.loads(read_file(exports,"family-boot.json",1024*1024))
        touch=json.loads(read_file(exports,"touch.json",4*1024*1024))
        require(touch==logged(log,"BLACKWALL_TOUCH_RUNTIME "),"native touch export mismatch")
        require(t.digest(read_file(root,"main.bin",t.CAPACITY))==meta["sha256"],"input changed")
        return assess(boot,touch,logged(log,MARKER),read_file(exports,"family-screen.bin",W*H),read_file(exports,"touch-sram.bin",SRAM_SIZE),read_file(exports,"mapped-main.bin",t.CAPACITY),meta,json.loads(model["touch-profile.json"]),strict_memory=strict_memory)
    finally:
        subprocess.run(["docker","rm","-f",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20,check=False)
def qualify(root,model,reference,candidate,strict_memory=False,combined=False,blackwall=None):
    # Identical reviewed observation subset for both, except exact image
    # identity and the memory guard length. The historical 38 audit stays intact.
    stock.emit(stage="display-scenario",status="reviewed-observation-subset",excluded=sorted(EXPECTED_CHANGES),execution_tested=False)
    prefix="display"
    if strict_memory:
        try:
            from . import memory_reference
        except ImportError:
            import memory_reference
        model,evidence=memory_reference.strict_probe(model)
        prefix="strict-display"
        stock.emit(stage="reserved-display-diagnostic",status="diagnostic-only",**evidence)
    if combined:
        require(strict_memory and blackwall is not None,"combined candidate prerequisites")
        try:
            from . import stock_alias_candidate as alias, stock_nor_candidate as sn, nor_window_probe as nw, nor_persistence_probe as np
        except ImportError:
            import stock_alias_candidate as alias, stock_nor_candidate as sn, nor_window_probe as nw, nor_persistence_probe as np
        raw=model["strict.cs"]
        require(raw==nw.source(blackwall,"models/faceclaw38/strict.cs"),"exact faceclaw model source")
        changed=sn.replace_class(raw,nw.storage_class(raw),np.candidate_class(np.source(blackwall,"tools/renode-mspi1-pio.cs")))
        model={**model,"strict.cs":changed,"board.repl":alias.derive_board(model["board.repl"])}
        prefix="combined-display"
        stock.emit(stage="combined-display-derivation",status="diagnostic-only",changed_declarations=["itcm","sram","activationWork"],nor_class_sha256=sn.CANDIDATE_SHA,extra_backing_bytes=0,trustzone_permissions_verified=False)
    control=execute(root/(prefix+"-control"),revised_model(model,reference,candidate,reference,strict_memory),reference,strict_memory)
    stock.emit(stage=prefix+"-control",status="passed" if control["passed"] else "failed",**control)
    if not control["passed"]:return 1
    result=execute(root/(prefix+"-target"),revised_model(model,reference,candidate,candidate,strict_memory),candidate,strict_memory)
    stock.emit(stage=prefix+"-target",status="passed" if result["passed"] else "failed",**result)
    return 0 if result["passed"] else 1
