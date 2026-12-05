"""Isolated candidate NOR persistence across two fresh Renode processes.

Reuse the exact public upstream storage class that includes LoadCommittedImage.
This is not the older frozen stock/Faceclaw class, not a board integration,
and not a guest SPI, full power-loss or physical flash qualification.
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
    from . import lab, stock, board_audit, nor_window_probe as nw
except ImportError:
    import lab, stock, board_audit, nor_window_probe as nw

PINS={"tools/renode-mspi1-pio.cs":"a3e3e25f1d853b92efccef5e06393bc4b3e162ab",
      "tools/verify_nor_snapshot.py":"74b71ac481cb31cbd066e79f76e137788550133e"}
MARK=b"BLACKWALL_NOR_SNAPSHOT_UNIT "
TAG=b"G2_NOR_PERSIST "
NAMES=("primary.bin","secondary.bin")
PREFIX="""import clr,json
from System import Console,Array,Byte,Object,UInt32
from System.IO import File
from System.Reflection import BindingFlags
from Antmicro.Renode.Utilities import TypeManager
clr.AddReference(TypeManager.Instance.GetTypeByName('Antmicro.Renode.Peripherals.Miscellaneous.BlackwallNorReadWindow').Assembly)
from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallNorReadWindow
def require(value):
    if not value:raise ValueError('NOR persistence contract')
def program(w,address,values):
    method=w.GetType().GetMethod('TryProgramPage',BindingFlags.Instance|BindingFlags.NonPublic)
    require(method.Invoke(w,Array[Object]([UInt32(address),Array[Byte](values)])))
def dump(w,address):
    ok,data=w.TryRead(address,4096)
    require(ok and len(data)==4096)
    return data
