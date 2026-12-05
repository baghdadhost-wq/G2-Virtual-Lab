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
CANCEL_DRIVER=GUEST_SETUP[:GUEST_SETUP.index("advance(1000)\nrecord('completed')")]+nc.CANCEL
# Preserve the already qualified guest program; the erase fixture extends it.
ERASE_DRIVER=GUEST_SETUP[:GUEST_SETUP.index("g.Reset();backing.Reset()")]+"""
# Guest writes WREN, erase address and opcode. No host MSPI writes.
phase(8);need(q.WriteEnabled,'neighbor WREN')
phase(9);advance(1000);need(q.PageProgramCompletions==2,'first neighbor committed')
phase(10);need(q.WriteEnabled,'neighbor WREN')
phase(11);advance(1000);need(q.PageProgramCompletions==3,'second neighbor committed')
need(peek(0x1fc0ffc,4)+peek(0x1fc2000,4)==[17,34,51,68,85,102,119,136],'neighbor seed')
phase(12);need(q.WriteEnabled,'erase WREN')
phase(13)
def erase_record(label):
    ok,data=backing.TryRead(0x1fc1000,4096)
    need(ok and len(data)==4096,'sector extent')
    Console.WriteLine('G2_GUEST_ERASE '+json.dumps(dict(phase=label,starts=int(q.SectorEraseStarts),completions=int(q.SectorEraseCompletions),busy=bool(q.EraseBusy),wel=bool(q.WriteEnabled),sector_non_ff=sum(1 for x in data if int(x)!=255),neighbors=peek(0x1fc0ffc,4)+peek(0x1fc2000,4),guards=int(g.AccessCount)+int(m['sysbus.guard_iom7_tail'].AccessCount),cfsr=int(b.ReadDoubleWord(0xe000ed28)),hfsr=int(b.ReadDoubleWord(0xe000ed2c)))))
    Console.Out.Flush()
erase_record('pending')
advance(1000)
erase_record('completed')
g.Reset();backing.Reset()
erase_record('reset')
advance(1000)
erase_record('later')
"""
ERASE_CANCEL_DRIVER=ERASE_DRIVER.replace("advance(1000)\nerase_record('completed')\n","")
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
# Same virtual timer, same CPU and guest, change only emulator instruction
# budget at paused boundaries. Check both transition directions.
SWITCH_DRIVER=TICK_DRIVER.replace("for n in range(4):","for n,rate in enumerate((10,167,10,167)):\n    c.PerformanceInMips=rate").replace("sample=n,ready=","sample=n,rate=int(c.PerformanceInMips),ready=")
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
def assess_cancel(out):
    result=nc.assess(out,True)
    r=rows(out,GUEST_MARK)
    lab.require(len(r)==4,"cancel guest phase count")
    prev=0
    for n,x in enumerate(r,2):
        lab.require(set(x)=={"phase","ack","fault","instructions"} and x["phase"]==x["ack"]==n and x["fault"]==0 and type(x["instructions"]) is int and x["instructions"]>prev,"cancel guest evidence")
        prev=x["instructions"]
    result.update(guest_mmio_verified=True,guest_phases=4,original_firmware_verified=False)
    return result
def assess_erase(out,cancel=False):
    # Earlier program must have completed and been observed before erase.
    base=rows(out,nc.MARK)
    lab.require(len(base)==2,"program precondition")
    for x,phase in zip(base,("pending","completed")):
        lab.require(x["phase"]==phase and x["starts"]==1 and x["guards"]==x["cfsr"]==x["hfsr"]==0,"program precondition state")
    lab.require(base[0]["committed"]==0 and base[1]["committed"]==7 and base[1]["page"]==[3,4,5,6,7,255] and base[1]["tail"]==[255,255,1,2],"program precondition content")
    r=rows(out,GUEST_MARK)
    lab.require(len(r)==13 and r[6]=={"status":64},"erase guest command count")
    prev=0
    for n,x in enumerate(r[:6]+r[7:],2):
        lab.require(set(x)=={"phase","ack","fault","instructions"} and x["phase"]==x["ack"]==n and x["fault"]==0 and type(x["instructions"]) is int and x["instructions"]>prev,"erase guest command evidence")
        prev=x["instructions"]
    rows_erase=rows(out,b"G2_GUEST_ERASE ")
    lab.require([x.get("phase") for x in rows_erase]==(["pending","reset","later"] if cancel else ["pending","completed","reset","later"]),"erase phases")
    for x in rows_erase:
        lab.require(set(x)=={"phase","starts","completions","busy","wel","sector_non_ff","neighbors","guards","cfsr","hfsr"} and x["guards"]==x["cfsr"]==x["hfsr"]==0 and x["neighbors"]==[17,34,51,68,85,102,119,136],"erase guard/neighbor evidence")
        expected=(1,0,True,True,7) if x["phase"]=="pending" else (1,1,False,False,0) if x["phase"]=="completed" else (0,0,False,False,7 if cancel else 0)
        lab.require(tuple(x[k] for k in ("starts","completions","busy","wel","sector_non_ff"))==expected,"erase completion or content mismatch")
    return dict(passed=True,guest_mmio_verified=True,sector_bytes=4096,cancel_pending_erase=cancel,neighbor_samples=8,guest_phases=12,physical_device_verified=False,original_firmware_verified=False)
