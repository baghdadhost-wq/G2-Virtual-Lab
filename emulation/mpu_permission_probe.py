"""Native isolated read/write versus read-only MPU test.

Uses exact frozen upstream minimal CPU fixture and linker, not the full G2 board.
The guest itself configures MPU and handles exceptions. No host CPU/state edits.
Failure means the selected emulator did not demonstrate the architectural contract.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import sys
try:
    from . import lab, board_audit, live_monitor, stock
except ImportError:
    import lab, board_audit, live_monitor, stock

PINS={"tests/fixtures/m55-minimal.repl":"b3c2a933075351093e1a36c8f140fdbbeefc64cf",
      "tests/fixtures/m55-exceptions-smoke.ld":"78ef8e234e04b5d4e57db3272373039ea716290e"}
OLD=0x12345678
NEW=0x87654321
TARGET=0x20001000

def assess(words,read_only):
    lab.require(type(read_only) is bool and len(words)==13 and all(type(x) is int for x in words),"MPU evidence schema")
    status,ctrl,read,attempt,exception,cfsr,hfsr,mmfar,value,regions,actual,hw_cfsr,hw_hfsr=words
    lab.require(ctrl==5 and read==OLD and attempt==0x51 and regions>0,"MPU setup or read failed")
    if read_only:
        lab.require((status,exception,cfsr,hfsr,mmfar,value,actual,hw_cfsr,hw_hfsr)==
                    (0xfa17,4,0x82,0,TARGET,OLD,OLD,0x82,0),"read-only protection not demonstrated")
    else:
        lab.require((status,exception,cfsr,hfsr,mmfar,value,actual,hw_cfsr,hw_hfsr)==
                    (0x600d,0,0,0,0,NEW,NEW,0,0),"read-write control failed")
    return {"passed":True,"read_only":read_only,"mailbox":words[:10],"target_after":actual,
            "cfsr":hw_cfsr,"hfsr":hw_hfsr,"physical_device_verified":False,
            "scope":"synthetic privileged read-only/read-write MPU region; not complete MPU or physical G2"}

CODE=0x4770202a

def assess_execute(words,execute_never):
    lab.require(type(execute_never) is bool and len(words)==13 and all(type(x) is int for x in words),"MPU execute evidence schema")
    status,ctrl,read,attempt,exception,cfsr,hfsr,mmfar,value,regions,actual,hw_cfsr,hw_hfsr=words
    lab.require(ctrl==5 and read==CODE and attempt==0x51 and regions>0 and actual==CODE,"MPU executable region setup or bytes changed")
    if execute_never:
        # IACCVIOL does not set MMARVALID, so MMFAR is not meaningful.
        lab.require((status,exception,cfsr,hfsr,value,hw_cfsr,hw_hfsr)==
                    (0xfa17,4,1,0,0,1,0),"execute-never protection not demonstrated")
    else:
        lab.require((status,exception,cfsr,hfsr,value,hw_cfsr,hw_hfsr)==
                    (0x600d,0,0,0,42,0,0),"executable control failed")
    return {"passed":True,"execute_never":execute_never,"mailbox":words[:10],"target_after":actual,
            "cfsr":hw_cfsr,"hfsr":hw_hfsr,"physical_device_verified":False,
            "scope":"synthetic privileged MPU executable/execute-never region; not complete MPU or physical G2"}

def assess_privilege(words,privileged_only):
    # The first read occurs privileged; the attempt marker comes from the
    # guest reading CONTROL after demotion. The handler reads as privileged.
    result=assess(words,privileged_only)
    lab.require(words[9]>=4,"insufficient MPU regions")
    result.pop("read_only")
    result["privileged_only"]=privileged_only
    result["scope"]="synthetic unprivileged thread store against privileged-only or shared RW region"
    return result

def run(repo,clang,lld):
    repo=lab.check_upstream(repo);lab.inspect_image()
    for name,sha in PINS.items():
        lab.require(board_audit.git_blob_sha((repo/name).read_bytes())==sha,"upstream fixture identity")
    sys.path.insert(0,str(repo/"tools"))
    from run_renode_m55_probe import execute
    compiler=subprocess.check_output([str(clang),"--version"],text=True,timeout=15).splitlines()[0]
    with tempfile.TemporaryDirectory(prefix="g2-mpu-permission-") as folder:
        root=Path(folder)
        for case,mode,fixture,define,verify in (
                ("read-write",False,"mpu_permission_fixture.c","READ_ONLY",assess),
                ("read-only",True,"mpu_permission_fixture.c","READ_ONLY",assess),
                ("execute-allowed",False,"mpu_execute_fixture.c","EXECUTE_NEVER",assess_execute),
                ("execute-never",True,"mpu_execute_fixture.c","EXECUTE_NEVER",assess_execute),
                ("unprivileged-allowed",False,"mpu_privilege_fixture.c","PRIVILEGED_ONLY",assess_privilege),
                ("unprivileged-denied",True,"mpu_privilege_fixture.c","PRIVILEGED_ONLY",assess_privilege)):
            cap=root/case;cap.mkdir(mode=0o700)
            (cap/"board.repl").write_bytes((repo/"tests/fixtures/m55-minimal.repl").read_bytes())
            (cap/"fixture.ld").write_bytes((repo/"tests/fixtures/m55-exceptions-smoke.ld").read_bytes())
            (cap/"fixture.c").write_bytes((lab.ROOT/"emulation"/fixture).read_bytes())
            execute([str(clang),"--target=arm-none-eabi","-mcpu=cortex-m55","-mthumb","-O1","-ffreestanding",
                     "-fno-builtin","-nostdlib","-fuse-ld="+str(lld),"-Wl,-T,"+str(cap/"fixture.ld"),
                     "-D"+define+"="+str(int(mode)),str(cap/"fixture.c"),"-o",str(cap/"fixture.elf")],cap,"compiler")
            addresses=[0x20000000+4*i for i in range(10)]+[TARGET,0xe000ed28,0xe000ed2c]
            (cap/"probe.resc").write_text('mach create "g2-mpu-permission"\nmachine LoadPlatformDescription @/work/board.repl\n'
                 'sysbus LoadELF @/work/fixture.elf\nemulation RunFor "00:00:00.010"\n'+
                 ''.join(f"sysbus ReadDoubleWord 0x{a:08x}\n" for a in addresses)+"quit\n")
            command=["docker","run","--rm","--network","none","--memory","512m","--cpus","1","--pids-limit","128",
                     "--cap-drop","ALL","--security-opt","no-new-privileges","--mount",f"type=bind,source={cap},target=/work,readonly",
                     lab.PINS["renode"]["image_id"],"--disable-gui","--console","-p","-e","quit","/work/probe.resc"]
            try:log=execute(command,cap,"renode",timeout=60)
            except Exception:
                if (cap/"renode.log").is_file():print((cap/"renode.log").read_text(errors="replace")[-8000:])
                raise
            raw=log.encode()
            words=[v for line in raw.splitlines() if (v:=live_monitor.parse_values(line)) is not None]
            stock.emit(stage="mpu-observation",status="observed",case=case,words=words)
            lab.require(not any(s in raw for s in (b"Could not compile",b"There was an error executing",b"This machine has aborted",b"OutOfMemoryException")),"MPU harness failure")
            result=verify(words,mode)
            stock.emit(stage="mpu-permission",status="passed",case=case,**result,compiler=compiler,
                       elf_sha256=hashlib.sha256((cap/"fixture.elf").read_bytes()).hexdigest())
    return 0

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True);p.add_argument("--clang",type=Path,required=True);p.add_argument("--lld",type=Path,required=True);a=p.parse_args()
    try:sys.exit(run(a.blackwall,a.clang,a.lld))
    except Exception as exc:
        stock.emit(stage="mpu-permission",status="failed",error_type=type(exc).__name__,reason=str(exc))
        sys.exit(1)
