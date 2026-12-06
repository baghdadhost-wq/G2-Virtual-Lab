"""Read-only classification of exact frozen board gaps; never stage acceptance."""
import argparse,json,re
from pathlib import Path
try:from . import firmware_coupling_audit as coupling,board_audit as board,lab
except ImportError:import firmware_coupling_audit as coupling,board_audit as board,lab
OWNERS={
 "cpu_normal_sleep":"sleep/retention handshake","em9305_reset":"controller transaction and reset sequencing",
 "gpio_role_input":"GPIO role and touch sampling","guard_mram_tail":"MRAM caller/context policy",
 "iom6":"IOM queue and retention","mspi0_config":"MSPI configuration",
 "ota_marker":"OTA boot marker","xip_guard":"external flash/font access"
}
def classify(report):
    groups={}
    for row in report["address_attribute_differences"]:
        owner=row["owner"]
        lab.require(owner in OWNERS,"unclassified address-conditioned owner")
        groups.setdefault(owner,[]).append(row["key"])
    lab.require(sum(map(len,groups.values()))==23 and set(groups)==set(OWNERS),"frozen coupling inventory changed")
    return {k:dict(domain=OWNERS[k],attributes=sorted(v),replacement="blocked pending independently justified peripheral contract") for k,v in sorted(groups.items())}
def security_inventory(raw):
    # Explicit lexical candidates only; absence does not prove disabled TrustZone.
    pattern=re.compile(r"\b(?:SAU|IDAU|TrustZone|SecureState|SecurityState|NonSecure|EnableTrustZone)\b",re.I)
    return [i for i,l in enumerate(raw.decode().splitlines(),1) if pattern.search(l) and not l.lstrip().startswith("//")]
def run(repo,case):
    repo=lab.check_upstream(repo)
    a=coupling.audit(repo)
    if case=="board-coupling":
        result=dict(groups=classify(a),differences=23,shared_board_verified=False)
    else:
        result={}
        for name in coupling.PINS:
            src=(repo/"models"/name/"strict.cs").read_bytes()
            repl=(repo/"models"/name/"board.repl").read_bytes()
            result[name]=dict(board_candidate_lines=security_inventory(repl),source_candidate_lines=security_inventory(src))
        result=dict(models=result,security_attribution_verified=False,trustzone_enabled=None)
    print(json.dumps(dict(case=case,status="observed",physical_device_verified=False,stage_accepted=False,**result)))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True);p.add_argument("--case",choices=("board-coupling","security-inventory"),required=True);a=p.parse_args();run(a.blackwall,a.case)
