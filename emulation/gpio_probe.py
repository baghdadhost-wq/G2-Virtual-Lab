"""Run independent GPIO input-bank candidate with actual M55 synthetic guest.

No firmware, physical pin levels, GPIO configuration, interrupts or timing are
inferred from this test. Unknown banks are intentionally not zero-filled.
"""
import json
import re
import struct
import subprocess
import tempfile
import os
import uuid
from pathlib import Path
try:
    from . import lab, live_monitor
except ImportError:
    import lab, live_monitor

def guest():
    # Read RD4 twice from distinct instruction addresses; read RD0 once.
    # Store three words in SRAM then loop. Literal addresses follow code.
    # ldr r1, [pc,#16]; ldr r2,[pc,#20]; ldr r0,[r1]; str r0,[r2];
    # ldr r0,[r1]; str r0,[r2,#4]; ldr r1,[pc,#8]; ldr r0,[r1];
    # str r0,[r2,#8]; b .; literal RD4, SRAM, RD0.
    return struct.pack("<II10H3I", 0x2007fb00, 0x438009,
                       0x4904, 0x4a05, 0x6808, 0x6010,
                       0x6808, 0x6050, 0x4903, 0x6808,
                       0x6090, 0xe7fe, 0x40010414, 0x20000000, 0x40010404)

VALUES = [0x91234567, 0x91234567, 0x08000001, 0, 0]
SCRIPT = """include @/work/gpio_inputs.cs
mach create "g2-gpio-probe"
machine LoadPlatformDescription @/work/board.repl
sysbus.gpioInputs Drive 4 0x91234567 0xffffffff
sysbus.gpioInputs Drive 0 0x08000001 0xffffffff
sysbus LoadBinary @/work/program.bin 0x438000
cpu VectorTableOffset 0x438000
emulation RunFor "0.001"
sysbus ReadDoubleWord 0x20000000
sysbus ReadDoubleWord 0x20000004
sysbus ReadDoubleWord 0x20000008
sysbus ReadDoubleWord 0xE000ED28
sysbus ReadDoubleWord 0xE000ED2C
quit
"""
def assess(output):
    values = [v for line in output.splitlines()
              if (v := live_monitor.parse_values(line)) is not None]
    lab.require(values == VALUES, "native GPIO read or fault mismatch")
    lab.require(not any(x in output for x in
                    (b"Could not compile", b"There was an error executing", b"G2 GPIO unknown")), "monitor failed")
    return {"passed":True, "reads":3, "values":values[:3], "cfsr":0, "hfsr":0,
            "scope":"synthetic M55 RD0/RD4 word reads at distinct guest PCs; explicit test inputs",
            "physical_device_verified":False, "original_firmware_tested":False}

def run():
    lab.inspect_image()
    with tempfile.TemporaryDirectory(prefix="g2-gpio-") as folder:
        root=Path(folder);root.chmod(0o755)
        (root/"program.bin").write_bytes(guest())
        (root/"gpio_inputs.cs").write_bytes((lab.ROOT/"emulation/gpio_inputs.cs").read_bytes())
        (root/"board.repl").write_text((lab.ROOT/"emulation/smoke.repl").read_text()+
                  "\ngpioInputs: Miscellaneous.G2KnownGpioInputs @ sysbus 0x40010404\n")
        (root/"smoke.resc").write_text(SCRIPT)
        p=subprocess.run(lab.smoke_command(root),capture_output=True,timeout=120)
        out=p.stdout+b"\n"+p.stderr
        # Only synthetic input/output, no vendor data.
        print(out.decode(errors="replace"))
        lab.require(p.returncode==0,"native GPIO monitor exit")
        return assess(out)

# Each negative guest performs exactly one tested operation, followed by a
# success sentinel. A strict model must reject the operation and prevent the
# sentinel from being stored. This is diagnostic abort, not silicon fault parity.
CASES = {
    "unknown": ("", 0x6808, 1, 0),
    "partial": ("sysbus.gpioInputs Drive 4 0x10000000 0x10000000\n", 0x6808, 1, 0),
    "reset": ("sysbus.gpioInputs Drive 4 0x91234567 0xffffffff\nsysbus.gpioInputs Reset\n", 0x6808, 1, 0),
    "write": ("sysbus.gpioInputs Drive 4 0x91234567 0xffffffff\n", 0x6008, 0, 1),
}
NEG_MARKER = b"G2_GPIO_NEGATIVE "
def negative_guest(operation):
    lab.require(operation in (0x6808,0x6008), "unreviewed GPIO operation")
    # Ready word at SRAM+4; wait for host flag at SRAM+0, then access RD4.
    # If it returns, store success sentinel at SRAM+8 (must never occur).
    # Literals at flash+32 and +36; bne loops to the flag read.
    return struct.pack("<II12H2I",0x2007fb00,0x438009,0x4905,0x4a06,
                       0x202a,0x6050,0x6813,0x2b01,0xd1fc,operation,
                       0x2055,0x6090,0xe7fe,0xbf00,0x40010414,0x20000000)

