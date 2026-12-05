#!/usr/bin/env python3
"""Rebuild the exact candidate Faceclaw/38 in temporary storage; never flash."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
import urllib.request
try:
    from . import lab, stock, native_frame
except ImportError:
    import lab, stock, native_frame
P=lab.PINS["faceclaw38"]
def require(ok,msg):lab.require(ok,msg)
def check_g2flash(repo):
    repo=Path(repo).resolve()
    require(subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()==P["revision"],"g2flash revision mismatch")
    require(not subprocess.check_output(["git","-C",str(repo),"status","--porcelain","--untracked-files=no"],text=True).strip(),"g2flash tracked changes")
    require('"Faceclaw/38"' in (repo/"patches/settings_ext.c").read_text(),"unexpected firmware version")
    manifest=json.loads((repo/"patches/cfw_patches.json").read_text())
    require(manifest["base_sha256"]==P["base_bundle"]["sha256"] and manifest["output_sha256"]==P["patched_bundle_sha256"],"patch manifest mismatch")
    return repo
def fetch(dest):
    pin=P["base_bundle"]
    url=urlsplit(pin["url"])
    require(url.scheme=="https" and url.netloc=="cdn.evenreal.co" and not url.query and not url.fragment,"untrusted URL")
    opener=urllib.request.build_opener(stock.NoRedirect());h=hashlib.sha256();size=0
    with opener.open(pin["url"],timeout=45) as response,Path(dest).open("xb") as out:
        require(response.geturl()==pin["url"],"unexpected URL")
        while True:
            b=response.read(65536)
            if not b:break
            size+=len(b);require(size<=pin["max_bytes"],"download too large");h.update(b);out.write(b)
    require(h.hexdigest()==pin["sha256"],"base bundle hash mismatch")
    return size
def main_image(bundle,blackwall,output):
    import importlib.util
    data=bundle.read_bytes()
    require(len(data)<=P["base_bundle"]["max_bytes"] and hashlib.sha256(data).hexdigest()==P["patched_bundle_sha256"],"patched bundle mismatch")
    spec=importlib.util.spec_from_file_location("pinned_cfw_package",blackwall/"tools/blackwall_package.py")
    parser=importlib.util.module_from_spec(spec);sys.modules[spec.name]=parser;spec.loader.exec_module(parser)
    components={c.name:c.payload for c in parser.parse_bundle(data)}
    raw=components["ota/s200_firmware_ota.bin"][32:]
    # Exact known main binary is mandatory; never relax this to a mere version label.
    require(len(raw)==P["bytes"] and hashlib.sha256(raw).hexdigest()==P["sha256"],"candidate main is not Blackwall's pinned Faceclaw/38")
    with output.open("xb") as f:f.write(raw)
    return lab.verify_asset(output,P)
def audit_summary(d):
    frame=d.get("frame",{});stop=d.get("stop",{})
    passed=(d.get("schema")=="blackwall-faceclaw-audit/1" and d.get("profile")=="faceclaw38-main-reset" and d.get("evidence_level")=="versioned" and d.get("execution_provenance")=="recorded" and d.get("execution_passed") is True and d.get("semantic_checks_passed") is True and d.get("framebuffer_source")=="native-record" and frame.get("matches_stopped_sram") is True and frame.get("width")==576 and frame.get("height")==288 and isinstance(frame.get("nonzero"),int) and frame["nonzero"]>0 and all(type(stop.get(k)) is int and stop[k]==0 for k in ("guard_accesses","cfsr","hfsr","memory_violations")) and d.get("full_boot_verified") is False and d.get("physical_device_verified") is False)
    return {"passed":passed,"execution_passed":d.get("execution_passed") is True,"semantic_passed":d.get("semantic_checks_passed") is True,"frame_matches_sram":frame.get("matches_stopped_sram") is True,"full_boot_verified":False,"physical_device_verified":False,"scope":"pinned Faceclaw/38 main reset to stock fallback screen"}
def run(blackwall,g2flash,node=None):
    blackwall=lab.check_upstream(blackwall);g2flash=check_g2flash(g2flash);lab.inspect_image();os.umask(0o077)
    stage="download"
    with tempfile.TemporaryDirectory(prefix="g2-cfw-private-") as folder:
        root=lab.external(folder,blackwall,g2flash)
        try:
            size=fetch(root/"base.bin");stock.emit(stage=stage,status="passed",bytes=size,sha256=P["base_bundle"]["sha256"])
            stage="build"
            code=stock.private_run([sys.executable,"-B",str(g2flash/"patches/apply_patches.py"),str(root/"base.bin"),str(g2flash/"patches/cfw_patches.json"),str(root/"patched.bin")],g2flash,root/"build.log",120)
            require(code==0,"pinned patch application failed")
            stock.emit(stage=stage,status="passed")
            stage="identity"
            meta=main_image(root/"patched.bin",blackwall,root/"main.bin")
            stock.emit(stage=stage,status="passed",**meta)
            stage="main-reset"
            code=stock.private_run([sys.executable,"-B",str(blackwall/"blackwall"),"faceclaw38","--main-image",str(root/"main.bin"),"--output",str(root/"report")],blackwall,root/"run.log",600)
            audit=root/"report/audit.json"
            require(audit.is_file(),"audit missing")
            result=audit_summary(json.loads(audit.read_text()))
            ok=code==0 and result["passed"]
            stock.emit(stage=stage,status="passed" if ok else "failed",exit_code=code,**result)
            if not ok:return 1
            if node:
                stage="frame-interchange"
                native_frame.export_report(root/"report",root/"native.g2frame")
                command=[str(node),str(lab.ROOT/"native-frame-cli.cjs"),str(root/"native.g2frame")]
                proc=subprocess.run(command,capture_output=True,text=True,timeout=120)
                require(proc.returncode==0,"frame transport verification failed")
                result=json.loads(proc.stdout)
                require(result.get("passed") is True and result.get("pixels_compared")==576*288 and result.get("scene_equal") is True and result.get("compressed_session_equal") is True and result.get("live_bridge") is False,"frame interchange evidence failed")
                stock.emit(stage=stage,status="passed",**{k:result[k] for k in ("pixels_compared","scene_equal","compressed_session_equal","commands","logical_bytes","wire_bytes","uncompressed_wire_bytes","event_summary_verified","lens_identity","live_bridge")})
            return 0
        except Exception as e:
            stock.emit(stage=stage,status="failed",error_type=type(e).__name__)
            return 1
def main():
    p=argparse.ArgumentParser();p.add_argument("--blackwall",required=True,type=Path);p.add_argument("--g2flash",required=True,type=Path);p.add_argument("--node",type=Path);a=p.parse_args()
    try:return run(a.blackwall,a.g2flash,a.node)
    except Exception as e:stock.emit(stage="preflight",status="failed",error_type=type(e).__name__);return 1
if __name__=="__main__":sys.exit(main())
