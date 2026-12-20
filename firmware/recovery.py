"""Reviewed MS509 stock ranges. All upper bounds are exclusive."""

RESERVED: list[tuple[int, int, str]] = [
    (0x0000, 0x0030, "vectors"),
    (0xC1C4, 0xC2A2, "timer-1 ISR"),
    (0xEE4A, 0xEE5C, "UART"),
    (0xE297, 0xE29A, "baud entry"),
    (0xC92A, 0xC959, "Home key dispatch"),
    (0xE1D4, 0xE1F1, "startup key wait"),
    (0x970C, 0x9908, "PC updater"),
]

# Diff of each published body against stock. Only the two operand bytes
# of pc_entry.asm's LCALL poll changed. The opcode itself stayed 0x12.
POLL_OPERANDS = {0xC92B: 0x2E, 0xC92C: 0x03}
GRANDFATHERED: dict[str, set[int]] = {
    version: set(POLL_OPERANDS)
    for version in ("1.7.0", "1.7.1", "1.8.0", "1.9.0")
}

# Populate with the early entry stub and the hooks its trace exercises.
RECOVERY_CRITICAL: list[tuple[int, int, str]] = []
RECOVERY_ALLOW: dict[str, set[tuple[int, int]]] = {}
