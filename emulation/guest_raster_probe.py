"""Guest-driven Nema grayscale raster diagnostic over a test-only MMIO port."""
import argparse,json,os,subprocess,tempfile,sys
from pathlib import Path
try:from . import lab,stock,board_audit,guest_hardware_probe as gh
except ImportError:import lab,stock,board_audit,guest_hardware_probe as gh
MARK=b"G2_GUEST_RASTER "
def assess(out):
    rows=[json.loads(l[len(MARK):]) for l in out.splitlines() if l.startswith(MARK)]
    lab.require(len(rows)==1,"guest ring result")
    x=rows[0];expected=dict(mailbox=[0x1234,1,0x40404040,1,1,1,0,2,1,0xa0a0a0a0,0x40404040],accepted=1,rejected=2,completed=1,lists=1,words=24,pending=False,cfsr=0,hfsr=0,paused=True)
    lab.require(set(x)==set(expected)|{"instructions","raster_writes","pixels"} and all(x[k]==v for k,v in expected.items()) and type(x["instructions"]) is int and x["instructions"]>0 and type(x["raster_writes"]) is int and x["raster_writes"]>0 and x["pixels"]==[160]*4+[64]*4,"guest raster evidence")
    return x
DRIVER="""import json
from System import Console
from Antmicro.Renode.Core import EmulationManager
from Antmicro.Renode.Time import TimeInterval
m=monitor.Machine;b=m.SystemBus;c=m['sysbus.cpu'];g=m['sysbus.ring']
g.SeedPrefix()
EmulationManager.Instance.CurrentEmulation.RunFor(TimeInterval.FromMicroseconds(10000))
Console.WriteLine('G2_GUEST_RASTER '+json.dumps(dict(mailbox=[int(b.ReadDoubleWord(0x20000000+4*i)) for i in range(11)],accepted=int(g.Accepted),rejected=int(g.Rejected),completed=int(g.Completed),lists=int(g.Lists),words=int(g.Words),pending=bool(g.Pending),raster_writes=int(g.RasterWrites),pixels=[int(b.ReadByte(0x20004000+i)) for i in range(8)],cfsr=int(b.ReadDoubleWord(0xe000ed28)),hfsr=int(b.ReadDoubleWord(0xe000ed2c)),paused=bool(m.IsPaused),instructions=int(c.ExecutedInstructions))))
Console.Out.Flush()
"""
def run(repo,clang,lld):
    repo=lab.check_upstream(repo);lab.inspect_image()
    src=(repo/"tools/nema-ring-consumer.cs").read_bytes()
    lab.require(board_audit.git_blob_sha(src)=="4cdf5ee8028bba69e68b49c506b49b0a0ec36cf1","exact consumer identity")
    with tempfile.TemporaryDirectory(prefix="g2-guest-raster-") as d:
        root=Path(d);root.chmod(0o755)
        (root/"consumer.cs").write_bytes(src)
        for n in ("guest_raster_port.cs","guest_raster_fixture.c"):
            (root/n).write_bytes((lab.ROOT/"emulation"/n).read_bytes())
        (root/"board.repl").write_text((lab.ROOT/"emulation/smoke.repl").read_text()+"\nring: Miscellaneous.G2GuestRasterPort @ sysbus 0x50000000\n")
        (root/"fixture.ld").write_text(gh.LINKER)
        subprocess.run([str(clang),"--target=arm-none-eabi","-mcpu=cortex-m55","-mthumb","-O1","-ffreestanding","-fno-builtin","-nostdlib","-fuse-ld="+str(lld),"-Wl,-T,"+str(root/"fixture.ld"),str(root/"guest_raster_fixture.c"),"-o",str(root/"fixture.elf")],check=True,timeout=30)
        (root/"driver.py").write_text(DRIVER)
        (root/"smoke.resc").write_text('include @/work/consumer.cs\ninclude @/work/guest_raster_port.cs\nmach create "guest-raster"\nmachine LoadPlatformDescription @/work/board.repl\nsysbus LoadELF @/work/fixture.elf\ncpu VectorTableOffset 0x438000\ninclude @/work/driver.py\nquit\n')
        fd,writer=os.pipe()
        try:
            cmd=lab.smoke_command(root);cmd[3:3]=["-i"]
            p=subprocess.run(cmd,stdin=fd,capture_output=True,timeout=120)
        finally:os.close(fd);os.close(writer)
        out=p.stdout+b"\n"+p.stderr;print(out.decode(errors="replace"))
        lab.require(p.returncode==0 and not any(x in out for x in (b"There was an error executing",b"Could not compile",b"This machine has aborted")),"native ring harness")
        stock.emit(stage="guest-raster",status="passed",**assess(out),original_firmware_verified=False,physical_device_verified=False,production_gpu_registers_verified=False)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True);p.add_argument("--clang",type=Path,required=True);p.add_argument("--lld",type=Path,required=True);a=p.parse_args();run(a.blackwall,a.clang,a.lld)
