"""Independent S02-S06 component qualification against public pinned inputs.

This is preparation for stage acceptance, not acceptance itself. No vendor
firmware, physical claims, production board changes, or private captures.
Only local tool-path/image adaptations in disposable copies are permitted.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
try:
    from . import lab, stock, board_audit
except ImportError:
    import lab, stock, board_audit

CASES={
 "reset-baseline":("S02","probe_m55_reset_contract.py","7a9ab7bbbdb08b37d0c40a08ba9cc4d65fd2fda7",[]),
 "reset-aware":("S02","probe_m55_reset_contract.py","7a9ab7bbbdb08b37d0c40a08ba9cc4d65fd2fda7",["--reset-aware"]),
 "gpu":("S03","verify_nema_functional_textures.py","6710838c51dcf3cd9b6a9570a6ff3c7c349b6ecc",[]),
 "uart":("S04","verify_uart1_adapter.py","a992bd04788f72eaa3f19d0892d7762b31165ae7",[]),
 "uart-rx":("S04","verify_uart1_adapter.py","a992bd04788f72eaa3f19d0892d7762b31165ae7",["--rx-fifo"]),
 "imu16":("S05","verify_imu_raw_fifo.py","1982e408aab3b0657bd18ea7816748c9fd97ceaa",["--frame-bytes","16"]),
 "imu32":("S05","verify_imu_raw_fifo.py","1982e408aab3b0657bd18ea7816748c9fd97ceaa",["--frame-bytes","32"]),
 "pmic-gpio":("S05","verify_pmic_gpio_storage.py","d9c9dc141f7963c64822431dedc5053d62d90868",[]),
 "uart2-rx":("S04","verify_uart2_receive.py","cf5ad761f47803144b624801e596011b7cef925d",[]),
 "watchdog-extended":("S06","verify_renode_watchdog.py","feffa94d1254cfadb90db5ee474c3841929a44d0",["--case","counter-only","--case","lfrc-div1k","--case","lfrc-div16k","--case","counter-wrap"]),
 "watchdog":("S06","verify_renode_watchdog.py","feffa94d1254cfadb90db5ee474c3841929a44d0",["--case","interrupt-delivery","--case","clock-off","--case","lfrc-div8","--case","restart"])
}
SCOPES={
 "S02":"synthetic CPU reset and NVIC, including known baseline defect",
 "S03":"isolated GPU packing and texture functional policies; no physical panel or live guest",
 "S04":"isolated UART transport only; not BLE ATT, FPC electrical signaling or actual inter-temple runtime",
 "S05":"isolated synthetic IMU FIFO; not actual sensor data, bus integration or physical IRQ",
 "S06":"synthetic watchdog virtual timing and IRQ; no measured clock, battery or power consumption"
}
def adapt(source,case,clang,lld,image):
    changes=[]
    if case.startswith("reset-") or case.startswith("watchdog"):
        changes.extend((("/opt/homebrew/opt/llvm@21/bin/clang",str(clang)),
                        ("/opt/homebrew/opt/lld@21/bin/ld.lld",str(lld))))
    if case in ("uart","uart-rx"):
        changes.append(("blackwall-renode:1.17.0-local",image))
    if case=="gpu":
        changes.append(("'--cpus','1','--mount'","'--cpus','1','--pids-limit','128','--cap-drop','ALL','--security-opt','no-new-privileges','--mount'"))
    for old,new in changes:
        lab.require(source.count(old)==1,"public runner adaptation anchor")
        source=source.replace(old,new,1)
    return source
def validate(case,r):
    lab.require(r.get("passed") is True,"component suite did not pass")
    if case.startswith("reset-"):
        aware=case=="reset-aware"
        checks=r.get("checks")
        lab.require(isinstance(checks,dict) and len(checks)>0 and all(v is True for v in checks.values()),"reset audit checks")
        lab.require(len(r.get("cases",[]))==7 and r.get("reset_aware_model") is aware and
                    r.get("baseline_engine_defect_reproduced") is (not aware) and
                    r.get("declared_synthetic_reset_contract_verified") is aware and
                    r.get("hardware_accessed") is False,"reset audit scope")
        return dict(checks=len(checks),cases=7,baseline_defect_reproduced=not aware,reset_aware=aware)
    if case=="gpu":
        checks=r.get("checks")
        lab.require(isinstance(checks,dict) and set(checks)=={"packing","texture"} and
                    all(type(v) is int and v>0 for v in checks.values()) and r.get("hardware_validated") is False,"GPU scope")
        return dict(checks=checks)
    if case.startswith("watchdog"):
        cases=r.get("cases")
        expected={"interrupt-delivery","clock-off","lfrc-div8","restart"} if case=="watchdog" else {"counter-only","lfrc-div1k","lfrc-div16k","counter-wrap"}
        lab.require(isinstance(cases,dict) and set(cases)==expected and
                    all(v.get("passed") is True and all(v["observed"].get(k)==x for k,x in v["expected"].items()) for v in cases.values()) and r.get("hardware_validated") is False,"watchdog scope")
        return dict(cases=len(cases))
    count=r.get("assertion_count" if case in ("uart","uart-rx") else "count")
    lab.require(type(count) is int and count>0 and isinstance(r.get("checks"),list) and len(r["checks"])==count,"component assertion count")
    if case.startswith("imu"):
        lab.require(r.get("original_firmware_executed") is False and r.get("bus_integration") is False,"IMU scope")
        if case=="imu32":lab.require(r.get("frame_bytes")==32,"IMU frame extent")
    return dict(checks=count)
def run(repo,case,clang,lld):
    repo=lab.check_upstream(repo);lab.inspect_image()
    stage,script,blob,args=CASES[case]
    source=(repo/"tools"/script).read_bytes()
    lab.require(board_audit.git_blob_sha(source)==blob,"exact public runner identity")
    with tempfile.TemporaryDirectory(prefix="g2-parallel-stage-") as folder:
        root=Path(folder);root.chmod(0o700)
        # Copy only public pinned tool and test sources; never modify checkout.
        local=root/"public-source";local.mkdir()
        for name in ("tools","tests"):
            shutil.copytree(repo/name,local/name,ignore=shutil.ignore_patterns("__pycache__"))
        image=lab.PINS["renode"]["image"]
        path=local/"tools"/script
        path.write_text(adapt(source.decode(),case,clang,lld,image))
        home=root/"home";home.mkdir()
        base=home/"Library/Application Support/Blackwall/simulator";base.mkdir(parents=True)
        output=base/"case"
        extra=list(args)
        if case.startswith("watchdog"):extra+=["--image",image]
        env=dict(os.environ,HOME=str(home),PYTHONDONTWRITEBYTECODE="1")
        process=subprocess.run([sys.executable,str(path),str(output),*extra],cwd=local,env=env,capture_output=True,timeout=900)
        # These selected suites use only synthetic public inputs.
        print(process.stdout.decode(errors="replace")[-12000:])
        if process.returncode:
            print(process.stderr.decode(errors="replace")[-6000:])
            # Only public synthetic component logs, bounded in CI.
            for logfile in sorted(output.rglob("*.log"))[:12]:
                if logfile.is_file() and not logfile.is_symlink():
                    with logfile.open("rb") as f:
                        f.seek(max(0,logfile.stat().st_size-8192))
                        print("COMPONENT_DIAGNOSTIC "+str(logfile.relative_to(output)))
                        print(f.read(8192).decode(errors="replace"))
        lab.require(process.returncode==0,"public component runner failed")
        report=output/"audit/report.json" if case.startswith("reset-") else output/"report.json"
        lab.require(report.is_file() and report.stat().st_size<=4*1024*1024,"missing component report")
        result=validate(case,json.loads(report.read_text()))
        stock.emit(stage="parallel-component",lane=stage,case=case,status="passed",source_blob=blob,**result,scope={"pmic-gpio":"Isolated PMIC guest-written GPIO configuration, no pin voltage or IRQ wiring","uart2-rx":"Isolated UART2 clean-byte FIFO; not physical FPC or timing"}.get(case,SCOPES[stage]),stage_accepted=False,physical_device_verified=False)
    return 0
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True);p.add_argument("--case",choices=CASES,required=True);p.add_argument("--clang",type=Path,required=True);p.add_argument("--lld",type=Path,required=True);a=p.parse_args()
    try:sys.exit(run(a.blackwall,a.case,a.clang,a.lld))
    except Exception as exc:
        stock.emit(stage="parallel-component",lane=CASES[a.case][0],case=a.case,status="failed",error_type=type(exc).__name__,reason=str(exc),stage_accepted=False,physical_device_verified=False);sys.exit(1)
