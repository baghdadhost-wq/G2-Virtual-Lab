"""Apollo510B memory-map check and isolated reserved-memory negative probe.

Source: Ambiq DS-A510B-1p1p0, June 2026, section 3.4 Table 4, p.34.
This is a SoC reference, not a measurement of the installed G2 board.
"""
try:
    from . import board_audit
except ImportError:
    import board_audit
import hashlib

REFERENCE = {
    "itcm": (0x00000000, 0x40000),
    "sram": (0x20000000, 0x80000),
    "system_sram": (0x20080000, 0x300000),
}
RESERVED = (0x20380000, 0x30000000)
EXTRA = b"activationWork: Memory.MappedMemory @ sysbus 0x21000000\n    size: 0x10000\n"
GUARD = b"activationWork: Miscellaneous.BlackwallStrictMMIO @ sysbus 0x21000000\n    size: 0x10000\n    baseAddress: 0x21000000\n"

def inspect_board(raw):
    regions = board_audit.mapped_regions(board_audit.blocks(raw))
    actual = {k: (v["address"], v["bytes"]) for k, v in regions.items()}
    mismatched = sorted(k for k, v in REFERENCE.items() if actual.get(k) != v)
    unexpected = sorted(k for k, (start, size) in actual.items()
                        if start < RESERVED[1] and start + size > RESERVED[0])
    return {
        "canonical_ram_matches": not mismatched,
        "mismatched_ram_regions": mismatched,
        "reserved_mapped_memory": unexpected,
        "reference_ram_bytes": sum(size for _, size in REFERENCE.values()),
        "physical_parity": "unverified",
        "scope": "static SoC reference comparison; aliases, protection, timing and board wiring unqualified",
    }

def strict_probe(model):
    raw = model["board.repl"]
    report = inspect_board(raw)
    if not report["canonical_ram_matches"] or report["reserved_mapped_memory"] != ["activationWork"]:
        raise ValueError("unexpected reference map")
    if raw.count(EXTRA) != 1:
        raise ValueError("reviewed activationWork anchor mismatch")
    revised = raw.replace(EXTRA, GUARD, 1)
    if inspect_board(revised)["reserved_mapped_memory"]:
        raise ValueError("reserved mapped RAM remains")
    a, b = board_audit.blocks(raw), board_audit.blocks(revised)
    if list(a) != list(b) or [k for k in a if a[k] != b[k]] != ["activationWork"]:
        raise ValueError("unrelated board change")
    return {**model, "board.repl": revised}, {
        "original_sha256": hashlib.sha256(raw).hexdigest(),
        "diagnostic_sha256": hashlib.sha256(revised).hexdigest(),
        "removed_writable_bytes": 65536,
        "changed_declarations": ["activationWork"],
        "scope": "reserved window diagnostic abort on access; not proven silicon fault behavior or full board",
    }
