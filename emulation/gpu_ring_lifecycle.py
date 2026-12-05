"""Run synthetic GPU ring lifecycle in pinned Renode, no guest or physical panel."""
import argparse,os,subprocess,tempfile,sys
from pathlib import Path
try:from . import lab,stock,board_audit
except ImportError:import lab,stock,board_audit
BLOB="4cdf5ee8028bba69e68b49c506b49b0a0ec36cf1"
def assess(out):
    rows=[x for x in out.splitlines() if x.startswith(b"G2_RING_LIFECYCLE ")]
    lab.require(rows==[b"G2_RING_LIFECYCLE 14"] and not any(x in out for x in (b"There was an error executing",b"Could not compile")),"GPU lifecycle result")
    return dict(checks=14,guest_submission_verified=False,physical_device_verified=False)
def run(repo):
    repo=lab.check_upstream(repo);lab.inspect_image()
    source=(repo/"tools/nema-ring-consumer.cs").read_bytes()
    lab.require(board_audit.git_blob_sha(source)==BLOB,"consumer identity")
    with tempfile.TemporaryDirectory(prefix="g2-gpu-ring-") as folder:
        root=Path(folder);root.chmod(0o755)
        (root/"consumer.cs").write_bytes(source)
        (root/"test.cs").write_bytes((lab.ROOT/"emulation/gpu_ring_lifecycle.cs").read_bytes())
        (root/"test.py").write_text('from System import AppDomain\nfor asm in AppDomain.CurrentDomain.GetAssemblies():\n t=asm.GetType("G2RingLifecycle")\n if t is not None:t.GetMethod("Run").Invoke(None,None)\n')
        (root/"smoke.resc").write_text('include @/work/consumer.cs\ninclude @/work/test.cs\ninclude @/work/test.py\nquit\n')
        fd,writer=os.pipe()
        try:
            cmd=lab.smoke_command(root);cmd[3:3]=["-i"]
            p=subprocess.run(cmd,stdin=fd,capture_output=True,timeout=120)
        finally:os.close(fd);os.close(writer)
        out=p.stdout+b"\n"+p.stderr;print(out.decode(errors="replace"))
        lab.require(p.returncode==0,"GPU monitor exit")
        stock.emit(stage="gpu-ring-lifecycle",status="passed",**assess(out),scope="isolated synthetic state-only list, completion, rejection, acknowledgment, reset; no raster or guest submission")
    return 0
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True)
    try:sys.exit(run(p.parse_args().blackwall))
    except Exception as e:stock.emit(stage="gpu-ring-lifecycle",status="failed",error_type=type(e).__name__,reason=str(e));sys.exit(1)