def assess_switch(out):
    r=rows(out,TICK_MARK)
    lab.require(len(r)==4 and [x.get("rate") for x in r]==[10,167,10,167],"rate transition evidence")
    previous=0
    for x,rate in zip(r,(10,167,10,167)):
        lab.require(type(x["instructions"]) is int and x["instructions"]-previous==rate*5000,"rate transition instruction budget")
        previous=x["instructions"]
    # Reuse existing cadence and fault gate without weakening it.
    stripped=[]
    for x in r:
        y=dict(x);y.pop("rate")
        stripped.append(TICK_MARK+json.dumps(y).encode())
    result=assess_tick(b"\n".join(stripped),10)
    result.pop("rate_mips")
    result.update(rate_sequence=[10,167,10,167],single_process=True,physical_timing_verified=False)
    return result
def monitor(repo,clang,lld,case,rate=10):
    with tempfile.TemporaryDirectory(prefix="g2-guest-hw-") as folder:
        root=Path(folder);root.chmod(0o755)
        if case in ("nor","nor-cancel","nor-erase","nor-erase-cancel"):
            board=(repo/"models/stock24/board.repl").read_bytes()
            lab.require(board_audit.git_blob_sha(board)==board_audit.BOARD_PINS["stock24"],"board identity")
            (root/"strict.cs").write_bytes(nw.source(repo,"models/stock24/strict.cs"))
            driver={"nor":GUEST_SETUP,"nor-cancel":CANCEL_DRIVER,"nor-erase":ERASE_DRIVER,"nor-erase-cancel":ERASE_CANCEL_DRIVER}[case]
            include="include @/work/strict.cs\n";fixture="guest_nor_erase_fixture.c" if case in ("nor-erase","nor-erase-cancel") else "guest_nor_fixture.c"
        else:
            raw=(lab.ROOT/"emulation/smoke.repl").read_text()
            raw,n=re.subn(r"(?m)^    PerformanceInMips: [0-9]+$",f"    PerformanceInMips: {rate}",raw)
            lab.require(n==1,"timing anchor");board=raw.encode()
            driver=SWITCH_DRIVER if case=="systick-switch" else TICK_DRIVER;include="";fixture="systick_fixture.c"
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
            if case=="nor":report=assess_nor(out)
            elif case=="nor-cancel":report=assess_cancel(out)
            elif case in ("nor-erase","nor-erase-cancel"):report=assess_erase(out,case=="nor-erase-cancel")
            elif case=="systick-switch":report=assess_switch(out)
            else:report=assess_tick(out,rate)
            report["elf_sha256"]=hashlib.sha256((root/"fixture.elf").read_bytes()).hexdigest()
            return report
        finally:
            os.close(read_fd);os.close(write_fd)
            subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=10,check=False)
def run(repo,clang,lld,case):
    repo=lab.check_upstream(repo);lab.inspect_image()
    compiler=subprocess.check_output([str(clang),"--version"],text=True,timeout=15).splitlines()[0]
    result=[monitor(repo,clang,lld,case,r) for r in ((10,167) if case=="systick" else (10,))]
    stock.emit(stage="guest-hardware",status="passed",case=case,results=result,compiler=compiler,physical_device_verified=False)
    return 0
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True);p.add_argument("--clang",type=Path,required=True);p.add_argument("--lld",type=Path,required=True);p.add_argument("--case",choices=("nor","systick","nor-cancel","nor-erase","systick-switch","nor-erase-cancel"),required=True);a=p.parse_args()
    try:sys.exit(run(a.blackwall,a.clang,a.lld,a.case))
    except Exception as exc:
        stock.emit(stage="guest-hardware",status="failed",case=a.case,error_type=type(exc).__name__,reason=str(exc));sys.exit(1)
