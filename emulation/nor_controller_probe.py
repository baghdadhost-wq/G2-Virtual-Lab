"""Frozen stock board MSPI controller program/reset contract.
Host MMIO drives existing controller; synthetic CPU only advances virtual time.
No physical program latency, original firmware or actual power loss claim.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid
try:
    from . import lab, stock, board_audit, nor_window_probe as nw, timing_probe
except ImportError:
    import lab, stock, board_audit, nor_window_probe as nw, timing_probe
MARK=b"G2_NOR_CONTROLLER "
SETUP="""import json
from System import Console
from Antmicro.Renode.Core import EmulationManager
from Antmicro.Renode.Time import TimeInterval
m=monitor.Machine;b=m.SystemBus;g=m['sysbus.guard'];p=g.Mspi1Power;q=g.Mspi1Config.Pio
backing=q.ArrayBacking
def need(v,label):
    if not v:raise Exception(label)
def advance(us):
    EmulationManager.Instance.CurrentEmulation.RunFor(TimeInterval.FromMicroseconds(us))
def peek(address,length):
    ok,data=backing.TryRead(address,length)
    need(ok,'backing read')
    return [int(x) for x in data]
def record(phase):
    Console.WriteLine('G2_NOR_CONTROLLER '+json.dumps(dict(phase=phase,starts=int(q.PageProgramStarts),completions=int(q.PageProgramCompletions),committed=int(q.ProgramBytesCommitted),busy=bool(q.ProgramBusy),wel=bool(q.WriteEnabled),page=peek(0x1fc1000,6),tail=peek(0x1fc10fc,4),cfsr=int(b.ReadDoubleWord(0xe000ed28)),hfsr=int(b.ReadDoubleWord(0xe000ed2c)),guards=int(g.AccessCount)+int(m['sysbus.guard_iom7_tail'].AccessCount))))
    Console.Out.Flush()
need(p.TryWrite(0x8000,True),'local-ready')
p.ReadStatus()
g.WriteDoubleWord(0x3110,0xa4234)
b.WriteDoubleWord(0x40061084,0x3010061)
b.WriteDoubleWord(0x4006100c,0xb7)
b.WriteDoubleWord(0x40061000,0xc1)
advance(10)
need(q.FourByteAddressMode,'EN4B')
b.WriteDoubleWord(0x4006100c,6)
b.WriteDoubleWord(0x40061000,0xc1)
advance(10)
need(q.WriteEnabled,'WREN')
b.WriteDoubleWord(0x40061004,0)
b.WriteDoubleWord(0x40061008,0x1fc10fe)
b.WriteDoubleWord(0x4006100c,2)
b.WriteDoubleWord(0x40061000,(7<<16)|0xe1)
b.WriteDoubleWord(0x40061010,0x04030201)
advance(10)
b.WriteDoubleWord(0x40061010,0xa9070605)
advance(10)
record('pending')
"""
COMMIT="""advance(1000)
record('completed')
g.Reset();backing.Reset()
record('reset')
advance(1000)
record('later')
"""
CANCEL="""g.Reset();backing.Reset()
record('reset')
advance(1000)
record('later')
"""
KEYS={"phase","starts","completions","committed","busy","wel","page","tail","cfsr","hfsr","guards"}
def assess(output,cancel):
    rows=[json.loads(line[len(MARK):]) for line in output.splitlines() if line.startswith(MARK)]
    phases=["pending","reset","later"] if cancel else ["pending","completed","reset","later"]
    lab.require([r.get("phase") for r in rows]==phases,"controller phase evidence")
    for r in rows:
        lab.require(set(r)==KEYS and all(type(r[k]) is int and r[k]>=0 for k in ("starts","completions","committed","cfsr","hfsr","guards")) and r["cfsr"]==r["hfsr"]==r["guards"]==0,"controller fault evidence")
        lab.require(type(r["busy"]) is bool and type(r["wel"]) is bool,"controller status")
        phase=r["phase"];durable=not cancel and phase!="pending"
        lab.require(r["page"]==([3,4,5,6,7,255] if durable else [255]*6) and r["tail"]==([255,255,1,2] if durable else [255]*4),"durable bytes mismatch")
        expected=(1,0,0,True,True) if phase=="pending" else (1,1,7,False,False) if phase=="completed" else (0,0,0,False,False)
        lab.require(tuple(r[k] for k in ("starts","completions","committed","busy","wel"))==expected,"controller phase state mismatch")
    lab.require(not any(x in output for x in (b"There was an error executing",b"This machine has aborted",b"Could not compile")),"controller harness")
    return dict(passed=True,cancel_pending=cancel,phases=phases,committed_bytes=0 if cancel else 7,guest_mmio_verified=False,physical_device_verified=False)
def run(repo):
    repo=lab.check_upstream(repo);lab.inspect_image()
    model=nw.source(repo,"models/stock24/strict.cs")
    board=(repo/"models/stock24/board.repl").read_bytes()
    lab.require(board_audit.git_blob_sha(board)==board_audit.BOARD_PINS["stock24"],"board identity")
    results=[]
    for cancel in (False,True):
        with tempfile.TemporaryDirectory(prefix="g2-nor-controller-") as folder:
            root=Path(folder);root.chmod(0o755)
            (root/"strict.cs").write_bytes(model);(root/"board.repl").write_bytes(board)
            (root/"program.bin").write_bytes(timing_probe.program())
            (root/"test.py").write_text(SETUP+(CANCEL if cancel else COMMIT))
            (root/"smoke.resc").write_text('include @/work/strict.cs\nmach create "g2-nor-controller"\nmachine LoadPlatformDescription @/work/board.repl\nsysbus LoadBinary @/work/program.bin 0x438000\ncpu VectorTableOffset 0x438000\ninclude @/work/test.py\nquit\n')
            name="g2-nor-controller-"+uuid.uuid4().hex;cmd=lab.smoke_command(root);cmd[3:3]=["-i","--name",name]
            read_fd,write_fd=os.pipe()
            try:
                p=subprocess.run(cmd,stdin=read_fd,capture_output=True,timeout=120)
                output=p.stdout+b"\n"+p.stderr;print(output.decode(errors="replace"))
                lab.require(p.returncode==0,"controller monitor exit")
                results.append(assess(output,cancel))
            finally:
                os.close(read_fd);os.close(write_fd)
                subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=10,check=False)
    stock.emit(stage="nor-controller",status="passed",cases=results,scope="host-driven MMIO on exact frozen stock board with synthetic CPU; virtual program latency only",physical_device_verified=False)
    return 0
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True)
    try:sys.exit(run(p.parse_args().blackwall))
    except Exception as exc:
        stock.emit(stage="nor-controller",status="failed",error_type=type(exc).__name__,reason=str(exc));sys.exit(1)
