#!/usr/bin/env python3
"""Qualify the exact app-required Faceclaw/45 raw main against the reviewed
Faceclaw/38 native startup model, separately from the official 38 audit.
Never flash, accept arbitrary OTA, change guest registers, or relax upstream pins.
Only aggregate evidence leaves the private disposable workspace.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import uuid
try:
    from . import lab, stock, faceclaw
except ImportError:
    import lab, stock, faceclaw

P=json.loads((lab.ROOT/"emulation/target-firmware.json").read_text())
BASE=P["load_address"]
CAPACITY=P["capacity"]
COMPONENTS={
 "activation.cs":"3dea34f8c0be5bcc9e3b5ea548a1be5a80d74dc6942f92bad8c06c9f3e6140f5",
 "board.repl":"a49cff74fa410454ce274bd8d05f5b392f26128a1541fce501fe35015db7207c",
 "probe.resc":"ba1f50bac7f8f4db9897db79df22184b1588b0bf8ea43986595c0c8c53817feb",
 "run.py":"d852a1390bf6d2e2f1b967ae88654a6d540a70adf9b02053f5529ea41e595908",
 "strict.cs":"45f01e572d6076b1d14b982e44937e7bde45b35fc981de4f7208f23dc7b67598",
 "touch-profile.json":"5b90c0397ebdaf8dbbae1730260c645a00065c7cd690bcd3a28f6a623ae64fcf"
}
GUARDS=("rstgen","guard","wdt","guard_high","ppb_guard","iom2","iom4","iom5","iom6","iom7",
        "guard_iom2_tail","guard_iom4_tail","guard_iom5_tail","guard_iom6_tail","guard_iom7_tail","xip_guard","guard_mram_tail")
MARKER="G2_TARGET_STARTUP "
def require(ok,msg):lab.require(ok,msg)
def digest(data):return hashlib.sha256(data).hexdigest()
def checkout(repo,revision):
    repo=Path(repo).resolve()
    require(subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()==revision,"checkout pin")
    require(not subprocess.check_output(["git","-C",str(repo),"status","--porcelain","--untracked-files=no"],text=True).strip(),"modified checkout")
    return repo
def app_patch(source):
    match=re.search(r"export const CFW_PATCH_SET: FirmwarePatchSet = (\{.*\});\s*$",source,re.S)
    require(match is not None,"app patch manifest format")
    return json.loads(match.group(1))
def verify_target(app,g2flash):
    compatibility=(app/"app/g2/firmware-compat.ts").read_text()
    require(re.search(r"REQUIRED_FACECLAW_FIRMWARE_VERSION\s*=\s*45\s*;",compatibility) is not None,"app revision mismatch")
    require('"Faceclaw/45"' in (g2flash/"patches/settings_ext.c").read_text(),"firmware version mismatch")
    a=app_patch((app/"app/g2/firmware/cfw-patches.ts").read_text())
    m=json.loads((g2flash/"patches/cfw_patches.json").read_text())
    require(a["baseSha256"]==m["base_sha256"]==P["base_bundle_sha256"] and
            a["outputSha256"]==m["output_sha256"]==P["output_bundle_sha256"] and
            a["patches"]==m["patches"],"app and g2flash patch sets differ")
    return len(m["patches"])
def extract_main(path,blackwall,expected):
    require(path.stat().st_size<=faceclaw.P["base_bundle"]["max_bytes"],"bundle limit")
    data=path.read_bytes()
    require(digest(data)==expected,"exact bundle identity mismatch")
    spec=importlib.util.spec_from_file_location("pinned_target_package",blackwall/"tools/blackwall_package.py")
    parser=importlib.util.module_from_spec(spec);sys.modules[spec.name]=parser;spec.loader.exec_module(parser)
    components=[c.payload for c in parser.parse_bundle(data) if c.name=="ota/s200_firmware_ota.bin"]
    require(len(components)==1 and len(components[0])>40,"main component missing")
    return components[0][32:]
def identity(raw):
    require(8<len(raw)<=CAPACITY,"raw main extent")
    sp,pc=struct.unpack_from("<II",raw)
    require(sp==P["stack"] and pc&1 and BASE+8<=(pc&~1)<BASE+len(raw),"unsupported reset vectors")
    return {"bytes":len(raw),"sha256":digest(raw),"initial_sp":sp,"reset_vector":pc}
def components(blackwall):
    model=blackwall/"models/faceclaw38"
    out={}
    for name,sha in COMPONENTS.items():
        data=(model/name).read_bytes()
        require(digest(data)==sha,"model hash mismatch")
        out[name]=data
    return out
def prefix(runtime):
    require(digest(runtime)==COMPONENTS["run.py"],"unreviewed startup source")
    source=runtime.decode("utf-8")
    boundary="    e.PauseAll()\n"
    require(source.count(boundary)>=1,"startup boundary missing")
    return source[:source.index(boundary)+len(boundary)]
def anchors(startup,reference):
    # The reset vector and actual code observation addresses used before the
    # original activation hold. No later touch/HUD ABI compatibility claim.
    addresses={struct.unpack_from("<I",reference,4)[0]&~1}
    addresses.update(map(int,re.findall(r"observer\.AddPoint\('[^']+',(\d+)\)",startup)))
    addresses.update(map(int,re.findall(r"AttachIrqProbe\(m\['sysbus\.cpu'\],(\d+),m\)",startup)))
    addresses.update(map(int,re.findall(r"BlackwallUiActivationHold\(m,m\['sysbus\.cpu'\],(\d+)\)",startup)))
    require(len(addresses)>=50 and P["hold_pc"] in addresses,"incomplete startup anchor extraction")
    require(all(BASE<=x<=BASE+len(reference)-16 for x in addresses),"anchor outside reviewed main")
    return sorted(addresses)
def incompatible(reference,candidate,addresses):
    return [x for x in addresses if reference[x-BASE:x-BASE+16]!=candidate[x-BASE:x-BASE+16]]
def display_profile_audit(model,reference,candidate):
    # Conservative inventory of addresses in the pinned 38 touch/wake profile.
    # These are *observations*, not proof of ABI or a new 45 profile. Never
    # rebind a hash or old injected hook to a different image automatically.
    p=json.loads(model["touch-profile.json"])
    require(p.get("main_sha256")==digest(reference) and
            p["wake"]["raw_sha256"]==digest(reference),"reference touch profile identity")
    points={}
    def visit(node,path):
        for key,value in node.items():
            name=path+"."+key
            if isinstance(value,dict):
                visit(value,name)
            elif type(value) is int and BASE<=value<BASE+len(reference):
                points[name]=value&~1
    visit(p,"touch")
    runtime=model["run.py"].decode("utf-8")
    match=re.findall(r"for tag,address in (\[\(60,0x[0-9a-f]+\).*?\]):trace\.Watch\(tag,address\)",runtime)
    require(len(match)==1,"missing reviewed private hook observations")
    hooks=re.findall(r"\((\d+),(0x[0-9a-f]+)\)",match[0])
    require(len(hooks)==5 and [int(k) for k,_ in hooks]==list(range(60,65)),"unknown private hook observations")
    points.update({"runtime.hook-"+key:int(pc,16) for key,pc in hooks})
    require(len(points)>=50,"incomplete touch profile inventory")
    changes=[]
    for name,pc in sorted(points.items()):
        i=pc-BASE
        require(i>=0 and i+16<=len(reference),"reference code anchor out of bounds")
        if i+16>len(candidate) or reference[i:i+16]!=candidate[i:i+16]:
            changes.append({"point":name,"address":hex(pc)})
    return {"profile":"faceclaw38-touch-wake","points":len(points),
            "matched":len(points)-len(changes),"changed":changes,
            "all_anchors_equal":not changes,"candidate_profile_approved":False,
            "native_display_tested":False}

def startup_runtime(startup,meta,guards=GUARDS):
    length="memory_policy=BlackwallMemoryPolicy(m,m['sysbus.cpu'],m['sysbus.main'],m['sysbus.itcm'],3829832)"
    require(startup.count(length)==1 and startup.count("    e.StartAll()\n")==1,"unexpected memory/start anchor")
    code=startup.replace(length,length.replace("3829832",str(meta["bytes"])))
    code=code.replace("try:\n","try:\n    from System import Console\n    phase='setup'\n    Console.WriteLine('G2_TARGET_PHASE setup');Console.Out.Flush()\n",1)
    # Preserve the exact original startup before the hold. Large host reads
    # before execution may disturb the runtime; verify mapped contents after
    # the guest stops, with CPU state unchanged and strict write guards.
    check="    phase='guest-execution'\n    Console.WriteLine('G2_TARGET_PHASE guest-execution');Console.Out.Flush()\n"
    code=code.replace("    e.StartAll()\n",check+"    e.StartAll()\n")
    return code+(
      "    phase='paused-evidence'\n    Console.WriteLine('G2_TARGET_PHASE paused-evidence');Console.Out.Flush()\n"
      "    cpu=m['sysbus.cpu'];bus=m.SystemBus\n"
      "    from System.IO import File\n"
      "    pc_before=int(cpu.PC.RawValue);instructions_before=int(cpu.ExecutedInstructions)\n"
      "    if not m.IsPaused:raise ValueError('guest is not paused')\n"
      "    phase='mapped-hash'\n    Console.WriteLine('G2_TARGET_PHASE mapped-hash');Console.Out.Flush()\n"
      f"    mapped_main=bus.ReadBytes({BASE},{meta['bytes']},True)\n"
      f"    if len(mapped_main)!={meta['bytes']}:raise ValueError('mapped main extent mismatch')\n"
      "    mapped_bytes=len(mapped_main)\n"
      "    File.WriteAllBytes('/work-output/mapped-main.bin',mapped_main)\n"
      "    del mapped_main\n"
      "    if not m.IsPaused or pc_before!=int(cpu.PC.RawValue) or instructions_before!=int(cpu.ExecutedInstructions):raise ValueError('mapped read changed stopped CPU')\n"
      f"    guard_names={guards!r}\n"
      "    result=dict(mapped_bytes=mapped_bytes,held=bool(activation_hold.Held),paused=bool(m.IsPaused),"
      "pc=int(cpu.PC.RawValue),instructions=int(cpu.ExecutedInstructions),"
      "cfsr=int(bus.ReadDoubleWord(0xe000ed28)),hfsr=int(bus.ReadDoubleWord(0xe000ed2c)),"
      "memory_violations=int(memory_policy.Violations),guard_accesses=sum(int(m['sysbus.'+name].AccessCount) for name in guard_names),"
      "observer_dropped=int(observer.DroppedEvents))\n"
      f"    Console.WriteLine('{MARKER}'+json.dumps(result));Console.Out.Flush()\n"
      "except Exception as error:\n"
      "    from System import Console\n"
      "    Console.WriteLine('G2_TARGET_STARTUP_ERROR '+json.dumps(dict(phase=locals().get('phase','setup'),kind=type(error).__name__)));Console.Out.Flush()\n"
    )
def parse_result(log,meta,mapped):
    matches=[line[len(MARKER):] for line in log.splitlines() if line.startswith(MARKER)]
    require(len(matches)==1 and not any(x in log for x in ("G2_TARGET_STARTUP_ERROR","There was an error executing","Could not compile")),"missing or failed native startup record")
    d=json.loads(matches[0])
    require(set(d)=={"mapped_bytes","held","paused","pc","instructions","cfsr","hfsr","memory_violations","guard_accesses","observer_dropped"},"startup evidence schema")
    require(type(d["mapped_bytes"]) is int and d["mapped_bytes"]==meta["bytes"] and len(mapped)==meta["bytes"] and digest(mapped)==meta["sha256"],"native mapped identity mismatch")
    require(all(type(d[k]) is int and d[k]>=0 for k in ("pc","instructions","cfsr","hfsr","memory_violations","guard_accesses","observer_dropped")) and type(d["held"]) is bool and type(d["paused"]) is bool,"native evidence types")
    passed=(d["held"] and d["paused"] and d["pc"]==P["hold_pc"] and d["instructions"]>0 and all(d[k]==0 for k in ("cfsr","hfsr","memory_violations","guard_accesses","observer_dropped")))
    return {**d,"loaded_sha256":digest(mapped),"passed":passed,"scope":"main reset to original activation hold","full_boot_verified":False,"physical_device_verified":False}
def native_console_run(command,root,log,timeout):
    # Match the pinned Blackwall runner: prevent EOF on the redirected console
    # while the original guest is still executing.
    read_fd,write_fd=os.pipe()
    try:
        with log.open("xb") as output:
            result=subprocess.run(command,cwd=root,stdin=read_fd,stdout=output,
                                  stderr=subprocess.STDOUT,timeout=timeout)
        return result.returncode
    finally:
        os.close(read_fd);os.close(write_fd)

def execute(root,model,raw,guards=GUARDS):
    meta=identity(raw)
    root.mkdir(mode=0o700)
    (root/"exports").mkdir(mode=0o700)
    for name,data in model.items():
        if name=="run.py":data=startup_runtime(prefix(data),meta,guards).encode()
        (root/name).write_bytes(data)
    (root/"main.bin").write_bytes(raw)
    for name,size in (("sram-fill.bin",0x380000),("itcm-fill.bin",0x40000)):
        (root/name).write_bytes(b"\xa5"*size)
    name="g2-target-"+uuid.uuid4().hex
    p=lab.PINS["renode"]
    cmd=["docker","run","--rm","-i","--name",name,"--pull","never","--platform",p["platform"],
         "--network","none","--memory","768m","--cpus","1","--pids-limit","128","--cap-drop","ALL",
         "--security-opt","no-new-privileges","--mount",f"type=bind,source={root},target=/work,readonly",
         "--mount",f"type=bind,source={root/'exports'},target=/work-output",
         p["image"],"--disable-gui","--console","-p","-e","quit","/work/probe.resc"]
    try:
        code=native_console_run(cmd,root,root/"native.log",240)
        log=root/"native.log"
        require(log.stat().st_size<=16*1024*1024,"native log bound")
        data=log.read_text(errors="replace")
        # Only allowlisted phase labels, exception class names and fixed diagnostic flags.
        phases=[x for x in ("setup","mapped-hash","guest-execution","paused-evidence") if "G2_TARGET_PHASE "+x in data]
        error_types=[]
        for line in data.splitlines():
            if line.startswith("G2_TARGET_STARTUP_ERROR "):
                try:
                    kind=json.loads(line.split(" ",1)[1]).get("kind","unknown")
                    if isinstance(kind,str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}",kind):error_types.append(kind)
                except (ValueError,AttributeError):pass
        stock.emit(stage="native-diagnostics",candidate_sha256=meta["sha256"],exit_code=code,phases=phases,error_types=error_types,record_count=sum(line.startswith(MARKER) for line in data.splitlines()),compile_error="Could not compile" in data,monitor_error="There was an error executing" in data,native_trap=code==133,native_abort=code==134,oom_or_kill=code==137,native_segv=code==139,crash_marker=any(x in data for x in ("Fatal error","Native Crash Reporting","Trace/breakpoint trap","Stack overflow","Assertion failed")))
        require(code==0,"native process failed")
        require(digest((root/"main.bin").read_bytes())==meta["sha256"],"read-only input changed")
        mapped=root/'exports'/'mapped-main.bin'
        require(mapped.is_file() and mapped.resolve()==mapped and mapped.stat().st_size==meta['bytes'],'native mapped main export missing or wrong extent')
        return parse_result(data,meta,mapped.read_bytes())
    finally:
        subprocess.run(["docker","rm","-f",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20,check=False)
def run(blackwall,old,new,app,mode='startup'):
    blackwall=lab.check_upstream(blackwall);old=faceclaw.check_g2flash(old)
    new=checkout(new,P["g2flash_revision"]);app=checkout(app,P["app_revision"])
    lab.inspect_image();os.umask(0o077)
    stage="target-patch-identity"
    with tempfile.TemporaryDirectory(prefix="g2-target-private-") as folder:
        root=lab.external(folder,blackwall,old,new,app)
        try:
            count=verify_target(app,new)
            stock.emit(stage=stage,status="passed",revision=45,patches=count,app_revision=P["app_revision"],bundle_sha256=P["output_bundle_sha256"])
            stage="reconstruct"
            faceclaw.fetch(root/"base.bin")
            for tag,repo,sha in (("38",old,faceclaw.P["patched_bundle_sha256"]),("45",new,P["output_bundle_sha256"])):
                output=root/(tag+".bin")
                code=stock.private_run([sys.executable,"-B",str(repo/"patches/apply_patches.py"),str(root/"base.bin"),str(repo/"patches/cfw_patches.json"),str(output)],repo,root/(tag+".log"),120)
                require(code==0,"patch application failed")
                require(output.stat().st_size<=faceclaw.P["base_bundle"]["max_bytes"],"patched bundle too large")
                require(digest(output.read_bytes())==sha,"patched bundle identity mismatch")
            reference=extract_main(root/"38.bin",blackwall,faceclaw.P["patched_bundle_sha256"])
            require(len(reference)==faceclaw.P["bytes"] and digest(reference)==faceclaw.P["sha256"],"reference raw identity")
            candidate=extract_main(root/"45.bin",blackwall,P["output_bundle_sha256"])
            refmeta=identity(reference);meta=identity(candidate)
            observed=P["observed_raw_candidate"]
            require(all(meta[k]==observed[k] for k in ("bytes","sha256","initial_sp","reset_vector")) and meta["sha256"]!=refmeta["sha256"],"candidate raw identity differs from independently observed reconstruction")
            stock.emit(stage=stage,status="passed",reference=refmeta,candidate=meta)
            stage="startup-compatibility"
            model=components(blackwall);source=prefix(model["run.py"]);points=anchors(source,reference)
            mismatches=incompatible(reference,candidate,points)
            ok=not mismatches and meta["reset_vector"]==refmeta["reset_vector"]
            stock.emit(stage=stage,status="passed" if ok else "blocked",anchors=len(points),matched=len(points)-len(mismatches),mismatch_addresses=[hex(x) for x in mismatches],reset_equal=meta["reset_vector"]==refmeta["reset_vector"],candidate_executed=False)
            if not ok:return 1
            stage="display-profile-audit"
            display=display_profile_audit(model,reference,candidate)
            stock.emit(stage=stage,status="inventory-only" if display["all_anchors_equal"] else "blocked",**display)
            if mode in ("display","strict-display","combined-display"):
                stage="target-native-display"
                try:
                    from . import target_display
                except ImportError:
                    import target_display
                return target_display.qualify(root,model,reference,candidate,strict_memory=mode in ("strict-display","combined-display"),combined=mode=="combined-display",blackwall=blackwall)
            if mode=="strict-memory":
                stage="reserved-memory-diagnostic"
                try:
                    from . import memory_reference
                except ImportError:
                    import memory_reference
                probe, evidence=memory_reference.strict_probe(model)
                stock.emit(stage=stage,status="diagnostic-only",**evidence)
                for tag,raw in (("38",reference),("45",candidate)):
                    stage="reserved-memory-"+tag
                    result=execute(root/("strict-"+tag),probe,raw,GUARDS+("activationWork",))
                    stock.emit(stage=stage,status="passed" if result["passed"] else "failed",**result)
                    if not result["passed"]:return 1
                return 0
            require(mode=="startup","invalid qualification mode")
            stage="baseline-native-startup"
            control=execute(root/"control",model,reference)
            stock.emit(stage=stage,status="passed" if control["passed"] else "failed",**control)
            if not control["passed"]:return 1
            stage="candidate-native-startup"
            result=execute(root/"candidate",model,candidate)
            stock.emit(stage=stage,status="passed" if result["passed"] else "failed",**result)
            return 0 if result["passed"] else 1
        except Exception as e:
            stock.emit(stage=stage,status="failed",error_type=type(e).__name__,full_boot_verified=False,physical_device_verified=False)
            return 1
def main():
    parser=argparse.ArgumentParser()
    for name in ("blackwall","g2flash38","g2flash45","app"):
        parser.add_argument("--"+name,required=True,type=Path)
    parser.add_argument('--mode',choices=['startup','display','strict-memory','strict-display','combined-display'],default='startup')
    a=parser.parse_args()
    try:return run(a.blackwall,a.g2flash38,a.g2flash45,a.app,a.mode)
    except Exception as e:
        stock.emit(stage="preflight",status="failed",error_type=type(e).__name__,full_boot_verified=False)
        return 1
if __name__=="__main__":sys.exit(main())
