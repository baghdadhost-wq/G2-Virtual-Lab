"""Measure virtual instruction cadence, not physical clock or cycle accuracy.
Use the same synthetic spin loop on the two already observed emulator rates:
10 MIPS initial and 167 MIPS later. These are not MHz measurements.
"""
import json
from pathlib import Path
import struct
import subprocess
import tempfile
try:
    from . import lab, live_monitor
except ImportError:
    import lab, live_monitor
RATES=(10,167)
MARK=b"G2_TIMING "
REPORT="""import json
from System import Console
m=monitor.Machine
cpu=m['sysbus.cpu']
Console.WriteLine('G2_TIMING '+json.dumps(dict(instructions=int(cpu.ExecutedInstructions),progress=int(m.SystemBus.ReadDoubleWord(0x20000100)),paused=bool(m.IsPaused),cfsr=int(m.SystemBus.ReadDoubleWord(0xe000ed28)),hfsr=int(m.SystemBus.ReadDoubleWord(0xe000ed2c)))))
Console.Out.Flush()
"""
def assess(output,rate):
    rows=[json.loads(x[len(MARK):]) for x in output.splitlines() if x.startswith(MARK)]
    lab.require(rate in RATES and len(rows)==2,"timing records")
    for r in rows:
        lab.require(set(r)=={"instructions","progress","paused","cfsr","hfsr"} and r["paused"] is True and
                    all(type(r[k]) is int for k in ("instructions","progress","cfsr","hfsr")) and r["cfsr"]==r["hfsr"]==0,"timing evidence")
    delta=rows[1]["instructions"]-rows[0]["instructions"]
    progress=rows[1]["progress"]-rows[0]["progress"]
    lab.require(rows[0]["progress"]>0 and progress>0 and abs(delta-3*progress)<=3,"active guest loop did not demonstrate instruction progress")
    # 1 ms of virtual time, compare to configured instruction budget;
    # allow 1% translation-block quantization, not a physical tolerance.
    lab.require(abs(delta-rate*1000)<=rate*10,"virtual instruction cadence mismatch")
    return dict(rate_mips=rate,instructions_first=rows[0]["instructions"],instructions_second=rows[1]["instructions"],
                delta=delta,guest_progress=progress,virtual_interval_us=1000,physical_timing_verified=False)
def program():
    # LDR r1, literal; MOVS r0,0; loop: ADDS r0,1; STR r0,[r1];
    # B loop; alignment NOP; literal. Never use a single self-branch,
    # which the engine can optimize into an idle wait.
    return struct.pack("<II6HI",0x2007fb00,0x438009,0x4902,0x2000,0x3001,0x6008,0xe7fc,0xbf00,0x20000100)
def run():
    lab.inspect_image()
    results=[]
    for rate in RATES:
        with tempfile.TemporaryDirectory(prefix="g2-timing-") as folder:
            root=Path(folder);root.chmod(0o755)
            board=(lab.ROOT/"emulation/smoke.repl").read_text()
            import re
            board,count=re.subn(r"(?m)^    PerformanceInMips: [0-9]+$",f"    PerformanceInMips: {rate}",board)
            lab.require(count==1,"synthetic timing anchor")
            (root/"board.repl").write_text(board)
            (root/"program.bin").write_bytes(program())
            (root/"report.py").write_text(REPORT)
            (root/"smoke.resc").write_text('mach create "g2-timing"\nmachine LoadPlatformDescription @/work/board.repl\nsysbus LoadBinary @/work/program.bin 0x438000\ncpu VectorTableOffset 0x438000\nemulation RunFor "0.001"\ninclude @/work/report.py\nemulation RunFor "0.001"\ninclude @/work/report.py\nquit\n')
            p=subprocess.run(lab.smoke_command(root),capture_output=True,timeout=120)
            out=p.stdout+b"\n"+p.stderr;print(out.decode(errors="replace"))
            lab.require(p.returncode==0 and b"There was an error executing" not in out,"timing harness")
            results.append(assess(out,rate))
    return dict(passed=True,cases=results,scope="configured virtual instruction rate only; no cycle or silicon timing")
if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
