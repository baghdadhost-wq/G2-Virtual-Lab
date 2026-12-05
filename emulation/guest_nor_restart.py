"""Two fresh full-board candidate processes with synthetic guest NOR I/O.

Writer uses the proven guest commands. Reader uses guest QREAD4B and FIFO.
Only the two committed NOR windows are transferred; no RAM/CPU/controller
state transfer. Not original firmware persistence or physical power loss.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid
try:
    from . import lab, stock, board_audit, guest_hardware_probe as gh, nor_window_probe as nw, nor_persistence_probe as np, stock_nor_candidate as sn
except ImportError:
    import lab, stock, board_audit, guest_hardware_probe as gh, nor_window_probe as nw, nor_persistence_probe as np, stock_nor_candidate as sn
MARK=b"G2_GUEST_RESTART "
EXPORT="""
from System.IO import File
need(not backing.SnapshotLoaded and not backing.AdditionalWindow.SnapshotLoaded,'writer unexpectedly loaded')
def export_window(w,name):
    ok,data=w.TryRead(w.Start,w.Length)
    need(ok and len(data)==w.Length,'snapshot export extent')
    File.WriteAllBytes('/work-output/'+name,data)
export_window(backing,'primary.bin')
export_window(backing.AdditionalWindow,'secondary.bin')
Console.WriteLine('G2_GUEST_RESTART '+json.dumps(dict(phase='write',paused=bool(m.IsPaused),loaded=False,bytes=int(backing.Length)+int(backing.AdditionalWindow.Length))))
Console.Out.Flush()
"""
WRITE=gh.GUEST_SETUP+EXPORT
READ=gh.GUEST_SETUP[:gh.GUEST_SETUP.index("need(p.TryWrite")]+"""
from System.IO import File
need(not backing.SnapshotLoaded and not backing.AdditionalWindow.SnapshotLoaded,'reader not fresh')
need(int(m['sysbus.cpu'].ExecutedInstructions)==0,'reader already executed')
backing.LoadCommittedImage(File.ReadAllBytes('/work/primary.bin'))
backing.AdditionalWindow.LoadCommittedImage(File.ReadAllBytes('/work/secondary.bin'))
need(backing.SnapshotLoaded and backing.AdditionalWindow.SnapshotLoaded,'snapshot not loaded')
need(p.TryWrite(0x8000,True),'local-ready')
p.ReadStatus();g.WriteDoubleWord(0x3110,0xa4234)
advance(100)
need(b.ReadDoubleWord(0x20000104)==1,'fresh guest ready')
for n in range(2,6):
    b.WriteDoubleWord(0x20000100,n)
    advance(100)
    need(b.ReadDoubleWord(0x20000104)==n and b.ReadDoubleWord(0x20000114)==0,'reader phase')
Console.WriteLine('G2_GUEST_RESTART '+json.dumps(dict(phase='read',paused=bool(m.IsPaused),loaded=True,words=[int(b.ReadDoubleWord(0x20000100+i*4)) for i in (2,3,4)],reads=int(q.ArrayReadTransfers),bytes=int(q.ArrayBytesRead),starts=int(q.PageProgramStarts),completions=int(q.PageProgramCompletions),rx=int(q.RxEntries),fault=int(b.ReadDoubleWord(0x20000114)),cfsr=int(b.ReadDoubleWord(0xe000ed28)),hfsr=int(b.ReadDoubleWord(0xe000ed2c)),guards=int(g.AccessCount)+int(m['sysbus.guard_iom7_tail'].AccessCount),instructions=int(m['sysbus.cpu'].ExecutedInstructions))))
Console.Out.Flush()
def export_window(w,name):
    ok,data=w.TryRead(w.Start,w.Length)
    need(ok and len(data)==w.Length,'snapshot export extent')
    File.WriteAllBytes('/work-output/'+name,data)
