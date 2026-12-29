"""A transmitter calibration fixture driven by the real series-circuit reading."""

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, MINT, RED, WHITE
from battery_quest.island.island_art import DEEP, FOAM, SEA
from battery_quest.island.island_branches import measured_paths, series_reading


STOP = 2
TARGET_OHMS = 320


def reading(circuit):
    """Return the drive current only when the LED has a measurable, protected path."""
    if circuit.short or circuit.unprotected:
        return "Check wiring", None, RED
    if "A" not in circuit.nodes or "K" not in circuit.nodes:
        return "Place emitter", None, FOAM
    if "A" not in circuit.lit:
        return "No beam", None, FOAM
    path = measured_paths(circuit)
    ohms = path.resistance() if path else None
    if not ohms:
        return "Check path", None, GOLD
    emitter = next(part for part in path.components if part.led)
    _, current = series_reading(emitter, ohms)
    if ohms == TARGET_OHMS:
        return "On target", current, MINT
    return ("Drive too high" if ohms < TARGET_OHMS else "Drive too low"), current, GOLD


def target_current(circuit):
    emitter = next(part for part in circuit.lesson.modules if part.led)
    return series_reading(emitter, TARGET_OHMS)[1]


def draw_wide(c, area, circuit):
    """Keep a legible current comparison in the existing status strip."""
    label, current, color = reading(circuit)
    x, y, w, h = area
    c.box(area, SEA)
    c.box((x + 7, y + 6, 6, 11), color)
    c.box((x + 18, y + 6, 6, 11), color)
    value = f"{current:.2f} mA · aim {target_current(circuit):.2f}" if current is not None else ""
    board_text.show(c, (x + 30, y, w - 36, h), f"{label}  ·  {value}" if value else label, color, 20)


def draw(c, area, circuit, *, focused=False):
    """Show the emitted beam next to the trainer's current target and actual reading."""
    label, current, color = reading(circuit)
    x, y = area.topleft
    c.box(area, DEEP, GOLD if focused else "#5b879b")
    for left, face in ((x + 9, x + 24), (x + 71, x + 67)):
        c.box((left, y + 14, 19, 26), "#38627c", "#98bdcf")
        c.box((face, y + 22, 8, 10), color if current is not None else "#60758e")
        c.box((left + 3, y + 41, 14, 4), "#6e8a91")
    if current is not None:
        for offset in (0, 10, 20):
            c.box((x + 37 + offset, y + 25, 6, 3), "#ffe5a6")
    board_text.show(c, (x + 98, y + 4, 183, 24), label, color, 21, centered=True)
    value = f"{current:.2f}" if current is not None else "—"
    goal = f"{value} mA · aim {target_current(circuit):.2f}"
    board_text.show(c, (x + 96, y + 27, 189, 24), goal, WHITE, 19, centered=True)
