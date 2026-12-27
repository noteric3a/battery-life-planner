"""Connect the campaign's signal names to the Arduino Nano Classic headers."""

from battery_quest.common.wiring import COLUMNS, allowed_rows, dimensions, locations, pins

NANO = "nano"
NANO_SLOT = 2
NANO_ROWS = tuple(sorted(allowed_rows(NANO), key=lambda row: abs(row - 2)))
HEADER_LENGTH = dimensions(NANO)[0]
NANO_FIRST = HEADER_LENGTH // 2
NANO_LAST = COLUMNS - HEADER_LENGTH + NANO_FIRST

# V and G use the power-side header. D2–D4 are on the other header.
NANO_NAMES = {"V": "5V", "G": "GND", "I": "D2", "J": "D3", "E": "D4"}
NANO_HEADER = {
    alias: next(
        pin for pin in pins(NANO)
        if pin.name == name and (alias != "G" or pin.key.startswith("left"))
    )
    for alias, name in NANO_NAMES.items()
}


def nano_slot(slot):
    """Identify a full Nano anchor in saves that also predate the real board."""
    return isinstance(slot, (list, tuple)) and len(slot) == 4 and slot[3] == NANO_SLOT


def nano_anchor(slot):
    """The common footprint is measured from the first header column."""
    page, column, row = slot[:3]
    return page, column - NANO_FIRST, row


def nano_holes(slot):
    """Return the breadboard holes for the signal and power pins used by a level."""
    header = locations(NANO, nano_anchor(slot))
    return {alias: header[pin.key] for alias, pin in NANO_HEADER.items()}


def power_status(circuit, pin):
    """Report actual supply connections. A logic high is not a power supply."""
    if circuit.short:
        return "Conflict"
    rail = circuit.required_rails[pin]
    if circuit.nodes[pin] == circuit.nodes[rail]:
        return "5 V" if rail == "+" else "0 V"
    if circuit.wrong_feed(pin, rail):
        return "Wrong"
    return "Row off" if circuit.spare_rail(pin) else "Open"
