"""Run independent GPIO input-bank candidate with actual M55 synthetic guest.

No firmware, physical pin levels, GPIO configuration, interrupts or timing are
inferred from this test. Unknown banks are intentionally not zero-filled.
"""
import json
import re
import struct
import subprocess
import tempfile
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

if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
