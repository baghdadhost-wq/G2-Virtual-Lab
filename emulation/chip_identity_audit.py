"""Machine-readable audit of pinned virtual identity, never physical proof."""
import argparse
import json
from pathlib import Path
try:
    from . import board_audit as b, lab
except ImportError:
    import board_audit as b, lab

# Only compare model declarations: do not infer actual silicon settings.
FIELDS={"cpu":("cpuType","PerformanceInMips"),
        "nvic":("systickFrequency",),
        "guard":("chipInfo","chipRevision","powerMode","mramControlStorage"),
        "mspi1_pio":("identityProfile","samplingProfile","pageProgramMicroseconds","sectorEraseMicroseconds","arrayBacking"),
        "nor_read_window":("start","length","additionalWindow"),
        "littlefs_blank_volume":("start","length")}
def inventory(raw):
    blocks=b.blocks(raw);result={}
    for name,fields in FIELDS.items():
        rows=blocks.get(name,[])
        lab.require(bool(rows),"identity owner missing")
        values={}
        for field in fields:
            entries=[x.split(":",1)[1].strip() for x in rows[1:] if x.startswith(field+":")]
            lab.require(len(entries)==1,"identity property missing or ambiguous")
            values[field]=entries[0]
        result[name]=values
    return result
def assess(stock,face):
    a,z=inventory(stock),inventory(face)
    return {"stock24":a,"faceclaw38":z,"differences":[f"{owner}.{field}" for owner,fields in FIELDS.items() for field in fields if a[owner][field]!=z[owner][field]],
            "same_inventory":a==z,"physical_device_verified":False,"chip_identity_verified":False,
            "physical_timing_verified":False,"scope":"pinned model declaration inventory only"}
def run(repo):
    repo=lab.check_upstream(repo)
    raw={}
    for name,sha in b.BOARD_PINS.items():
        p=repo/"models"/name/"board.repl";data=p.read_bytes()
        lab.require(b.git_blob_sha(data)==sha,"board identity")
        raw[name]=data
    report=assess(raw["stock24"],raw["faceclaw38"])
    report["board_blobs"]=b.BOARD_PINS
    return report
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True)
    print(json.dumps(run(p.parse_args().blackwall),sort_keys=True))
