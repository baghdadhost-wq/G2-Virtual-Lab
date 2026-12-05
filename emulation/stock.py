#!/usr/bin/env python3
"""Obtain the exact reviewed stock bundle from the public vendor CDN, never publish bytes.
The full run is explicit, with private transient storage and sanitized stdout only.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from urllib.parse import urlsplit
from uuid import uuid4
try:
    from . import lab
except ImportError:
    import lab

BUNDLE=lab.PINS["stock"]["bundle"]
def require(ok,msg):lab.require(ok,msg)
def trusted_url(url):
    p=urlsplit(url)
    return p.scheme=="https" and p.netloc=="cdn.evenreal.co" and p.path==urlsplit(BUNDLE["url"]).path and not p.query and not p.fragment
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        raise ValueError("unexpected vendor redirect")

def download(dest):
    require(trusted_url(BUNDLE["url"]),"untrusted firmware source")
    h=hashlib.sha256();count=0
    opener=urllib.request.build_opener(NoRedirect())
    req=urllib.request.Request(BUNDLE["url"],headers={"User-Agent":"G2-Virtual-Lab/0.7"})
    with opener.open(req,timeout=45) as response,Path(dest).open("xb") as f:
        require(trusted_url(response.geturl()),"unexpected final firmware URL")
        while True:
            chunk=response.read(65536)
            if not chunk:break
            count+=len(chunk);require(count<=BUNDLE["max_bytes"],"firmware download too large")
            h.update(chunk);f.write(chunk)
    require(h.hexdigest()==BUNDLE["sha256"],"stock bundle hash mismatch")
    return count
def extract(repo,bundle,destination):
    bundle=Path(bundle);require(bundle.stat().st_size<=BUNDLE["max_bytes"],"bundle size limit")
    data=bundle.read_bytes();require(hashlib.sha256(data).hexdigest()==BUNDLE["sha256"],"stock bundle hash mismatch")
    # Use the pinned upstream offline parser, rather than reinterpret the package.
    path=repo/"tools/blackwall_package.py"
    spec=importlib.util.spec_from_file_location("pinned_blackwall_package",path)
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    components={c.name:c.payload for c in module.parse_bundle(data)}
    items={"boot":components["ota/s200_bootloader.bin"],"main":components["ota/s200_firmware_ota.bin"][32:]}
    result={}
    for role,raw in items.items():
        dest=destination/(role+".bin")
        with dest.open("xb") as f:f.write(raw)
        result[role]=lab.verify_asset(dest,lab.PINS["stock"][role])
    return result
def private_run(command,repo,log,timeout):
    with log.open("xb") as f:
        result=subprocess.run(command,cwd=repo,stdout=f,stderr=subprocess.STDOUT,timeout=timeout)
    return result.returncode
def summarize(audit):
    data=json.loads(audit.read_text())
    semantic=data.get("semantic_validation",{})
    checks=semantic.get("checks",[])
    # Only aggregate booleans/counters, never guest memory, screenshots or raw traces.
    count=sum(isinstance(c,dict) and c.get("passed") is True for c in checks)
    return {"execution_passed":data.get("execution_passed") is True,
            "semantic_passed":data.get("passed") is True and semantic.get("passed") is True,
            "checks_passed":count,"checks_total":len(checks)}
def emit(**result):print(json.dumps(result),flush=True)
def run(repo,scenario,acquire_only):
    repo=lab.check_upstream(repo)
    if not acquire_only:lab.inspect_image()
    os.umask(0o077)
    # Docker's cap-drop ALL cannot traverse directories owned by another UID.
    # On CI this runner is invoked with sudo on the disposable ARM64 worker only.
    # No host credentials, device or private report are exposed to the container.
    stage="download";volume="g2-lab-"+uuid4().hex[:16]
    with tempfile.TemporaryDirectory(prefix="g2-stock-private-") as directory:
        root=Path(directory).resolve();lab.external(root,repo)
        try:
            length=download(root/"stock.evenota")
            emit(stage="download",status="passed",bytes=length,sha256=BUNDLE["sha256"])
            stage="extract";assets=extract(repo,root/"stock.evenota",root)
            emit(stage="extract",status="passed",assets=assets,firmware_boot_tested=False)
            if acquire_only:return 0
            command=[sys.executable,"-B",str(repo/"blackwall")]
            stage="setup"
            require(private_run(command+["setup","--source",str(repo),"--profile","stock","--volume",volume,"--boot-image",str(root/"boot.bin"),"--main-image",str(root/"main.bin")],repo,root/"setup.log",120)==0,"Blackwall setup failed")
            emit(stage=stage,status="passed")
            stage="doctor"
            require(private_run(command+["doctor","--volume",volume],repo,root/"doctor.log",120)==0,"Blackwall doctor failed")
            emit(stage=stage,status="passed")
            stage="boot"
            code=private_run(command+["report","--scenario",scenario,"--volume",volume,"--output",str(root/"report")],repo,root/"report.log",720)
            audit=root/"report/run/audit/report.json"
            if not audit.is_file():
                # Whitelisted diagnostic categories, no raw upstream log output.
                emit(stage=stage,status="failed",exit_code=code,reason="audit missing",firmware_boot_tested=True)
                return 1
            result=summarize(audit)
            passed=code==0 and result["execution_passed"] and result["semantic_passed"] and result["checks_total"]>0 and result["checks_passed"]==result["checks_total"]
            emit(stage=stage,status="passed" if passed else "failed",scenario=scenario,exit_code=code,firmware_boot_tested=True,**result)
            return 0 if passed else 1
        except Exception as exc:
            # Never print private paths, upstream trace or exception payload.
            emit(stage=stage,status="failed",error_type=type(exc).__name__,firmware_boot_tested=stage=="boot")
            return 1
        finally:
            if not acquire_only:
                subprocess.run(["docker","volume","rm",volume],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=45,check=False)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--blackwall",required=True,type=Path)
    parser.add_argument("--scenario",choices=["normal","unknown-boot-marker"],default="normal")
    parser.add_argument("--acquire-only",action="store_true")
    args=parser.parse_args()
    try:return run(args.blackwall,args.scenario,args.acquire_only)
    except Exception as exc:
        emit(stage="preflight",status="failed",error_type=type(exc).__name__,firmware_boot_tested=False)
        return 1
if __name__=="__main__":sys.exit(main())
