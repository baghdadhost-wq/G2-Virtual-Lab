#!/usr/bin/env python3
"""Bounded interactive Renode control proof with an original synthetic M55 guest.
No vendor image, RF, external listener, generic monitor commands, or physical access.
This is the H016 transport prerequisite, NOT a live stock/custom firmware bridge.
"""
import argparse
import json
import os
from pathlib import Path
import re
import selectors
import struct
import subprocess
import sys
import tempfile
import time
import uuid
try:
    from . import lab
except ImportError:
    import lab

def guest():
    # ldr r1,[pc,#8]; loop: ldr r0,[r1]; adds r0,1; str r0,[r1,#4];
    # b loop; nop; .word 0x20000000. Guest updates the output from host input.
    return struct.pack("<II6HI", 0x2007fb00, 0x438009,
                       0x4902, 0x6808, 0x3001, 0x6048, 0xe7fb, 0xbf00, 0x20000000)

INIT = """mach create "g2-live-synthetic"
machine LoadPlatformDescription @/work/smoke.repl
sysbus LoadBinary @/work/program.bin 0x438000
cpu VectorTableOffset 0x438000
"""
ANSI = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")
VALUE = re.compile(rb"^\s*(?:0x)([0-9a-fA-F]{1,8})\s*$")

def parse_values(line):
    line = ANSI.sub(b"", line).replace(b"\r", b"")
    m = VALUE.fullmatch(line)
    return None if m is None else int(m.group(1), 16)

def commands(value):
    lab.require(type(value) is int and 0 <= value <= 0xfffffffe, "invalid synthetic input")
    return (f"sysbus WriteDoubleWord 0x20000000 0x{value:08x}\n"
            'emulation RunFor "0.001"\n'
            "sysbus ReadDoubleWord 0x20000004\n"
            "sysbus ReadDoubleWord 0xE000ED28\n"
            "sysbus ReadDoubleWord 0xE000ED2C\n")

def verify_reply(value, values):
    lab.require(values == [value+1, 0, 0], "guest result or fault mismatch")
    return values[0]

def docker_command(folder, name):
    p=lab.PINS["renode"]
    return ["docker","run","--rm","-i","--name",name,"--pull","never",
            "--platform",p["platform"],"--network","none","--memory","1g","--cpus","1",
            "--pids-limit","128","--cap-drop","ALL","--security-opt","no-new-privileges",
            "--mount",f"type=bind,source={folder},target=/work,readonly",
            p["image"],"--disable-gui","--console","-p","/work/live.resc"]

class Monitor:
    def __init__(self, proc):
        self.proc=proc
        self.pending=b""
        self.lines=0
        self.total=0
    def ask(self, value, seconds=30):
        self.proc.stdin.write(commands(value).encode("ascii"))
        self.proc.stdin.flush()
        deadline=time.monotonic()+seconds
        values=[]
        with selectors.DefaultSelector() as sel:
            sel.register(self.proc.stdout, selectors.EVENT_READ)
            while len(values)<3:
                while b"\n" in self.pending and len(values)<3:
                    line,self.pending=self.pending.split(b"\n",1)
                    self.lines+=1
                    lab.require(self.lines<=10000,"monitor output line limit")
                    v=parse_values(line)
                    if v is not None:values.append(v)
                if len(values)==3:break
                remain=deadline-time.monotonic()
                lab.require(remain>0 and sel.select(remain),"monitor response timeout")
                chunk=os.read(self.proc.stdout.fileno(),8192)
                lab.require(chunk,"monitor closed before reply")
                self.total+=len(chunk)
                lab.require(self.total<=1048576,"monitor output byte limit")
                self.pending+=chunk
        return verify_reply(value, values)

def run():
    lab.inspect_image()
    with tempfile.TemporaryDirectory(prefix="g2-live-synthetic-") as folder:
        p=Path(folder);p.chmod(0o755)
        (p/"program.bin").write_bytes(guest())
        (p/"smoke.repl").write_bytes((lab.ROOT/"emulation/smoke.repl").read_bytes())
        (p/"live.resc").write_text(INIT)
        name="g2-live-"+uuid.uuid4().hex
        proc=subprocess.Popen(docker_command(p,name),stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,bufsize=0)
        try:
            m=Monitor(proc)
            # Each next input depends on the previous result, in the SAME guest.
            first=m.ask(6);second=m.ask(first+10);third=m.ask(second+3)
            lab.require([first,second,third]==[7,18,22],"live sequence mismatch")
            lab.require(proc.poll() is None,"guest process ended before final response")
            proc.stdin.write(b"quit\n");proc.stdin.flush()
            # Drain remaining output with a hard timeout; no private data in this synthetic test.
            proc.communicate(timeout=10)
            lab.require(proc.returncode==0,"Renode console exit failed")
            return {"passed":True,"scope":"synthetic-cortex-m55-live-monitor",
                    "round_trips":3,"inputs":[6,17,21],"outputs":[first,second,third],
                    "single_process":True,"cfsr":0,"hfsr":0,
                    "stock_firmware_tested":False,"physical_device_verified":False,
                    "live_firmware_bridge":False}
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=10,check=False)

if __name__=="__main__":
    try:print(json.dumps(run(),sort_keys=True))
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        print("LIVE MONITOR FAILED:",str(exc),file=sys.stderr);sys.exit(1)
