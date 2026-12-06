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
REFERENCE_PINS={
 "storage":("tools/inspect_kvtime_reload_policy.py","566c14681650619ae65c41850be434132bd94ee7"),
 "ble":("tools/verify_runtime_att_workflow.py","5c032cadc74a887a2c8bbba1d4e3e5723044fc61"),
 "reset":("tools/verify_controller_reset_generations.py","46e19cdc6854b9c698bc4742d631be96a0b3ab02"),
 "touch":("tools/inspect_touch_gpio_contract.py","f5431179e338b00bb494c7bfd16da0a891b948ab"),
 "panel":("docs/data/original-boot-screen-progress.json","99d0c1bdaae12bbe2cd07a5645bc5fe005317661")
}
def reference_boundaries(repo):
    # Public source exists; the referenced native/private evidence is not
    # fetched or reconstructed. Never convert a source listing into a pass.
    refs={}
    for name,(path,sha) in REFERENCE_PINS.items():
        raw=(repo/path).read_bytes()
        lab.require(board.git_blob_sha(raw)==sha,"reference blob identity")
        refs[name]=dict(path=path,blob=sha,reference_source_present=True,native_evidence_reproduced=False)
    data=json.loads((repo/REFERENCE_PINS["panel"][0]).read_bytes())
    row=next(r for r in data["criteria"] if r["id"]=="OB06")
    lab.require("576×288" in row["description"] and "one declared virtual G2 temple" in data["primary_profile"],"panel provenance")
    refs["panel"].update(scope="one virtual temple; 576x288 rendered frame, not two physical panels",private_evidence=any(e["path"].startswith("private:") for e in row["evidence"]))
    refs["storage"]["required"]="pinned original main, connection profile, capture-file manifest and full SRAM before semantic reload audit"
    refs["ble"]["required"]="native controller/phone transaction evidence and verified inter-temple FPC mapping"
    refs["reset"]["required"]="pinned native controller reset reference and physical reset timing"
    refs["touch"]["required"]="exact native GPIO context, original firmware and independent edge observations"
    return refs
def run(repo,case):
    repo=lab.check_upstream(repo)
    a=coupling.audit(repo)
    if case=="board-coupling":
        result=dict(groups=classify(a),differences=23,shared_board_verified=False)
    elif case=="reference-boundaries":
        result=dict(references=reference_boundaries(repo),shared_board_verified=False)
    else:
        result={}
        for name in coupling.PINS:
            src=(repo/"models"/name/"strict.cs").read_bytes()
            repl=(repo/"models"/name/"board.repl").read_bytes()
            result[name]=dict(board_candidate_lines=security_inventory(repl),source_candidate_lines=security_inventory(src))
        result=dict(models=result,security_attribution_verified=False,trustzone_enabled=None)
    print(json.dumps(dict(case=case,status="observed",physical_device_verified=False,stage_accepted=False,**result)))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True);p.add_argument("--case",choices=("board-coupling","security-inventory","reference-boundaries"),required=True);a=p.parse_args();run(a.blackwall,a.case)
