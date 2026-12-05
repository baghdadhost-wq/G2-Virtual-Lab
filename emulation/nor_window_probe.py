"""Test the exact frozen NOR storage class from both pinned board models.

Reuses the upstream public additional-window test driver, not private data.
Isolated managed component execution inside Renode, not guest SPI or firmware.
No storage geometry is promoted to a measured physical G2 fact.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid
try:
    from . import lab, stock, board_audit
except ImportError:
    import lab, stock, board_audit

PINS={
    "models/stock24/strict.cs":"2c1483e9c153d6266a4308ac1a8fe271c9210221",
    "models/faceclaw38/strict.cs":"16ae35b9577c88c9415b24ae1fd8003c8764d5c8",
    "tools/verify_nor_additional_window.py":"d005f77a190648646b3bad9004bc2367a98c8b43",
}
START=b"    public sealed class BlackwallNorReadWindow : Antmicro.Renode.Peripherals.IPeripheral"
END=b"\n    }\n}\n\nnamespace "
MARKER=b"BLACKWALL_NOR_ADDITIONAL_UNIT "
EXTRA_MARKER=b"G2_NOR_BITS "
EXTRA_DRIVER="""
# Independent regression: only 1->0 programming; reset retains and erase restores.
n=BlackwallNorReadWindow('erased-range',0x1000,4096,True,True)
check('first-program',call(n,'TryProgramPage',UInt32(0x1000),Array[Byte]([0x55])))
check('second-program',call(n,'TryProgramPage',UInt32(0x1000),Array[Byte]([0xaa])))
check('and-only',read(n,0x1000,2)==(True,[0,255]))
check('ones-do-not-restore',call(n,'TryProgramPage',UInt32(0x1000),Array[Byte]([255])) and read(n,0x1000,1)==(True,[0]))
n.Reset()
check('committed-reset-retains',read(n,0x1000,2)==(True,[0,255]))
check('erase-restores',call(n,'TryEraseSector',UInt32(0x1000)) and read(n,0x1000,4096)==(True,[255]*4096))
Console.WriteLine('G2_NOR_BITS '+json.dumps(dict(passed=True,count=6,checks=checks[-6:])))
Console.Out.Flush()
"""

def source(repo,name):
    p=repo/name
    lab.require(p.is_file() and not p.is_symlink(),"missing pinned NOR source")
    raw=p.read_bytes()
    lab.require(board_audit.git_blob_sha(raw)==PINS[name],"NOR source identity")
    return raw

def storage_class(raw):
    lab.require(raw.count(START)==1,"NOR class declaration identity")
    start=raw.index(START)
    end=raw.index(END,start)+len(b"\n    }")
    return raw[start:end]

def driver(raw):
    tree=ast.parse(raw.decode())
    nodes=[n.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="DRIVER" for t in n.targets)]
    lab.require(len(nodes)==1,"NOR driver identity")
    value=ast.literal_eval(nodes[0])
    lab.require(isinstance(value,str) and value.count(MARKER.decode())==1,"NOR driver marker")
    return value

def assess(output):
    def record(marker):
        rows=[json.loads(line[len(marker):]) for line in output.splitlines() if line.startswith(marker)]
        lab.require(len(rows)==1,"missing or duplicate NOR diagnostic")
        d=rows[0]
        lab.require(d.get("passed") is True and type(d.get("count")) is int and isinstance(d.get("checks"),list)
                    and d["count"]==len(d["checks"]) and all(isinstance(x,str) and x for x in d["checks"]),"NOR check record")
        return d
    a,b=record(MARKER),record(EXTRA_MARKER)
    lab.require(a["count"]==31 and "reset-preserves-bytes" in a["checks"] and "split-program-no-partial-change" in a["checks"]
                and "split-erase-no-partial-change" in a["checks"],"incomplete upstream NOR checks")
    lab.require(b["checks"]==["first-program","second-program","and-only","ones-do-not-restore","committed-reset-retains","erase-restores"],"incomplete NOR bit checks")
    lab.require(not any(x in output for x in (b"Could not compile",b"There was an error executing",b"OutOfMemoryException",b"This machine has aborted")),"NOR harness error")
    return {"passed":True,"upstream_checks":a["count"],"additional_checks":b["count"],"reset_retention":True,
            "fresh_process_persistence_verified":False,"guest_spi_verified":False,"physical_device_verified":False}

def run(repo):
    repo=lab.check_upstream(repo);lab.inspect_image()
    stock_class=storage_class(source(repo,"models/stock24/strict.cs"))
    cfw_class=storage_class(source(repo,"models/faceclaw38/strict.cs"))
    lab.require(stock_class==cfw_class,"NOR storage class differs across profiles")
    test=driver(source(repo,"tools/verify_nor_additional_window.py"))
    with tempfile.TemporaryDirectory(prefix="g2-nor-window-") as folder:
        root=Path(folder);root.chmod(0o755)
        (root/"strict.cs").write_bytes(b"using System;\nnamespace Antmicro.Renode.Peripherals.Miscellaneous\n{\n"+stock_class+b"\n}\n")
        (root/"test.py").write_text(test+EXTRA_DRIVER)
        (root/"smoke.resc").write_text('include @/work/strict.cs\nmach create "g2-nor-window"\ninclude @/work/test.py\nquit\n')
        name="g2-nor-window-"+uuid.uuid4().hex
        command=lab.smoke_command(root);command[3:3]=["-i","--name",name]
        read_fd,write_fd=os.pipe()
        try:
            proc=subprocess.run(command,stdin=read_fd,capture_output=True,timeout=120)
            output=proc.stdout+b"\n"+proc.stderr
            print(output.decode(errors="replace"))
            lab.require(proc.returncode==0,"NOR native monitor exit")
            result=assess(output)
            stock.emit(stage="nor-window",status="passed",**result,identical_class=True,
                       class_sha256=hashlib.sha256(stock_class).hexdigest(),
                       scope="isolated exact frozen NOR storage class in Renode; no guest or controller execution")
        finally:
            os.close(read_fd);os.close(write_fd)
            subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=10,check=False)
    return 0

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True)
    try:sys.exit(run(p.parse_args().blackwall))
    except Exception as exc:
        stock.emit(stage="nor-window",status="failed",error_type=type(exc).__name__)
        sys.exit(1)
