"""Scenery at the edges of the three single-lamp challenge previews."""

from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island.island_art import FOAM, SUN, center


def ferry(c, x, direction, call, permit):
    """A caller sails up to the ferry bell. A permit raises the pennant."""
    x += direction * 3 * round(6 * call)
    deck = 289 - round(2 * call)
    color = GOLD if call > 0 else "#6791af"
    c.box((x - 24, deck + 8, 48, 4), INK)
    c.box((x - 16, deck - 17, 32, 17), INK)
    c.box((x - 13, deck - 14, 26, 13), color)
    for dx in (-10, 2):
        c.box((x + dx, deck - 11, 8, 7), "#174565")
        c.box((x + dx, deck - 11, 3, 3), FOAM)
    c.box((x - 18, deck - 20, 36, 5), WHITE)
    c.box((x - 2, deck - 51, 4, 32), INK)
    c.box((x - 2, deck - 51, 2, 32), FOAM)
    y = deck - 33 - 3 * round(6 * permit)
    for j, w in enumerate((9, 18, 21, 15, 6)):
        c.box((x + 2 if direction > 0 else x - w - 2, y + j * 3, w, 3), MINT if permit else "#8192ad")
    for j, width in enumerate((60, 54, 48, 42)):
        c.box((x - width // 2, deck + 3 * j, width, 3), (WHITE, "#ee6b55", "#a33547", INK)[j])
    c.box((x - 26, deck + 13, 44, 3), "#7abfd1")
    if call:
        for j in range(2):
            shift = 4 * round(4 * call)
            c.box((x - direction * (26 + shift + 5 * j) - 5, deck + 7 + j * 6, 10, 3), WHITE)


def flag(c, x, direction, raised, watching, flutter):
    """Place the flag at its current report and animate only the free edge of the cloth."""
    c.box((x - 15, 296, 30, 8), INK)
    c.box((x - 12, 296, 24, 3), FOAM)
    c.box((x - 4, 224, 8, 72), INK)
    c.box((x - 2, 224, 3, 72), "#c7dfe2")
    c.box((x - 7, 215, 14, 12), INK)
    c.box((x - 4, 217, 8, 7), MINT if watching else "#59728d")
    if watching:
        for dx in (-1, 1):
            c.box((x + dx * 16 - 2, 219, 5, 3), MINT)
    y = 227 if raised else 266
    for j, w in enumerate((12, 21, 33, 42, 48, 39, 27, 15, 6)):
        w -= round(min(w / 30, 1) * 9 * flutter)
        left = x + 3 if direction > 0 else x - 3 - w
        color = (GOLD if direction > 0 else "#ff838a") if raised else "#769aba"
        c.box((left, y + j * 3, w, 3), WHITE if j in (2, 3) else color)


def spotlight(c, x, lit, stop, lamp):
    """Show the separate start and stage-clear lights even while Stop is pressed."""
    c.box((x - 19, 212, 38, 8), INK)
    c.box((x - 12, 220, 24, 19), "#313353")
    c.box((x - 14, 238, 28, 6), lamp if lit else "#77889c")
    reach = round(17 * lit * (1 - stop))
    for j in range(reach):
        width = 10 + j
        c.box((x - width, 245 + 3 * j, width * 2, 3), "#92719a" if j < 9 else "#80638e")
        c.box((x - width // 2, 245 + 3 * j, width, 3), lamp)
    if reach:
        c.box((x - 26, 297, 52, 4), SUN)
    if stop:
        y = 244 + 3 * round(8 * stop)
        c.box((x - 18, y, 36, 18), INK)
        c.box((x - 15, y + 3, 30, 12), "#e13f4b")
        c.box((x - 9, y + 7, 18, 4), WHITE)


def draw(c, preview):
    """Show every input changing, even when the goal's output stays dark."""
    n = preview.number
    if n == 20:
        return
    old = c.screen.get_clip()
    c.screen.set_clip((753, 203, 324, 110))
    if n == 34:
        watching = preview.bits["C"]
        for pin, x, direction in (("A", 781, 1), ("B", 1049, -1)):
            raised = preview.bits[pin]
            slide = c.menu.motion(c, (preview, pin), raised, .22)
            flag(c, x, direction, raised, watching, abs(raised - slide.value(c.animation_time)))
    else:
        a, b, third = [c.menu.motion(c, (preview, pin), value, .4).value(c.animation_time)
                       for pin, value in preview.bits.items()]
        if n == 27:
            ferry(c, 790, 1, a, third)
            ferry(c, 1040, -1, b, third)
        elif n == 39:
            spotlight(c, 803, a, b, GOLD)
            spotlight(c, 1027, third, b, MINT)
    c.screen.set_clip(old)
    for x, pin in ((804, "A"), (1026, "C" if n == 39 else "B")):
        center(c, pin, (x, 334), 16, GOLD if preview.bits[pin] else FOAM, True)
