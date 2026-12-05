"""Private framebuffer interchange, only after the pinned native audit passed."""
import base64
import hashlib
import json
from pathlib import Path
try:
    from . import lab
except ImportError:
    import lab
W,H=576,288
def need(ok,msg):lab.require(ok,msg)
def read_private(root,name,limit):
    path=root/name
    need(path.resolve()==path and path.is_file() and path.stat().st_size<=limit,"invalid capture file")
    return path.read_bytes()
def envelope(frame,audit,touch):
    f=audit.get("frame",{});stop=audit.get("stop",{})
    need(audit.get("schema")=="blackwall-faceclaw-audit/1" and audit.get("profile")=="faceclaw38-main-reset" and audit.get("evidence_level")=="versioned" and audit.get("execution_provenance")=="recorded" and audit.get("execution_passed") is True and audit.get("semantic_checks_passed") is True and audit.get("framebuffer_source")=="native-record" and f.get("matches_stopped_sram") is True,"native audit not passed")
    need(audit.get("full_boot_verified") is False and audit.get("physical_device_verified") is False,"invalid audit scope")
    need(f.get("width")==W and f.get("height")==H and len(frame)==W*H and max(frame)<=15,"invalid framebuffer")
    digest=hashlib.sha256(frame).hexdigest()
    count=sum(v!=0 for v in frame)
    need(count>0 and len(set(frame))>1 and f.get("sha256")==digest and f.get("nonzero")==count,"frame evidence mismatch")
    keys=("irq_entries","handler_calls","event_completed","event_chunks")
    expected=(1,1,1,4)
    need(all(type(touch.get(k)) is int and touch[k]==v for k,v in zip(keys,expected)) and touch.get("stopped") is True and touch.get("overflow") is False,"invalid touch evidence")
    need(all(type(stop.get(k)) is int and stop[k]==0 for k in ("cfsr","hfsr","memory_violations","guard_accesses")),"native faults")
    return {"schema":"g2-lab-frame/1","source":"blackwall-faceclaw38-main-reset","width":W,"height":H,"encoding":"u8-gray4","sha256":digest,"nonzero":count,"pixels":base64.b64encode(frame).decode("ascii"),"events":{k:touch[k] for k in keys},"scope":{"full_boot_verified":False,"physical_device_verified":False,"lens_identity":"unassigned"}}
def export_report(report,dest):
    report=lab.external(report);dest=lab.external(dest)
    need(report.is_dir() and not dest.exists() and not dest.is_relative_to(report),"invalid export destination")
    audit=json.loads(read_private(report,"audit.json",65536))
    frame=read_private(report,"capture/exports/family-screen.bin",W*H)
    touch=json.loads(read_private(report,"capture/exports/touch.json",1024*1024))
    data=envelope(frame,audit,touch)
    # Never log or publish the private pixels.
    import os
    fd=os.open(dest,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w") as f:json.dump(data,f,separators=(",",":"))
    return data
