"""Show the single call and the two routes of the Split Channel lesson."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.common.contact_motion import along, arc_lengths
from battery_quest.island import lesson_zoom
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center
from battery_quest.island.island_signals import prompt_ring, signal_lamp


VIEW = pg.Rect(585, 503, 158, 36)
CONTROLS = {
    "A": pg.Rect(586, 387, 134, 48),
    "B": pg.Rect(786, 514, 146, 48),
}

_INLET = (720, 411)
_JOINT = (824, 411)
_OUTLETS = (
    ("L1", "Uplink", 1, pg.Rect(994, 321, 128, 94), 368),
    ("L0", "Downlink", 0, pg.Rect(994, 425, 128, 94), 472),
)
_QUIET = "#6e8d9e"


def toggle_view(c, demo):
    """Retire the old buttons without resetting any wires, bits or steps."""
    demo.channel_gates = not demo.channel_gates
    c.targets.clear()
    c.press(lesson_zoom.point(demo, VIEW.center))


def view_button(c, demo):
    label = "Route [G]" if demo.channel_gates else "Gates [G]"
    c.button(VIEW, label, partial(toggle_view, c, demo), FOAM, INK)


def prompt(demo):
    if not demo.powered:
        return "The lower path is open. Choose Gates [G] to reconnect EN."
    if demo.next_input:
        pin, _ = demo.next_input
        if pin == "B":
            if not demo.bits["A"]:
                return "A is off. Will switching B alone light either lamp?"
            return "Keep the call on. Which lamp will get it when B changes?"
        if demo.bits["A"]:
            return "B still picks a lamp. What happens when you stop the call?"
        return "A sends the call. Follow the gold path to see where it goes."
    if not demo.bits["A"]:
        return "Try switching B. The gold path moves, but without a call both lamps stay off."
    return f"L{demo.bits['B']} gets the call. The other lamp stays off."


def _switch(c):
    corners = ((766, 366), (922, 328), (922, 504), (766, 455))
    pg.draw.polygon(c.screen, "#091c2e", [(x + 4, y + 5) for x, y in corners])
    pg.draw.polygon(c.screen, "#123b4b", corners)
    pg.draw.lines(c.screen, FOAM, True, corners, 4)
    center(c, "Selector", (798, 492), 18, MINT)
    pg.draw.line(c.screen, MINT, (859, 483), CONTROLS["B"].midtop, 4)
    c.box((854, 479, 11, 11), MINT)


def _branch(c, y, number, chosen, bit):
    """Keep the selection legible through a zero and an interrupted signal."""
    ink = GOLD if chosen else _QUIET
    lane = (_JOINT, (875, y), (944, y))
    pg.draw.lines(c.screen, ink, False, lane, 5 if chosen else 3)
    center(c, number, (899, y - 19), 16, ink, True)
    if bit is None:
        # With no signal, stop the selected path at the open contact.
        c.box((941, y - 3, 7, 7), ink, DEEP)
        pg.draw.line(c.screen, _QUIET, (959, y - 7), (972, y), 3)
        pg.draw.line(c.screen, _QUIET, (972, y), (989, y), 3)
    elif chosen:
        pg.draw.line(c.screen, GOLD, lane[-1], (982, y), 5)
        pg.draw.polygon(c.screen, GOLD, ((979, y - 8), (992, y), (979, y + 8)))
    else:
        pg.draw.line(c.screen, _QUIET, lane[-1], (985, y), 3)
        c.box((984, y - 3, 6, 7), _QUIET)
    return (_INLET, *lane, (985, y))


def _lamp(c, demo, pin, name, card, bit, chosen, travel):
    c.box(card, SEA, GOLD if chosen else EDGE)
    center(c, f"{name} {pin}", (card.centerx, card.y + 14), 17, WHITE)
    signal_lamp(c, demo, card.centerx, card.y + 44, bit == 1, False, pin, dim=bit is None,
                frame=capture_frame(travel * .72) if bit else 0)
    label, ink = {None: ("? Unknown", GOLD), 0: ("0 Off", FOAM), 1: ("1 On", MINT)}[bit]
    center(c, label, (card.centerx, card.bottom - 15), 19, ink)


def circuit(c, demo, elapsed):
    """Draw a complete playable route diagram inside the standard lesson panel."""
    select = demo.bits["B"]
    result = demo.result
    travel = 1.0 if c.reduced_motion else min(1.0, max(0.0, elapsed / .46))
    center(c, "Call", (CONTROLS["A"].centerx, 365), 18, FOAM)
    _switch(c)
    pg.draw.line(c.screen, GOLD, _INLET, _JOINT, 5)
    # Paint the inactive lead first so the selected one meets the inlet cleanly.
    pulse = None
    for pin, name, number, card, y in sorted(_OUTLETS, key=lambda out: out[2] == select):
        chosen, bit = number == select, result[pin]
        route = _branch(c, y, number, chosen, bit)
        _lamp(c, demo, pin, name, card, bit, chosen, travel if chosen else 1)
        if chosen and bit is not None:
            pulse = route, bit
    pg.draw.circle(c.screen, GOLD, _JOINT, 7)
    pg.draw.circle(c.screen, DEEP, _JOINT, 3)
    if pulse and travel < 1:
        path, bit = pulse
        lengths = arc_lengths(path)
        _, (x, y) = along(path, lengths, lengths[-1] * travel)
        c.box((x - 6, y - 6, 13, 13), DEEP)
        c.box((x - 4, y - 4, 9, 9), WHITE)
        if bit == 0:
            c.box((x - 2, y - 2, 5, 5), DEEP)
    if not demo.powered:
        center(c, "NOT EN open", (1058, 541), 16, GOLD)

    action = demo.next_input
    for index, (pin, rect) in enumerate(CONTROLS.items(), 1):
        bit = demo.bits[pin]
        c.button(rect, f"{pin} = {bit}   [{index}]", partial(demo.toggle, pin),
                 MINT if bit else TILE, INK if bit else WHITE, picture="high" if bit else "low")
        prompt_ring(c, demo, rect, bool(action and action[0] == pin))