export_window(backing,'primary.bin')
export_window(backing.AdditionalWindow,'secondary.bin')
"""
SIZES={"primary.bin":sn.GEOMETRY["primary_length"],"secondary.bin":sn.GEOMETRY["secondary_length"]}
def expected():
    first=bytearray(b"\xff"*SIZES["primary.bin"])
    first[0x1000:0x1005]=bytes((3,4,5,6,7));first[0x10fe:0x1100]=bytes((1,2))
    return {"primary.bin":bytes(first),"secondary.bin":b"\xff"*SIZES["secondary.bin"]}
def images(folder):
    result={}
    for n,size in SIZES.items():
        p=folder/"exports"/n
        lab.require(p.is_file() and not p.is_symlink() and p.stat().st_size==size,"snapshot extent")
        result[n]=p.read_bytes()
    return result
def assess_write(out):
    gh.assess_nor(out)
    r=np.record(out,MARK)
    lab.require(r==dict(phase="write",paused=True,loaded=False,bytes=sum(SIZES.values())),"writer snapshot marker")
def assess_read(out):
    r=np.record(out,MARK)
    expected=dict(phase="read",paused=True,loaded=True,words=[0x06050403,7,0x0201],reads=2,bytes=7,starts=0,completions=0,rx=0,fault=0,cfsr=0,hfsr=0,guards=0)
    lab.require(set(r)==set(expected)|{"instructions"} and all(r[k]==v for k,v in expected.items()) and type(r["instructions"]) is int and r["instructions"]>0,"fresh guest readback mismatch")
    return r
def assess_images(a,b):
    target=expected()
    lab.require(a==b==target,"full committed snapshot bytes differ")
    return {n:hashlib.sha256(raw).hexdigest() for n,raw in a.items()}
def monitor(root,board,model,clang,lld,fixture,driver,inputs=None):
    root.mkdir(mode=0o755);exports=root/"exports";exports.mkdir(mode=0o755)
    (root/"board.repl").write_bytes(board);(root/"strict.cs").write_bytes(model)
    (root/"fixture.ld").write_text(gh.LINKER)
    (root/"fixture.c").write_bytes((lab.ROOT/"emulation"/fixture).read_bytes())
    p=subprocess.run([str(clang),"--target=arm-none-eabi","-mcpu=cortex-m55","-mthumb","-O1","-ffreestanding","-fno-builtin","-nostdlib","-fuse-ld="+str(lld),"-Wl,-T,"+str(root/"fixture.ld"),str(root/"fixture.c"),"-o",str(root/"fixture.elf")],capture_output=True,timeout=30)
    if p.returncode:print(p.stderr.decode(errors="replace"));raise ValueError("guest compile failure")
    if inputs is not None:
        lab.require(set(inputs)==set(SIZES),"snapshot input set")
        for n,raw in inputs.items():
            lab.require(len(raw)==SIZES[n],"snapshot input extent")
            (root/n).write_bytes(raw)
    (root/"driver.py").write_text(driver)
    (root/"smoke.resc").write_text('include @/work/strict.cs\nmach create "g2-nor-restart"\nmachine LoadPlatformDescription @/work/board.repl\nsysbus LoadELF @/work/fixture.elf\ncpu VectorTableOffset 0x438000\ninclude @/work/driver.py\nquit\n')
    name="g2-nor-restart-"+uuid.uuid4().hex
    cmd=lab.smoke_command(root);pos=cmd.index(lab.PINS["renode"]["image"])
    cmd[pos:pos]=["--mount",f"type=bind,source={exports},target=/work-output"];cmd[3:3]=["-i","--name",name]
    read_fd,write_fd=os.pipe()
    try:
        p=subprocess.run(cmd,stdin=read_fd,capture_output=True,timeout=120)
        out=p.stdout+b"\n"+p.stderr;print(out.decode(errors="replace"))
        lab.require(p.returncode==0 and not any(x in out for x in (b"There was an error executing",b"This machine has aborted",b"Could not compile",b"OutOfMemoryException")),"restart native harness")
        return out,name
    finally:
        os.close(read_fd);os.close(write_fd)
        subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=10,check=False)
def run(repo,clang,lld):
    repo=lab.check_upstream(repo);lab.inspect_image()
    board=(repo/"models/stock24/board.repl").read_bytes()
    lab.require(board_audit.git_blob_sha(board)==board_audit.BOARD_PINS["stock24"],"board identity")
    raw=nw.source(repo,"models/stock24/strict.cs")
    model=sn.replace_class(raw,nw.storage_class(raw),np.candidate_class(np.source(repo,"tools/renode-mspi1-pio.cs")))
    with tempfile.TemporaryDirectory(prefix="g2-guest-restart-") as folder:
        root=Path(folder);root.chmod(0o755)
        out,writer=monitor(root/"write",board,model,clang,lld,"guest_nor_fixture.c",WRITE)
        assess_write(out);before=images(root/"write")
        lab.require(before==expected(),"writer committed bytes mismatch")
        out,reader=monitor(root/"read",board,model,clang,lld,"nor_restart_reader.c",READ,before)
        record=assess_read(out)
        lab.require(writer!=reader and images(root/"write")==before,"fresh process or source immutability")
        hashes=assess_images(before,images(root/"read"))
        stock.emit(stage="guest-nor-restart",status="passed",bytes_compared=sum(SIZES.values()),guest_read_bytes=record["bytes"],guest_read_transfers=record["reads"],hashes=hashes,separate_processes=True,only_committed_nor_transferred=True,original_firmware_verified=False,physical_device_verified=False,full_board_promoted=False)
    return 0
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True);p.add_argument("--clang",type=Path,required=True);p.add_argument("--lld",type=Path,required=True);a=p.parse_args()
    try:sys.exit(run(a.blackwall,a.clang,a.lld))
    except Exception as exc:
        stock.emit(stage="guest-nor-restart",status="failed",error_type=type(exc).__name__,reason=str(exc));sys.exit(1)