secondary=BlackwallNorReadWindow('erased-range',0x3000,4096,True,True)
primary=BlackwallNorReadWindow('erased-range',0x1000,4096,True,True,secondary)
"""
WRITE=PREFIX+"""
require(not primary.SnapshotLoaded and not secondary.SnapshotLoaded)
program(primary,0x10ff,[0x12,0x34,0x56])
program(primary,0x3000,[0xab,0xcd])
primary.Reset();secondary.Reset()
File.WriteAllBytes('/work-output/primary.bin',dump(primary,0x1000))
File.WriteAllBytes('/work-output/secondary.bin',dump(primary,0x3000))
Console.WriteLine('G2_NOR_PERSIST '+json.dumps(dict(phase='write',windows=2,bytes=8192,passed=True)))
Console.Out.Flush()
"""
READ=PREFIX+"""
require(not primary.SnapshotLoaded and not secondary.SnapshotLoaded)
primary.LoadCommittedImage(File.ReadAllBytes('/work/primary.bin'))
secondary.LoadCommittedImage(File.ReadAllBytes('/work/secondary.bin'))
require(primary.SnapshotLoaded and secondary.SnapshotLoaded)
primary.Reset();secondary.Reset()
File.WriteAllBytes('/work-output/primary.bin',dump(primary,0x1000))
File.WriteAllBytes('/work-output/secondary.bin',dump(primary,0x3000))
Console.WriteLine('G2_NOR_PERSIST '+json.dumps(dict(phase='read',windows=2,bytes=8192,passed=True)))
Console.Out.Flush()
"""

def sha(raw):return hashlib.sha256(raw).hexdigest()

def expected():
    first=bytearray(b"\xff"*4096);second=bytearray(b"\xff"*4096)
    first[255]=0x12;first[0:2]=b"\x34\x56";second[:2]=b"\xab\xcd"
    return dict(zip(NAMES,(bytes(first),bytes(second))))

def source(repo,name):
    raw=(repo/name).read_bytes()
    lab.require(board_audit.git_blob_sha(raw)==PINS[name],"candidate source identity")
    return raw

def candidate_class(raw):
    lab.require(raw.count(nw.START)==1 and raw.endswith(b"\n    }\n}\n"),"unexpected candidate class extent")
    result=raw[raw.index(nw.START):-3] # retain closing class brace, not namespace
    lab.require(result.count(b"public void LoadCommittedImage(byte[] image)")==1,"missing snapshot API")
    return result

def snapshot_driver(raw):
    nodes=[n.value for n in ast.parse(raw.decode()).body if isinstance(n,ast.Assign)
           and any(isinstance(t,ast.Name) and t.id=="DRIVER" for t in n.targets)]
    lab.require(len(nodes)==1,"snapshot driver identity")
    result=ast.literal_eval(nodes[0])
    lab.require(isinstance(result,str) and result.count(MARK.decode())==1,"snapshot driver marker")
    return result

def record(output,marker):
    rows=[json.loads(line[len(marker):]) for line in output.splitlines() if line.startswith(marker)]
    lab.require(len(rows)==1 and isinstance(rows[0],dict),"missing or duplicate persistence evidence")
    return rows[0]

def assess_snapshot(output):
    d=record(output,MARK)
    lab.require(d.get("passed") is True and d.get("hardware_accessed") is False and
                type(d.get("count")) is int and d["count"]==37 and isinstance(d.get("checks"),list)
                and len(d["checks"])==37 and all(isinstance(v,str) for v in d["checks"])
                and all(name in d["checks"] for name in ("loaded-owned-copy","second-load",
                    "reset-retains-image-and-origin","reset-not-import-permission","read-before-load",
                    "program-before-load","erase-before-load","separate-window-images")),
                "snapshot policy evidence")
    return d["count"]

def assess_phase(output,phase):
    lab.require(phase in ("write","read"),"invalid phase")
    d=record(output,TAG)
    lab.require(set(d)=={"phase","windows","bytes","passed"} and d["phase"]==phase
                and type(d["windows"]) is int and d["windows"]==2 and type(d["bytes"]) is int
                and d["bytes"]==8192 and d["passed"] is True,"phase evidence")

def assess_images(before,after):
    target=expected()
    lab.require(set(before)==set(after)==set(target),"window set")
    lab.require(all(before[n]==after[n]==target[n] for n in NAMES),"retained image bytes differ")
    return {n:sha(target[n]) for n in NAMES}

def monitor(root,model,driver,inputs=None):
    root.mkdir(mode=0o755)
    (root/"strict.cs").write_bytes(b"using System;\nnamespace Antmicro.Renode.Peripherals.Miscellaneous\n{\n"+model+b"\n}\n")
    (root/"test.py").write_text(driver)
    (root/"smoke.resc").write_text('include @/work/strict.cs\nmach create "g2-nor-persistence"\ninclude @/work/test.py\nquit\n')
    if inputs:
        for n in NAMES:(root/n).write_bytes(inputs[n])
    exports=root/"exports";exports.mkdir(mode=0o755)
    name="g2-nor-"+uuid.uuid4().hex
    cmd=lab.smoke_command(root)
    pos=cmd.index(lab.PINS["renode"]["image"])
    cmd[pos:pos]=["--mount",f"type=bind,source={exports},target=/work-output"]
    cmd[3:3]=["-i","--name",name]
    read_fd,write_fd=os.pipe()
    try:
        p=subprocess.run(cmd,stdin=read_fd,capture_output=True,timeout=120)
        output=p.stdout+b"\n"+p.stderr
        print(output.decode(errors="replace"))
        lab.require(p.returncode==0 and not any(x in output for x in
            (b"Could not compile",b"There was an error executing",b"OutOfMemoryException",b"This machine has aborted")),"NOR monitor failed")
        return output,name
    finally:
        os.close(read_fd);os.close(write_fd)
        subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=10,check=False)

def read_images(folder):
    result={}
    for n in NAMES:
        path=folder/"exports"/n
        lab.require(path.is_file() and not path.is_symlink() and path.stat().st_size==4096,"snapshot extent")
        result[n]=path.read_bytes()
    return result

def run(repo):
    repo=lab.check_upstream(repo);lab.inspect_image()
    model=candidate_class(source(repo,"tools/renode-mspi1-pio.cs"))
    frozen=nw.storage_class(nw.source(repo,"models/stock24/strict.cs"))
    lab.require(model!=frozen and b"LoadCommittedImage" not in frozen,"candidate is not frozen model")
    regression=nw.driver(nw.source(repo,"tools/verify_nor_additional_window.py"))+nw.EXTRA_DRIVER
    with tempfile.TemporaryDirectory(prefix="g2-nor-persistence-") as folder:
        root=Path(folder);root.chmod(0o755)
        out,_=monitor(root/"regression",model,regression)
        reg=nw.assess(out)
        out,_=monitor(root/"policy",model,snapshot_driver(source(repo,"tools/verify_nor_snapshot.py")))
        count=assess_snapshot(out)
        out,writer=monitor(root/"write",model,WRITE)
        assess_phase(out,"write")
        before=read_images(root/"write")
        lab.require(before==expected(),"writer bytes differ")
        out,reader=monitor(root/"read",model,READ,before)
        assess_phase(out,"read")
        lab.require(writer!=reader,"fresh process identity")
        hashes=assess_images(before,read_images(root/"read"))
        lab.require(read_images(root/"write")==before,"original snapshot changed")
        stock.emit(stage="nor-persistence",status="passed",candidate_class_sha256=sha(model),
                   frozen_class_sha256=sha(frozen),regression_checks=reg["upstream_checks"]+reg["additional_checks"],
                   snapshot_checks=count,windows=2,bytes_compared=8192,hashes=hashes,
                   separate_processes=True,guest_spi_verified=False,full_board_integrated=False,
                   physical_device_verified=False,scope="managed isolated candidate snapshot transfer, no guest firmware")
    return 0

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True)
    try:sys.exit(run(p.parse_args().blackwall))
    except Exception as exc:
        stock.emit(stage="nor-persistence",status="failed",error_type=type(exc).__name__,reason=str(exc))
        sys.exit(1)
