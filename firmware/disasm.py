"""Static control flow of classic 8051 code. Computed jumps end a path."""

from collections.abc import Iterable

# One row per high nibble. Treat the undefined A5 as a single byte.
LENGTH = tuple(map(int, (
    "1231121111111111"
    "3231121111111111"
    "3211221111111111"
    "3211221111111111"
    "2223221111111111"
    "2223221111111111"
    "2223221111111111"
    "2221232222222222"
    "2221132222222222"
    "3221221111111111"
    "2221112222222222"
    "2221333333333333"
    "2221121111111111"
    "2221131122222222"
    "1211121111111111"
    "1211121111111111"
)))


def targets(rom: bytes, addr: int) -> list[int]:
    """Explicit branch and call destinations, excluding fall-through."""
    op = rom[addr]
    end = addr + LENGTH[op]
    if end > len(rom):
        return []
    if op in (0x02, 0x12):
        return [(rom[addr + 1] << 8) | rom[addr + 2]]
    if op & 0x0F == 1:  # AJMP/ACALL take the page of the next instruction
        return [(end & 0xF800) | ((op & 0xE0) << 3) | rom[addr + 1]]
    if (op in (0x10, 0x20, 0x30, 0x40, 0x50, 0x60, 0x70, 0x80, 0xD5)
            or 0xB4 <= op <= 0xBF or 0xD8 <= op <= 0xDF):
        offset = rom[end - 1]
        return [(end + (offset if offset < 128 else offset - 256)) & 0xFFFF]
    return []


def instruction_starts(rom: bytes, entries: Iterable[int]) -> set[int]:
    starts = set()
    pending = list(entries)
    while pending:
        addr = pending.pop()
        while 0 <= addr < len(rom) and addr not in starts:
            op = rom[addr]
            if addr + LENGTH[op] > len(rom):
                break
            starts.add(addr)
            pending.extend(targets(rom, addr))
            if op in (0x02, 0x22, 0x32, 0x73, 0x80) or op & 0x1F == 1:
                break
            addr += LENGTH[op]
    return starts
