"""Isolated shared backing alias diagnostic, not G2 TrustZone qualification.
Ambiq DS-A510B-1p1p0 June 2026, p34 table 4: ITCM 0x10000000 and
DTCM 0x30000000 alias their canonical ranges; Secure SW only when TZ enabled.
Renode multi-registration is a storage test, not a security implementation.
"""
import json
from pathlib import Path
import struct
import subprocess
import tempfile
try:
    from . import lab, live_monitor, ram_boundary_probe as rb
except ImportError:
    import lab, live_monitor, ram_boundary_probe as rb

# Distinct offsets, both directions, both end points; no added backing.
PAIRS=((0x100,0x10000100),(0x3fffc,0x1003fffc),
       (0x20000200,0x30000200),(0x2007fffc,0x3007fffc))
MAILBOX=rb.MAILBOX
BASE=rb.BASE
def board():
    text=rb.board()
    for name,base,alias in (("itcm",0,0x10000000),("sram",0x20000000,0x30000000)):
        anchor=f"{name}: Memory.MappedMemory @ sysbus 0x{base:08x}"
        lab.require(text.count(anchor)==1,"alias declaration mismatch")
        text=text.replace(anchor,f"{name}: Memory.MappedMemory @ {{ sysbus 0x{base:08x}; sysbus 0x{alias:08x} }}")
    return text

def guest():
    code=[];fix=[];literals=[]
    def load(reg,address):
        if address not in literals:literals.append(address)
        fix.append((len(code),reg,literals.index(address)));code.append(0)
    load(2,MAILBOX)
    for i,(base,alias) in enumerate(PAIRS):
        # Write canonical, read alias, then write alias and read canonical.
        for j,(write,read) in enumerate(((base,alias),(alias,base))):
            k=i*2+j
            load(1,write);code.extend((0x2000|(0x41+k),0x6008))
            load(1,read);code.extend((0x6808,0x6010|(k<<6)))
    code.append(0xe7fe)
    if len(code)%2:code.append(0xbf00)
    offset=8+len(code)*2
    for pos,reg,index in fix:
        delta=offset+index*4-((8+pos*2+4)&~3)
        lab.require(0<=delta<=1020 and delta%4==0,"literal offset")
        code[pos]=0x4800|(reg<<8)|(delta//4)
    return struct.pack("<II",0x2007fb00,BASE+9)+struct.pack("<"+"H"*len(code),*code)+struct.pack("<"+"I"*len(literals),*literals)

def expected():
    return list(range(0x41,0x49))+[v for i in range(4) for v in [0x42+2*i]*2]+[0,0]

def assess(output):
    vals=[v for l in output.splitlines() if (v:=live_monitor.parse_values(l)) is not None]
    lab.require(vals==expected(),"alias shared backing or fault mismatch")
    lab.require(not any(s in output for s in (b"There was an error executing",b"This machine has aborted",b"Could not compile",b"non existing peripheral")),"alias harness failure")
    return dict(passed=True,guest_readbacks=8,host_readbacks=8,cfsr=0,hfsr=0,
                extra_backing_bytes=0,trustzone_permissions_verified=False,physical_device_verified=False,
                scope="isolated synthetic alias shared backing, not security or full-board mapping")

def run():
    lab.inspect_image()
    with tempfile.TemporaryDirectory(prefix="g2-alias-") as folder:
        root=Path(folder);root.chmod(0o755)
        (root/"board.repl").write_text(board());(root/"program.bin").write_bytes(guest())
        addresses=[MAILBOX+4*i for i in range(8)]+[x for pair in PAIRS for x in pair]+[0xe000ed28,0xe000ed2c]
        (root/"smoke.resc").write_text('mach create "g2-alias"\nmachine LoadPlatformDescription @/work/board.repl\nsysbus LoadBinary @/work/program.bin 0x438000\ncpu VectorTableOffset 0x438000\nemulation RunFor "0.001"\n'+''.join(f"sysbus ReadDoubleWord 0x{a:08x}\n" for a in addresses)+"quit\n")
        p=subprocess.run(lab.smoke_command(root),capture_output=True,timeout=120)
        out=p.stdout+b"\n"+p.stderr;print(out.decode(errors="replace"))
        lab.require(p.returncode==0,"alias monitor exit")
        return assess(out)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
