"""Conservative candidates inside deliberately cleared stock storage."""

from build import BODY, DOCS, NAME, ROOT, assemble_source, transform
from checks import COPY_CASES, code_references, runs, starts
from disasm import LENGTH
from recovery import RESERVED, RECOVERY_CRITICAL
from versions import REGIONS
import repack


def inventory(rom_stock: bytes, rom_190: bytes) -> list[tuple[int, int]]:
    # Other zero runs include indexed data (e.g. glyphs and coefficients).
    # Only use known holes in the two areas cleared by build.py.
    free = set(range(0x227, 0xAAF)) | set(range(0x2979, 0x2E91))
    free.intersection_update(i for i, value in enumerate(rom_190) if value == 0)
    # Protect even NOPs and literal zero bytes inside assembled modules.
    for path in (ROOT / "src").glob("*.asm"):
        free.difference_update(assemble_source(path.read_text()))
    for lo, hi in [(0x227, 0x617), (0x620, 0x700), (0x2BA6, 0x2CDF), (0x2CEB, 0x2DC1)]:
        free.difference_update(range(lo, hi))
    for regions in REGIONS.values():
        for lo, hi in regions:
            free.difference_update(range(lo, hi))
    for lo, hi, _ in RESERVED + RECOVERY_CRITICAL:
        free.difference_update(range(lo, hi))
    for rom in (rom_stock, rom_190):
        decoded = starts(rom)
        for i in decoded:
            free.difference_update(range(i, i + LENGTH[rom[i]]))
        for i in code_references(rom, 0, len(rom), decoded):
            if rom[i] == 0x90:  # static branch destinations already visited
                free.discard(int.from_bytes(rom[i+1:i+3], "big"))
    return sorted(runs(free), key=lambda span: span[0] - span[1])


def reclaimed(rom_190: bytes) -> list[tuple[int, int]]:
    """Conditional v2 allocations, separate from untouched zero-filled gaps."""
    packed = repack.mode06(rom_190)
    if any(i in packed for i in range(*repack.FREE)):
        raise ValueError("Mode 06 dictionary occupies the proposed allocation")
    return [repack.FREE, *COPY_CASES]


if __name__ == "__main__":
    stock = (DOCS / "Autel-MS509-M45PE16-Stock.bin").read_bytes()
    app = (DOCS / NAME.replace("1.7.0", "1.9.0")).read_bytes()
    rom_190 = transform(app[:BODY])
    print("Conditional v2 allocations (Mode 06 packing and Keil copy cases)")
    for lo, hi in reclaimed(rom_190):
        print(f"0x{lo:04X}–0x{hi:04X}  {hi-lo} B")
    print("Unallocated zero-filled gaps")
    for lo, hi in inventory(transform(stock[:BODY]), rom_190):
        print(f"0x{lo:04X}–0x{hi:04X}  {hi-lo} B")
