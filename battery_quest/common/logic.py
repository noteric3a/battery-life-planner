"""Static CMOS logic on breadboard nets. Unresolved inputs stay unknown."""

from collections import Counter
from math import isclose

OPERATIONS = {
    "AND": all,
    "OR": any,
    "NAND": lambda levels: not all(levels),
    "NOR": lambda levels: not any(levels),
    "XOR": lambda levels: sum(levels) % 2 == 1,
    "NOT": lambda levels: not levels[0],
}


def channels(pins):
    """Group 1A, 1B, ... with 1Y, regardless of physical package order."""
    return {
        p.key: tuple(q.key for q in pins if q.role == "input" and q.key[0] == p.key[0])
        for p in pins
        if p.role == "output"
    }


def level(voltage, vcc):
    """Recognize ground and VCC as logic levels, leaving other voltages unknown."""
    if voltage == 0:
        return False
    if voltage is not None and isclose(voltage, vcc):
        return True
    return None


def resolve_logic(nets, chips):
    """Resolve rail-driven gates and cascades without guessing the state of a feedback loop."""
    outputs = {}
    if not chips:
        return outputs
    contacts = Counter(net for entries in nets.terminals.values() for pin, net in entries)
    drivers = Counter(net for ref in chips for pin, net in nets.terminals[ref] if pin.role == "output")
    voltages = {**nets.drives, nets.ground: 0}
    # A GPIO wired to a chip output is a receiver, not another high source.
    for net in drivers.keys() & nets.gpios:
        voltages.pop(net)
        nets.drives.pop(net)
        nets.gpios.discard(net)
    pending = []
    for ref, operation in chips.items():
        if ref not in nets.powered:
            continue
        terminals = nets.terminals[ref]
        by_key = {pin.key: net for pin, net in terminals}
        vcc = voltages[by_key["VCC"]]
        if not 2 <= vcc <= 6:
            nets.input_errors[ref] = f"VCC is {vcc:g} V. Use 2–6 V for 74HC logic."
            continue
        for key, inputs in channels([pin for pin, _ in terminals]).items():
            out = by_key[key]
            if out in voltages or drivers[out] > 1:
                nets.input_errors[ref] = f"{key} is tied to a rail or another output. Separate the drivers."
                continue
            pending.append((ref, key, out, [by_key[p] for p in inputs], operation, vcc))

    while pending:
        waiting = []
        for gate in pending:
            ref, key, out, inputs, operation, vcc = gate
            values = [level(voltages.get(net), vcc) for net in inputs]
            if None in values:
                waiting.append(gate)
                continue
            outputs[out] = vcc if OPERATIONS[operation](values) else 0
            voltages[out] = outputs[out]
        if len(waiting) == len(pending):
            break
        pending = waiting
    for ref, key, out, *_ in pending:
        if contacts[out] > 1:
            nets.input_errors.setdefault(
                ref, f"{key} is unknown. Drive gate {key[0]} inputs from GND, VCC or a resolved output."
            )
    return outputs
