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
    for version in ("1.7.0", "1.7.1", "1.8.0", "1.9.0", "2.0.0", "2.0.1")
}

# The early route is entirely independent through the first instruction
# of the updater. The updater itself uses the existing display and language
# dispatch hooks. Pin their executed branches separately from the stub.
STUB_RANGES = [(0xD376, 0xD379), (0x1C73, 0x1CC3), (0x1CE3, 0x1D0D), (0x1D32, 0x1D3F)]
DISPLAY = [
    (0xD584, 0xD587, "updater label lookup"),
    (0x0940, 0x0945, "label family check"),
    (0x0949, 0x094F, "stock label check"),
    (0x096E, 0x0971, "stock label dispatch"),
    (0x2B59, 0x2B5C, "label namespace"),
    (0x2B75, 0x2B7B, "stock label namespace"),
    (0x2B7F, 0x2B88, "stock unit check"),
    (0x2B8D, 0x2B94, "stock lookup tail"),
    (0xDBFD, 0xDC00, "updater directory reload at 980C"),
    (0x32BC, 0x32C6, "alternate directory read"),
    (0x3FA3, 0x3FAD, "alternate directory marker"),
    (0x2A70, 0x2A79, "second marker dispatch"),
    (0x3F5B, 0x3F61, "stock directory fallback"),
]
VALIDATION = [(0x386C, 0x38A1, "1.7.1 directory validation")]
EXPORT_LABEL = [(0x3915, 0x3920, "1.9.0 label family dispatch")]
RECOVERY_CRITICAL = [
    *((lo, hi, "early LEFT recovery") for lo, hi in STUB_RANGES),
    (0x970C, 0x9908, "stock updater"),
    *DISPLAY, *VALIDATION, *EXPORT_LABEL,
]
RECOVERY_ALLOW = {
    version: {(lo, hi) for lo, hi, _ in hooks}
    for version, hooks in {
        "1.7.0": DISPLAY,
        "1.7.1": DISPLAY + VALIDATION,
        "1.8.0": DISPLAY + VALIDATION,
        "1.9.0": DISPLAY + VALIDATION + EXPORT_LABEL,
        "2.0.0": DISPLAY + VALIDATION + EXPORT_LABEL,
    }.items()
}
RECOVERY_ALLOW["2.0.0"].update(STUB_RANGES)
RECOVERY_ALLOW["2.0.1"] = RECOVERY_ALLOW["2.0.0"].copy()