REPORT = """import json
import time
from System import Console
from Antmicro.Renode.Core import EmulationManager
m=monitor.Machine
g=m['sysbus.gpioInputs']
b=m.SystemBus
# A completed positive prelude proves guest execution before the abort.
# The aborting translation block may not increment ExecutedInstructions.
cpu=m['sysbus.cpu']
pre=int(cpu.ExecutedInstructions)
ready=int(b.ReadDoubleWord(0x20000004))
if not m.IsPaused or pre<=0 or ready!=42 or int(b.ReadDoubleWord(0x20000000))!=0 or int(b.ReadDoubleWord(0x20000008))!=0 or int(g.RejectedReads)+int(g.RejectedWrites)!=0:
    raise ValueError('invalid GPIO prelude')
b.WriteDoubleWord(0x20000000,1)
# Start asynchronously: RunFor can hang when the expected abort stops virtual time.
EmulationManager.Instance.CurrentEmulation.StartAll()
deadline=time.time()+10
while time.time()<deadline and not (m.IsPaused and int(g.RejectedReads)+int(g.RejectedWrites)>0):
    time.sleep(0.01)
if not m.IsPaused or int(g.RejectedReads)+int(g.RejectedWrites)==0:
    raise ValueError('missing GPIO abort boundary')
Console.WriteLine('G2_GPIO_NEGATIVE '+json.dumps(dict(rejected_reads=int(g.RejectedReads),rejected_writes=int(g.RejectedWrites),sentinel=int(b.ReadDoubleWord(0x20000008)),instructions=int(cpu.ExecutedInstructions),pre_instructions=pre,ready=int(b.ReadDoubleWord(0x20000004)),flag=int(b.ReadDoubleWord(0x20000000)),paused=bool(m.IsPaused))))
Console.Out.Flush()
"""
def assess_negative(output,case):
    lab.require(case in CASES,"unknown negative case")
    lines=[line[len(NEG_MARKER):] for line in output.splitlines() if line.startswith(NEG_MARKER)]
    lab.require(len(lines)==1,"missing or duplicate GPIO negative evidence")
    lab.require(not any(x in output for x in (b"Could not compile",b"There was an error executing",b"OutOfMemoryException",b"Out of memory.")),"negative harness error")
    lab.require(b"This machine has aborted" in output,"missing actual Renode abort")
    record=json.loads(lines[0])
    _,_,reads,writes=CASES[case]
    lab.require(set(record)=={"rejected_reads","rejected_writes","sentinel","instructions","pre_instructions","ready","flag","paused"} and record["paused"] is True and all(type(record[k]) is int for k in record if k!="paused"),"negative evidence schema")
    lab.require(record["rejected_reads"]==reads and record["rejected_writes"]==writes and record["sentinel"]==0 and record["ready"]==42 and record["flag"]==1 and record["pre_instructions"]>0 and record["instructions"]>=record["pre_instructions"],"GPIO rejection or sentinel mismatch")
    return {"case":case,**record,"passed":True,"scope":"synthetic guest diagnostic abort; not physical bus fault"}

def run_negative(case):
    lab.require(case in CASES,"unknown negative case")
    setup,operation,_,_=CASES[case]
    with tempfile.TemporaryDirectory(prefix="g2-gpio-negative-") as folder:
        root=Path(folder);root.chmod(0o755)
        (root/"program.bin").write_bytes(negative_guest(operation))
        (root/"gpio_inputs.cs").write_bytes((lab.ROOT/"emulation/gpio_inputs.cs").read_bytes())
        (root/"board.repl").write_text((lab.ROOT/"emulation/smoke.repl").read_text()+"\ngpioInputs: Miscellaneous.G2KnownGpioInputs @ sysbus 0x40010404\n")
        (root/"report.py").write_text(REPORT)
        (root/"smoke.resc").write_text('include @/work/gpio_inputs.cs\nmach create "g2-gpio-negative"\nmachine LoadPlatformDescription @/work/board.repl\n'+setup+'sysbus LoadBinary @/work/program.bin 0x438000\ncpu VectorTableOffset 0x438000\nsysbus WriteDoubleWord 0x20000000 0\nsysbus WriteDoubleWord 0x20000004 0\nsysbus WriteDoubleWord 0x20000008 0\nemulation RunFor "0.001"\ninclude @/work/report.py\nquit\n')
        name="g2-gpio-negative-"+uuid.uuid4().hex
        command=lab.smoke_command(root);command[3:3]=["-i","--name",name]
        # Match the proven Blackwall console launch: keep stdin open until exit.
        read_fd,write_fd=os.pipe()
        try:
            proc=subprocess.run(command,stdin=read_fd,capture_output=True,timeout=120)
            out=proc.stdout+b"\n"+proc.stderr
            print(out.decode(errors="replace"))
            lab.require(proc.returncode==0,"negative monitor exit")
            return assess_negative(out,case)
        finally:
            os.close(read_fd);os.close(write_fd)
            subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=10,check=False)

if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
    for case in CASES:
        print(json.dumps(run_negative(case),sort_keys=True))
