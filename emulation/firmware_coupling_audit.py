"""Conservative lexical inventory of firmware-address coupling in pinned public models.

No claim of completeness: symbolic aliases, indirect dataflow and runtime
behavior require manual review. Do not remove address gates merely to boot.
"""
import argparse,json,re
from pathlib import Path
try:from . import board_audit as b,lab
except ImportError:import board_audit as b,lab
PINS={"stock24":"2c1483e9c153d6266a4308ac1a8fe271c9210221","faceclaw38":"16ae35b9577c88c9415b24ae1fd8003c8764d5c8"}
PC=re.compile(r"\b\w*(?:Pc|PC|pc)\w*\b")
HEX=re.compile(r"0x[0-9a-fA-F]{5,}")
CONDITION=re.compile(r"(?:\bif\s*\(|=>|\breturn\b|\bwhile\s*\()")
def inventory(board,source):
    declarations=b.blocks(board)
    attrs=[]
    for owner,entries in sorted(declarations.items()):
        for line in entries[1:]:
            if ":" not in line:continue
            key,val=line.split(":",1)
            if PC.search(key) and HEX.search(val):
                attrs.append(dict(owner=owner,key=key,value=val.strip()))
    sites=[]
    for n,line in enumerate(source.decode().splitlines(),1):
        line=line.strip()
        if line.startswith("//"):continue
        if PC.search(line) and CONDITION.search(line) and HEX.search(line):
            sites.append(dict(line=n,expression=line))
    return dict(address_attributes=attrs,conditional_sites=sites)
def audit(repo):
    repo=lab.check_upstream(repo)
    models={}
    for name,sha in PINS.items():
        raw=(repo/"models"/name/"strict.cs").read_bytes()
        board=(repo/"models"/name/"board.repl").read_bytes()
        lab.require(b.git_blob_sha(raw)==sha and b.git_blob_sha(board)==b.BOARD_PINS[name],"exact model identity")
        models[name]=inventory(board,raw)
        lab.require(models[name]["address_attributes"] and models[name]["conditional_sites"],"coupling inventory missing")
    a,z=(models[n] for n in ("stock24","faceclaw38"))
    def keyed(x):return {(r["owner"],r["key"]):r["value"] for r in x["address_attributes"]}
    x,y=keyed(a),keyed(z)
    diffs=[dict(owner=k[0],key=k[1],stock=x.get(k),faceclaw=y.get(k)) for k in sorted(x.keys()|y.keys()) if x.get(k)!=y.get(k)]
    return dict(status="observed",models=models,address_attribute_differences=diffs,shared_board_verified=False,physical_parity=False,scope="Lexical candidate inventory, not exhaustive dependency analysis")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("checkout",type=Path);args=p.parse_args()
    print(json.dumps(audit(args.checkout),indent=2))
