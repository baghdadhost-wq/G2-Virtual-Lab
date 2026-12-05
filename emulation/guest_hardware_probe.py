"""Independent guest-driven MSPI and virtual SysTick diagnostics.
No vendor firmware, physical timing, or production board changes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import uuid
try:
    from . import lab, stock, board_audit, nor_window_probe as nw, nor_controller_probe as nc
except ImportError:
    import lab, stock, board_audit, nor_window_probe as nw, nor_controller_probe as nc
LINKER="""ENTRY(reset)
MEMORY {
 CODE (rx) : ORIGIN = 0x438000, LENGTH = 64K
 SRAM (rw) : ORIGIN = 0x20000000, LENGTH = 512K
}
SECTIONS {
 .vectors : { KEEP(*(.vectors)) } > CODE
 .text : { *(.text*) *(.rodata*) } > CODE
 /DISCARD/ : { *(.ARM.exidx*) *(.comment*) }
}
"""
GUEST_MARK=b"G2_GUEST_NOR "
TICK_MARK=b"G2_GUEST_TICK "
GUEST_SETUP=nc.SETUP[:nc.SETUP.index("need(p.TryWrite")]
GUEST_SETUP+="""
# Host provides only explicit ready/power/clock fixture and mailbox commands.
# MSPI register and FIFO writes are exclusively from compiled guest code.
need(p.TryWrite(0x8000,True),'local-ready')
p.ReadStatus();g.WriteDoubleWord(0x3110,0xa4234)
advance(100)
need(b.ReadDoubleWord(0x20000104)==1,'guest-ready')
def phase(n):
    b.WriteDoubleWord(0x20000100,n)
    advance(100)
    need(b.ReadDoubleWord(0x20000104)==n and b.ReadDoubleWord(0x2000010c)==0,'guest phase '+str(n))
    Console.WriteLine('G2_GUEST_NOR '+json.dumps(dict(phase=n,ack=int(b.ReadDoubleWord(0x20000104)),fault=int(b.ReadDoubleWord(0x2000010c)),instructions=int(m['sysbus.cpu'].ExecutedInstructions))))
    Console.Out.Flush()
phase(2);need(q.FourByteAddressMode,'guest EN4B')
phase(3);need(q.WriteEnabled,'guest WREN')
phase(4);phase(5)
record('pending')
advance(1000)
record('completed')
phase(6);phase(7)
need(b.ReadDoubleWord(0x20000108)==0x40,'guest status read')
Console.WriteLine('G2_GUEST_NOR '+json.dumps(dict(status=int(b.ReadDoubleWord(0x20000108)))))
Console.Out.Flush()
g.Reset();backing.Reset()
record('reset')
advance(1000)
record('later')
"""
TICK_DRIVER="""import json
from System import Console
from Antmicro.Renode.Core import EmulationManager
from Antmicro.Renode.Time import TimeInterval
m=monitor.Machine;b=m.SystemBus;c=m['sysbus.cpu']
for n in range(4):
    EmulationManager.Instance.CurrentEmulation.RunFor(TimeInterval.FromMicroseconds(5000))
    Console.WriteLine('G2_GUEST_TICK '+json.dumps(dict(sample=n,ready=int(b.ReadDoubleWord(0x20000100)),ticks=int(b.ReadDoubleWord(0x20000104)),fault=int(b.ReadDoubleWord(0x20000108)),cfsr=int(b.ReadDoubleWord(0xe000ed28)),hfsr=int(b.ReadDoubleWord(0xe000ed2c)),paused=bool(m.IsPaused),instructions=int(c.ExecutedInstructions))))
    Console.Out.Flush()
