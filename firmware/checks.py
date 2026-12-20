"""Static checks shared by the base and revision builders."""

import recovery
from disasm import LENGTH, instruction_starts, targets

# Three XRAM-to-XRAM callers always dispatch via 0x1CE1 to 0x1D14.
# Unselected Keil copy cases, reviewed in test_recovery.py.
COPY_CASES = ((0x1C73, 0x1CC3), (0x1CE3, 0x1D0D), (0x1D32, 0x1D3F))
VECTORS = (0, 3, 0x0B, 0x13, 0x1B, 0x23)
ALLOWED_TAILS = dict.fromkeys(
    (0x299A, 0x2B94, 0x2DED, 0x7F9A),
    "Preserve unused instruction tails for binary compatibility with v1.7.0.",
)


def starts(rom):
    entries = set(VECTORS)
    for i, op in enumerate(rom):
        if op in (2, 0x12):
            entries.update(targets(rom, i))
    return instruction_starts(rom, entries)

# These are data in stock, even where an accidental opcode stream crosses
# them. Some are reused for code, reached through the new hooks.
STOCK_DATA = (
    (0x227, 0xAAF),     # original descriptors
    (0xABC, 0xE4A),     # original Mode 06 descriptors
    (0x1015, 0x102B),   # menu labels
    (0x110F, 0x111D),   # old print menu
    (0x2979, 0x2E91),   # retired bitmap
    (0x36BA, 0x36C6),   # battery glyphs 8A and 8B
    (0x37F2, 0x39D2),   # 20 large glyphs
    (0xEBA7, 0xEBBB),   # version strings
)

# Reviewed one-byte immediate edits. Require the exact opcode and value.
IMMEDIATES = {
    0x2FD2: (0x24, 0x8F),  # relocated table, low and high
    0x2FD8: (0x34, 0x0A),
    0x328B: (0x54, 0x70),  # descriptor mask
    0x33C6: (0x94, 4),     # code count
    0xE1C2: (0x7D, 4),     # caption length
    0xE473: (0x94, 31),    # contrast
    0xE47A: (0x74, 31),
}


def runs(addresses):
    for lo in sorted(addresses):
        if lo - 1 not in addresses:
            hi = lo + 1
            while hi in addresses:
                hi += 1
            yield lo, hi


def boundary_errors(stock: bytes, app: bytes, patched: set[int],
                    allowed_tails: dict[int, str]) -> list[str]:
    """Use complete emitted spans, including operands equal to stock."""
    errors = []
    # The computed menu dispatch is a table of consecutive LJMPs.
    entries = set(VECTORS) | set(range(0x9BA8, 0x9BC9, 3))
    original = starts(stock) | entries | {lo for lo, _ in COPY_CASES}
    ends = []
    for lo, hi in runs(patched):
        if any(a <= lo and hi <= b for a, b in STOCK_DATA):
            continue
        if hi == lo + 1 and lo in IMMEDIATES and (app[lo-1], app[lo]) == IMMEDIATES[lo]:
            continue
        if lo in allowed_tails:
            continue
        if lo not in original:
            errors.append(f"{lo:#06x} is not a stock instruction start")
            continue
        entries.add(lo)
        ends.append(hi)

    # Raw long-call patterns also occur in strings and bitmaps. Use actual
    # paths from the vectors, dispatch and hooks for fall-through/conflicts.
    live = instruction_starts(app, entries)
    for hi in ends:
        if hi in live and hi not in original and hi not in allowed_tails:
            errors.append(f"execution resumes inside a stock instruction at {hi:#06x}")
    operands = {i + n for i in live for n in range(1, LENGTH[app[i]])}
    decoded = starts(app) | live
    for i in sorted(decoded - operands):
        # Constants, Mode 06 row and dictionary bytes, bit masks and glyphs.
        if i not in live and (0x1C0 <= i < 0x227 or 0x2971 <= i < 0x2979
                              or 0x37F2 <= i < 0x3806 or 0xABC <= i < 0xB8E
                              or 0xC00 <= i < 0xCBE):
            continue
        for dest in targets(app, i):
            if dest in patched and (dest not in decoded or dest in operands):
                errors.append(f"{i:#06x} targets a non-instruction at {dest:#06x}")
    return errors


def reserved_errors(version: str, patched: set[int]) -> list[str]:
    allowed = recovery.GRANDFATHERED.get(version, set())
    # The inherited two-byte operand must stay intact as a pair.
    new = patched - allowed if allowed <= patched else patched
    return [
        f"{version} modifies reserved {name} at {i:#06x}"
        for lo, hi, name in recovery.RESERVED
        for i in range(lo, hi) if i in new
    ]


def recovery_errors(version: str, patched: set[int]) -> list[str]:
    allowed = recovery.RECOVERY_ALLOW.get(version, set())
    return [
        f"{version} modifies recovery-critical {name} at {i:#06x}"
        for lo, hi, name in recovery.RECOVERY_CRITICAL
        if (lo, hi) not in allowed
        for i in range(lo, hi) if i in patched
    ]


def check_overlay(version, stock, app, patched):
    errors = boundary_errors(stock, app, patched, ALLOWED_TAILS)
    changed = {i for i, value in enumerate(app) if stock[i] != value}
    errors.extend(reserved_errors(version, changed))
    for i in changed & recovery.GRANDFATHERED.get(version, set()):
        if app[i] != recovery.POLL_OPERANDS[i]:
            errors.append(f"{version} changes grandfathered poll target at {i:#06x}")
    errors.extend(recovery_errors(version, patched))
    if errors:
        raise ValueError("\n".join(errors))


def code_references(rom: bytes, lo: int, hi: int, starts: set[int]) -> list[int]:
    """Include all DPTR loads, even without an adjacent MOVC."""
    refs = []
    for i in sorted(starts):
        op = rom[i]
        if op == 0x90:
            addresses = [int.from_bytes(rom[i+1:i+3], "big")]
        elif op in (0x02, 0x12) or op & 0x0F == 1:
            addresses = targets(rom, i)
        else:
            continue
        if any(lo <= addr < hi for addr in addresses):
            refs.append(i)
    return refs


def _reads_code(rom, addr):
    # Stock passes some table addresses to helpers starting CLR A; MOVC.
    if rom[addr:addr+1] in (b"\x12", b"\x02"):
        dest = targets(rom, addr)
        if not dest:
            return False
        addr = dest[0]
    return rom.startswith((b"\x93", b"\xe4\x93"), addr)


def xram_references(rom: bytes, lo: int, hi: int, starts: set[int]) -> list[int]:
    """Conservatively include ambiguous DPTR loads and unknown Ri offsets."""
    refs = []
    for i in sorted(starts):
        if rom[i] == 0x90:
            addr = int.from_bytes(rom[i+1:i+3], "big")
            if lo <= addr < hi and not _reads_code(rom, i + 3):
                refs.append(i)
        elif rom[i] in (0xE2, 0xE3, 0xF2, 0xF3):
            if i - 3 in starts and rom[i-3:i-1] == b"\x75\xa0":  # MOV P2,#page
                page = rom[i-1] << 8
                if lo < page + 256 and hi > page:
                    refs.append(i)
    return refs
