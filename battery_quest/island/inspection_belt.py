"""Read the inspection queue and diverter from the clocked trainer."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island.fixtures import FIXTURE_SPRITE, capture_frame, draw_fixture
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center


STOP = 44
FIXTURES = {"L0": "inspection_tag", "L1": "recheck_gate"}
STATES = {"L0": ("Clear", "Mark"), "L1": ("Pass", "Recheck")}


def output(circuit, row, pin):
    """A protected low signal selects Pass. An open or unsafe output selects no route."""
    if circuit.short or pin in circuit.bare_leds:
        return "!"
    if row is None or pin not in circuit.pins:
        return "?"
    return row.actual[circuit.lesson.outputs.index(pin)]


def label(pin, reading):
    if reading in ("0", "1"):
        return STATES[pin][int(reading)]
    return reading


def art_state(reading, frame=0, *, show_unknown=True):
    bit = {"0": 0, "1": 1}.get(reading)
    return bit == 1, frame if bit == 1 else 0, bit, show_unknown and reading == "?"


def draw_practice(c, area, demo, age, *, labels=True):
    """Show current reports separately from the two stored stages."""
    a, b, queue = (demo.bits[key] for key in ("A", "B", "Q0"))
    exit_bit = demo.result["L1"]
    x, y, width, _ = area
    card_width = (width - 24) // 3
    for j, (pin, role, text, high) in enumerate((
        ("A / B", "Reports", "Match" if a == b else "Differ", a != b),
        ("Q0", "Queue", STATES["L0"][queue], queue),
        ("L1", "Exit", STATES["L1"][exit_bit], exit_bit),
    )):
        panel = pg.Rect(x + j * (card_width + 12), y, card_width, 106)
        mid = panel.centerx
        color = GOLD if high else MINT
        c.box(panel, DEEP, EDGE)
        title = (role if j == 0 else f"{role} {pin}") if labels else pin
        center(c, title, (mid, y + 15), 21, WHITE)
        if j == 0:
            for dx, name, bit in ((-34, "A", a), (34, "B", b)):
                c.box((mid + dx - 20, y + 35, 40, 33), GOLD if bit else SEA, FOAM)
                center(c, f"{name} {bit}", (mid + dx, y + 51), 21, INK if bit else WHITE)
            c.box((mid - 7, y + 46, 14, 2), color)
            c.box((mid - 7, y + 54, 14, 2), color)
            if high:
                pg.draw.line(c.screen, color, (mid - 4, y + 60), (mid + 5, y + 41), 2)
        else:
            output_pin = "L0" if j == 1 else "L1"
            just_changed = age is not None and demo.before_tick[-j] != str(high)
            frame = capture_frame(age) if just_changed and high else 0
            sprite = pg.Surface((54, 18), pg.SRCALPHA)
            draw_fixture(sprite, FIXTURES[output_pin], high, j == 2, frame, route=high, mounted=False)
            housing = pg.transform.scale_by(sprite.subsurface(FIXTURE_SPRITE), 3)
            c.screen.blit(housing, housing.get_rect(center=(mid, y + 55)))
        center(c, text if labels else str(int(high)), (mid, y + 89), 19, color)
