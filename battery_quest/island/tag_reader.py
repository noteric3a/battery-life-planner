"""A dock pass reader driven by the protected L signal."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.fixtures import FIXTURE_SPRITE, capture_frame, draw_fixture
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center


STOP = 47
STATES = {"0": "Reader idle", "1": "Read signal", "?": "No L signal", "!": "Check L"}
RECEIPTS = {"1": "L was high", "0": "L was low", None: "None this step", "?": "No L signal", "!": "Check L"}


def command(circuit, row):
    """Keep a valid low separate from an open or unsafe trigger."""
    if circuit.short or "L" in circuit.bare_leds:
        return "!"
    if row is None or "L" not in circuit.pins:
        return "?"
    return row.actual[circuit.lesson.outputs.index("L")]


def station(c, area, present, trigger, last, *, age=None, labels=True):
    """Show tag presence, the live command and the last sampled command separately."""
    x, y, width, height = area
    left, middle, right = (x + width * i // 6 for i in (1, 3, 5))
    face = y + height // 2
    c.box(area, DEEP, EDGE)
    for divider in (x + width // 3, x + width * 2 // 3):
        c.box((divider, y + 10, 1, height - 20), EDGE)

    c.box((left - 30, face - 17, 60, 34), SEA, FOAM if present else EDGE)
    if present:
        c.box((left - 25, face - 12, 50, 24), "#f1dbb1")
        for mark, weight in ((-18, 3), (-12, 2), (-7, 4), (0, 2), (5, 3), (12, 2), (17, 2)):
            c.box((left + mark, face - 7, weight, 14), DEEP)
    else:
        c.box((left - 13, face - 1, 26, 3), EDGE)

    scan = trigger == "1"
    sprite = pg.Surface((54, 18), pg.SRCALPHA)
    draw_fixture(sprite, "pass_reader", scan, False, capture_frame(age) if scan else 0,
                 mounted=False, unknown=trigger == "?")
    picture = pg.transform.scale_by(sprite.subsurface(FIXTURE_SPRITE), 3)
    c.screen.blit(picture, picture.get_rect(center=(middle, face)))

    if last == "1":
        c.box((right - 22, face - 18, 44, 36), "#fff1cd", GOLD)
        pg.draw.lines(c.screen, "#276349", False,
                      ((right - 12, face), (right - 4, face + 8), (right + 13, face - 9)), 4)
    else:
        c.box((right - 22, face - 18, 44, 36), SEA, EDGE)
        center(c, "–" if last is None or last == "0" else last, (right, face), 22, FOAM)

    headings = ("Sensor A", "Reader L", "Last Tick") if labels else ("A", "L", "Last Tick")
    values = ("Pass in" if present else "Slot empty", STATES[trigger], RECEIPTS[last])
    if not labels:
        values = (str(present), trigger, last or "–")
    for at, heading, value in zip((left, middle, right), headings, values, strict=True):
        center(c, heading, (at, y + 15), 19, WHITE)
        active = value in ("Read signal", "L was high")
        center(c, value, (at, y + height - 12), 18, GOLD if active else MINT)