"""
def rows(out,mark):
    return [json.loads(s[len(mark):]) for s in out.splitlines() if s.startswith(mark)]
def assess_nor(out):
    result=nc.assess(out,False)
    r=rows(out,GUEST_MARK)
    lab.require(len(r)==7 and r[-1]=={"status":64},"guest status evidence")
    prev=0
    for n,x in enumerate(r[:-1],2):
        lab.require(set(x)=={"phase","ack","fault","instructions"} and x["phase"]==x["ack"]==n and type(x["instructions"]) is int and x["instructions"]>prev and x["fault"]==0,"guest command evidence")
        prev=x["instructions"]
    result.update(guest_mmio_verified=True,guest_status_read=64,guest_phases=6,original_firmware_verified=False)
    return result
def assess_tick(out,rate):
    r=rows(out,TICK_MARK)
    lab.require(rate in (10,167) and len(r)==4,"SysTick evidence")
    for n,x in enumerate(r):
        lab.require(set(x)=={"sample","ready","ticks","fault","cfsr","hfsr","paused","instructions"} and x["sample"]==n and x["ready"]==42 and x["paused"] is True and x["fault"]==x["cfsr"]==x["hfsr"]==0 and all(type(x[k]) is int for k in ("ticks","instructions")) and x["instructions"]>0,"SysTick sample")
    lab.require(r[0]["ticks"] in (4,5) and all(b["ticks"]-a["ticks"]==5 and b["instructions"]>a["instructions"] for a,b in zip(r,r[1:])),"virtual timer cadence mismatch")
    return dict(passed=True,rate_mips=rate,virtual_interval_us=5000,ticks=[x["ticks"] for x in r],physical_timing_verified=False)
def monitor(repo,clang,lld,case,rate=10):
    with tempfile.TemporaryDirectory(prefix="g2-guest-hw-") as folder:
        root=Path(folder);root.chmod(0o755)
        if case=="nor":
            board=(repo/"models/stock24/board.repl").read_bytes()
            lab.require(board_audit.git_blob_sha(board)==board_audit.BOARD_PINS["stock24"],"board identity")
            (root/"strict.cs").write_bytes(nw.source(repo,"models/stock24/strict.cs"))
            driver=GUEST_SETUP;include="include @/work/strict.cs\n";fixture="guest_nor_fixture.c"
        else:
            raw=(lab.ROOT/"emulation/smoke.repl").read_text()
            raw,n=re.subn(r"(?m)^    PerformanceInMips: [0-9]+$",f"    PerformanceInMips: {rate}",raw)
            lab.require(n==1,"timing anchor");board=raw.encode()
            driver=TICK_DRIVER;include="";fixture="systick_fixture.c"
        (root/"board.repl").write_bytes(board);(root/"fixture.ld").write_text(LINKER)
        (root/"fixture.c").write_bytes((lab.ROOT/"emulation"/fixture).read_bytes())
        proc=subprocess.run([str(clang),"--target=arm-none-eabi","-mcpu=cortex-m55","-mthumb","-O1","-ffreestanding","-fno-builtin","-nostdlib","-fuse-ld="+str(lld),"-Wl,-T,"+str(root/"fixture.ld"),str(root/"fixture.c"),"-o",str(root/"fixture.elf")],capture_output=True,timeout=30)
        if proc.returncode:print(proc.stderr.decode(errors="replace"));raise ValueError("guest compile failure")
        (root/"driver.py").write_text(driver)
        (root/"smoke.resc").write_text(include+'mach create "g2-guest-hardware"\nmachine LoadPlatformDescription @/work/board.repl\nsysbus LoadELF @/work/fixture.elf\ncpu VectorTableOffset 0x438000\ninclude @/work/driver.py\nquit\n')
        name="g2-guest-hw-"+uuid.uuid4().hex;cmd=lab.smoke_command(root);cmd[3:3]=["-i","--name",name]
        read_fd,write_fd=os.pipe()
        try:
            p=subprocess.run(cmd,stdin=read_fd,capture_output=True,timeout=120)
            out=p.stdout+b"\n"+p.stderr;print(out.decode(errors="replace"))
            lab.require(p.returncode==0 and not any(x in out for x in (b"There was an error executing",b"This machine has aborted",b"Could not compile")),"native guest harness")
            report=assess_nor(out) if case=="nor" else assess_tick(out,rate)
            report["elf_sha256"]=hashlib.sha256((root/"fixture.elf").read_bytes()).hexdigest()
            return report
        finally:
            os.close(read_fd);os.close(write_fd)
            subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=10,check=False)
def run(repo,clang,lld,case):
    repo=lab.check_upstream(repo);lab.inspect_image()
    compiler=subprocess.check_output([str(clang),"--version"],text=True,timeout=15).splitlines()[0]
    result=[monitor(repo,clang,lld,case,r) for r in ((10,) if case=="nor" else (10,167))]
    stock.emit(stage="guest-hardware",status="passed",case=case,results=result,compiler=compiler,physical_device_verified=False)
    return 0
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True);p.add_argument("--clang",type=Path,required=True);p.add_argument("--lld",type=Path,required=True);p.add_argument("--case",choices=("nor","systick"),required=True);a=p.parse_args()
    try:sys.exit(run(a.blackwall,a.clang,a.lld,a.case))
    except Exception as exc:
        stock.emit(stage="guest-hardware",status="failed",case=a.case,error_type=type(exc).__name__,reason=str(exc));sys.exit(1)
