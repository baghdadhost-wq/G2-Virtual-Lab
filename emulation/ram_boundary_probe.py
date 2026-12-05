"""Isolated M55 test of the canonical reference RAM extents, not silicon parity.

The board uses only the already documented ITCM/DTCM/system-SRAM regions.
No extra guest RAM, firmware binaries, or new assumptions about aliases.
The synthetic guest writes distinct values at both endpoints of each region,
then loads every value back and copies them to a non-overlapping mailbox.
"""
import json
from pathlib import Path
import struct
import subprocess
import tempfile
try:
    from . import lab, live_monitor, memory_reference
except ImportError:
    import lab, live_monitor, memory_reference

BASE = 0x438000
MAILBOX = 0x20000100
ADDRESSES = tuple(address for start,size in memory_reference.REFERENCE.values()
                  for address in (start,start+size-4))
VALUES = tuple(0x31+i for i in range(len(ADDRESSES)))

def board():
    # Keep the existing synthetic CPU/NVIC/flash test harness; it is not a
    # measured clock or a full board. Source the canonical RAM map once.
    raw = (lab.ROOT/"emulation/smoke.repl").read_text()
    anchor = "sram: Memory.MappedMemory @ sysbus 0x20000000\n    size: 0x80000"
    lab.require(raw.count(anchor)==1,"unexpected synthetic SRAM declaration")
    mapped = "\n".join(f"{name}: Memory.MappedMemory @ sysbus 0x{start:08x}\n    size: 0x{size:x}"
                      for name,(start,size) in memory_reference.REFERENCE.items())
    return raw.replace(anchor,mapped)

def guest():
    code=[]; fixups=[]; literals=(*ADDRESSES,MAILBOX)
    def ldr_literal(register,index):
        fixups.append((len(code),register,index));code.append(0)
    for i,value in enumerate(VALUES):
        ldr_literal(1,i)
        code.extend((0x2000|value,0x6008)) # movs r0,value; str r0,[r1]
    ldr_literal(2,len(ADDRESSES))
    for i in range(len(ADDRESSES)):
        ldr_literal(1,i)
        code.extend((0x6808,0x6010|(i<<6))) # ldr r0,[r1]; str r0,[r2,#4*i]
    code.append(0xe7fe)
    if len(code)%2:code.append(0xbf00)
    literal_offset=8+len(code)*2
    for pos,register,index in fixups:
        pc=(8+pos*2+4)&~3
        delta=literal_offset+index*4-pc
        lab.require(0<=delta<=1020 and delta%4==0,"literal offset")
        code[pos]=0x4800|(register<<8)|(delta//4)
    return struct.pack("<II",0x2007fb00,BASE+9)+struct.pack("<"+"H"*len(code),*code)+struct.pack("<"+"I"*len(literals),*literals)

def script():
    reads=(*ADDRESSES,*(MAILBOX+4*i for i in range(len(ADDRESSES))),0xe000ed28,0xe000ed2c)
    return ('mach create "g2-ram-boundary"\nmachine LoadPlatformDescription @/work/board.repl\n'
            'sysbus LoadBinary @/work/program.bin 0x438000\ncpu VectorTableOffset 0x438000\n'
            'emulation RunFor "0.001"\n'+''.join(f"sysbus ReadDoubleWord 0x{a:08x}\n" for a in reads)+"quit\n")

def assess(output):
    values=[v for line in output.splitlines() if (v:=live_monitor.parse_values(line)) is not None]
    lab.require(values==[*VALUES,*VALUES,0,0],"RAM endpoint, CPU readback or fault mismatch")
    lab.require(not any(x in output for x in (b"Could not compile",b"There was an error executing",b"This machine has aborted",b"Out of memory.")),"native diagnostic failure")
    return {"passed":True,"addresses":[hex(a) for a in ADDRESSES],"guest_readbacks":len(VALUES),"host_readbacks":len(VALUES),
            "reference_ram_bytes":sum(size for _,size in memory_reference.REFERENCE.values()),
            "cfsr":0,"hfsr":0,"scope":"synthetic M55 canonical mapped RAM endpoints; not aliases, silicon timing or physical capacity",
            "physical_device_verified":False}

def run():
    lab.inspect_image()
    with tempfile.TemporaryDirectory(prefix="g2-ram-boundary-") as folder:
        root=Path(folder);root.chmod(0o755)
        (root/"program.bin").write_bytes(guest())
        (root/"board.repl").write_text(board())
        (root/"smoke.resc").write_text(script())
        p=subprocess.run(lab.smoke_command(root),capture_output=True,timeout=120)
        output=p.stdout+b"\n"+p.stderr
        print(output.decode(errors="replace"))
        lab.require(p.returncode==0,"native RAM monitor exit")
        return assess(output)

if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
