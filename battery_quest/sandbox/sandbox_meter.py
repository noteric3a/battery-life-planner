"""Name each hand probe's physical contact independently of the meter's difference reading."""

from battery_quest.common.console import MINT, RED, WHITE, font
from battery_quest.common.wiring import strip
from battery_quest.island import island_board as board
from battery_quest.island.island_art import EDGE, FOAM, SUN, center, wrap
from battery_quest.island.island_editor import local_pin
from battery_quest.island.island_pinout import trainer_pins
from battery_quest.sandbox.sandbox_circuit import LED_ESTIMATE


def contact_role(circuit, h):
    """Name the pin under a tip or sharing its strip, without borrowing a remote part's label."""
    if strip(h)[0] == "bus":
        return {
            "5 V": "Supply", "0 V": "Ground", "LINK": "Linked rail", "FREE": "Free rail",
            "OPEN": "Missing feed", "!": "Conflict",
        }.get(circuit.rail_label(h), "Rail")
    pin = local_pin(circuit.pins, h)
    if not pin:
        return "Jumper" if circuit.probe(h) else "No local pin"
    if pin not in circuit.pins:
        return f"{pin}  ·  Shared strip"
    part = next(m for m in circuit.parts if pin in m.terminals)
    pad = next(p for p in trainer_pins(part) if p.board == pin)
    if part.enable:
        role = f"NOT {pad.name}"
    elif part.op:
        role = f"{part.op} {pad.kind.lower()}"
    elif part.is_button:
        role = f"Button {pad.kind.lower()}"
    elif part.led:
        role = f"{part.label} {'+' if pin == part.pins[0] else '−'}"
    elif part.ohms:
        role = f"{part.ohms} Ω"
    else:
        role = "Switch"
    return f"{pin}  ·  {role}"


def draw_meter(g):
    """Keep the connected tip legible when the other one floats or moves to another board."""
    c, reading = g.c, g.manual_reading
    floating = reading and reading.startswith("Floating")
    if reading and reading.startswith(LED_ESTIMATE):
        reading = "≈ " + reading.removeprefix(LED_ESTIMATE)
    if reading and not floating and not reading.endswith(" V"):
        wrap(c, reading, (140, 88, 533, 50), 17, SUN)
        reading = None
    else:
        for i, (name, color) in enumerate((("Red", RED), ("Black", FOAM))):
            y = 85 + 26 * i
            c.text(name, 140, y + 2, 16, color, True)
            if i >= len(g.tips):
                c.text("Choose a contact", 247, y, 17, WHITE)
                continue
            h = g.tips[i]
            if h not in g.tip_labels:
                value = "—" if g.circuit.short else g.circuit.row_voltage(g.live, h)
                g.tip_labels[h] = contact_role(g.circuit, h), value
            role, value = g.tip_labels[h]
            c.text(board.address(h), 247, y, 16, WHITE)
            c.text(role, 393, y, 16, color, width=183)
            x = 672 - font(16).size(value)[0]
            c.text(value, x, y, 16, SUN if value == "FLOAT" else WHITE)
    c.box((690, 84, 220, 54), "#071f2a", EDGE)
    size = 19 if reading and reading.startswith("≈") else 23
    position = (800, 111)
    if reading and g.moving_tip is not None:
        center(c, "LAST READING", (800, 96), 15, FOAM)
        position = (800, 120)
    if floating:
        center(c, "FLOAT", position, size, SUN, True)
    else:
        center(c, reading or "— V", position, size, MINT if reading else FOAM, True)
