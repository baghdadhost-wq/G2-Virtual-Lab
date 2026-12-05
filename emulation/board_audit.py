"""Read-only inventory of pinned Renode boards; never physical certification."""
import argparse
import hashlib
import json
from pathlib import Path
import re

BOARD_PINS = {
    "stock24": "394476165341baccf02f896eaee9720ba4af722f",
    "faceclaw38": "a2b2e70cd689c1a2759f2ac0857667d719bafd4e",
}
DECL = re.compile(r"^([A-Za-z_][A-Za-z_0-9]*)\s*:\s*(.+)$")
REGION = re.compile(r"^Memory\.MappedMemory @ sysbus (0x[0-9a-fA-F]+)$")
SIZE = re.compile(r"^size:\s*(0x[0-9a-fA-F]+|[0-9]+)$")

def git_blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def blocks(data):
    result = {}
    current = None
    for line in data.decode("utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("//", "#")):
            continue
        if not line[0].isspace():
            match = DECL.fullmatch(line)
            if not match or match[1] in result:
                raise ValueError("unsupported or duplicate board declaration")
            current = match[1]
            result[current] = [match[2]]
        else:
            if current is None:
                raise ValueError("board attribute without declaration")
            result[current].append(stripped)
    if not result:
        raise ValueError("empty board")
    return result

def mapped_regions(declarations):
    regions = {}
    for name, entries in declarations.items():
        match = REGION.fullmatch(entries[0])
        if not match:
            continue
        sizes = [SIZE.fullmatch(x) for x in entries[1:] if x.startswith("size:")]
        if len(sizes) != 1 or not sizes[0]:
            raise ValueError("unsupported mapped memory size")
        address, size = int(match[1], 16), int(sizes[0][1], 0)
        if size <= 0:
            raise ValueError("invalid mapped memory size")
        regions[name] = {"address": address, "bytes": size}
    return regions

def compare(stock, face):
    a, b = blocks(stock), blocks(face)
    changed = sorted(k for k in a.keys() & b.keys() if a[k] != b[k])
    only_a, only_b = sorted(a.keys() - b.keys()), sorted(b.keys() - a.keys())
    same_order = list(a) == list(b)
    return {
        "stock_declarations": len(a), "faceclaw_declarations": len(b),
        "changed_declarations": changed,
        "stock_only": only_a, "faceclaw_only": only_b,
        "same_declaration_order": same_order,
        "stock_mapped_regions": mapped_regions(a),
        "faceclaw_mapped_regions": mapped_regions(b),
        "declarations_equal": not (changed or only_a or only_b) and same_order,
        "physical_parity": "unverified",
        "shared_board_qualification": "blocked",
        "scope": "pinned REPL declaration inventory; not electrical capacity, runtime or physical evidence",
    }

def audit_checkout(repo):
    repo = Path(repo)
    data = {}
    for name, expected in BOARD_PINS.items():
        p = repo / "models" / name / "board.repl"
        if p.is_symlink() or not p.is_file():
            raise ValueError("missing or symlinked board: " + name)
        raw = p.read_bytes()
        if git_blob_sha(raw) != expected:
            raise ValueError("board blob identity mismatch: " + name)
        data[name] = raw
    report = compare(data["stock24"], data["faceclaw38"])
    report["board_blobs"] = dict(BOARD_PINS)
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--require-shared-board", action="store_true",
                        help="fail closed until physical shared-board qualification exists")
    args = parser.parse_args()
    report = audit_checkout(args.checkout)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 2 if args.require_shared_board else 0

if __name__ == "__main__":
    raise SystemExit(main())
