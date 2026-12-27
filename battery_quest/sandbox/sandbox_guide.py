"""Read the current Logic board preview with the player, without editing the circuit."""

from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, MINT, RED, WHITE
from battery_quest.common.wiring import strip
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP, SUN, center
from battery_quest.island.island_circuit import is_vertical
from battery_quest.island.island_levels import Module
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_story import shark_pose, speech_frame
from battery_quest.sandbox import supply_guide


class Cue(NamedTuple):
    line: str
    picture: str = ""
    resistor: Module | None = None
    gap: int | None = None


def placement_tip(g, preview):
    """A green outline only confirms room for the part, never a working circuit."""
    if g.copy_notice:
        return Cue(g.copy_notice[1])
    if preview is None:
        if g.swap_targets():
            return Cue("Aim at rows A–J or point at a gold part to swap it.", "swap")
        return Cue("Aim at rows A–J. The long + and − rows are for wires.")
    if preview.bypass:
        return Cue("One strip joins both ends. The resistor has no effect.", "bypass", preview.part)
    if preview.blocker is not None and not preview.swap:
        return Cue("This spot is taken. Move to an open space.", "blocked")
    if g.c.keyboard_placement:
        action = "Press Enter"
    elif g.drag and pg.Vector2(g.drag).distance_squared_to(g.pointer) > g.drag_threshold_sq:
        action = "Release"
    else:
        action = "Click"
    if preview.swap:
        return Cue(f"{action} to swap parts. The wires stay in place.", "swap")
    if not preview.from_library and g.wires:
        return Cue(f"{action} to move the part. Wires stay in their holes.", "fits")
    if is_vertical(preview.slot) and preview.part.ohms:
        # The same resistor can straddle the trench at four different heights.
        gap = 5 - preview.holes[0][3]
        return Cue(f"The gap separates the ends. {action} to place it.", "fits", preview.part, gap)
    return Cue(f"This fits. {action} to place it. Esc cancels.", "fits")


def output_hint(g, end):
    """Follow a prospective conflict or the actual one marked by Run."""
    if g.mode == "play" and not g.circuit.bare_leds:
        if g.start and not g.alert and g.tips is None:
            trial = g.wiring_circuit
            if not trial.supply_caution(g.start) and not trial.supply_caution(end):
                return trial.crossed_outputs(g.start, end)
        elif g.alert and g.indication and (conflict := g.circuit.wired_output_conflict):
            if g.message == conflict.caution.message:
                return conflict


def instruction(g, preview, conflict=None):
    if g.indication:
        return Cue(g.indication[2])
    if g.moving is not None:
        return placement_tip(g, preview)
    if g.selected and not (g.alert or g.wire_marker):
        return Cue(g.selected_tip())
    if g.start:
        if conflict:
            return Cue(conflict.caution.message, "blocked")
        if g.moving_wire:
            return Cue("Pick a new hole for the gold end. The blue ring stays put.")
        if warning := g.wiring_circuit.supply_caution(g.start):
            return Cue(f"{warning.title}. Esc cancels this wire.", "blocked")
        return Cue("Choose a second pin or hole to finish the wire. Esc cancels.")
    if g.circuit.short:
        a, b = g.circuit.short_drivers
        names = {"+": "5 V", "-": "0 V"}
        return Cue(f"{names.get(a, a)} and {names.get(b, b)} are joined. Run the circuit to check.")
    if not (g.keys or g.wires):
        return Cue("Drag a part from the library onto the board.")
    i = board.part_at(g, g.pointer)
    if i is not None and (part := g.level.modules[i]).ohms:
        a, b = part.pins
        if strip(g.pins[a]) == strip(g.pins[b]):
            return Cue(f"{a} and {b} share a strip. What if the gap sat between them?", "bypass", part)
    if g.page:
        return Cue("Board 1 supplies power. Wires can carry it to other boards.", "supply")
    return Cue("Click two holes to add a wire. Point to a pin to see its voltage.", "supply")


def portrait(c, cue):
    """React once when the message changes. Leave all words visible from frame one."""
    story = (cue.line, cue.picture) if isinstance(cue, supply_guide.Guide) else cue
    motion = c.menu.motion(c, ("logic-guide", story), 1)
    age = c.animation_time - motion.start
    t = 0 if c.reduced_motion else c.animation_time
    talking = not c.reduced_motion and age < min(2.4, len(cue.line) / 32)
    voice = speech_frame(cue.line, int(age * 32), age) if talking else 0
    mood = "alert" if cue.picture in ("blocked", "bypass") else "explain"
    smile = cue.picture == "fits" and .08 <= age < .55 and not c.reduced_motion
    pose = shark_pose(t, 0, False, True, talking, mood=mood, voice=voice,
                      reaction="bulb" if smile else None)
    image = pg.transform.scale(pose, (95, 68))
    c.screen.blit(image, image.get_rect(center=(78, 111)))


def supply(c):
    """Show the two supplied rows on Board 1, even when another page is open."""
    c.box((142, 81, 185, 61), DEEP)
    center(c, "B1", (163, 111), 23, SUN)
    for y, positive, ink in ((96, True, "#ff8579"), (126, False, "#7ecaff")):
        c.box((194, y - 3, 64, 6), ink)
        pg.draw.circle(c.screen, ink, (198, y), 12)
        c.box((191, y - 2, 14, 4), DEEP)
        if positive:
            c.box((196, y - 7, 4, 14), DEEP)
        for x in (222, 239, 256):
            c.box((x - 6, y - 6, 12, 12), WHITE)
            c.box((x - 3, y - 3, 6, 6), DEEP)
        center(c, "5 V" if positive else "0 V", (293, y), 24, WHITE)


def resistor_strip(c, cue):
    """Match the five rows spanned by the part, including the real E–F break."""
    gap = cue.gap
    positions = range(91, 132, 10)
    if gap is None:
        c.box((151, 87, 13, 49), GOLD)
    else:
        positions = [91 + i * 8 + (8 if i >= gap else 0) for i in range(5)]
        for segment in (positions[:gap], positions[gap:]):
            c.box((151, segment[0] - 4, 13, segment[-1] - segment[0] + 9), MINT)
        pg.draw.lines(c.screen, MINT, False, ((202, 110), (210, 118), (226, 101)), 6)
    for y in positions:
        c.box((154, y - 3, 7, 6), DEEP)
    pg.draw.lines(c.screen, WHITE, False, ((157, 91), (182, 91), (182, 131), (157, 131)), 4)
    image = pixel_part(cue.resistor, vertical=True)
    c.screen.blit(image, image.get_rect(center=(182, 111)))


def symbol(c, cue):
    """Keep each placement outcome recognizable without color."""
    c.box((142, 83, 94 if cue.gap else 58, 57), DEEP)
    picture = cue.picture
    if cue.resistor:
        resistor_strip(c, cue)
    elif picture == "fits":
        pg.draw.lines(c.screen, MINT, False, ((152, 110), (165, 124), (190, 96)), 8)
    elif picture == "blocked":
        for left, right in ((95, 127), (127, 95)):
            pg.draw.line(c.screen, RED, (155, left), (187, right), 8)
    elif picture == "swap":
        for y, tip, direction in ((101, 191, -1), (121, 151, 1)):
            c.box((153, y - 3, 37, 6), GOLD)
            back = tip + 12 * direction
            pg.draw.polygon(c.screen, GOLD, ((tip, y), (back, y - 10), (back, y + 10)))


def draw(c, cue, *, narrow=False):
    portrait(c, cue)
    x = 142
    if isinstance(cue, supply_guide.Guide):
        supply_guide.draw_route(c, cue)
        x = 480
    elif cue.picture == "supply":
        supply(c)
        x = 342
    elif cue.picture:
        symbol(c, cue)
        x = 250 if cue.gap else 216
    right = 492 if narrow else 907
    board_text.show(c, (x, 81, right - x, 60), cue.line, WHITE, 28, rows=2)


def draw_output_conflict(c, conflict, checked, wire, probing):
    """Keep the output name visible while the player traces the conflict."""
    volts = {"+": "5 V", "-": "0 V"}
    for x, pin in zip((952, 1114), conflict, strict=True):
        c.box((x, 452, 136, 53), DEEP)
        label = volts.get(pin, pin)
        role = "Supply row" if pin in volts else "Signal out"
        center(c, label, (x + 68, 467), 25, SUN)
        center(c, role, (x + 68, 493), 21, WHITE)
    pg.draw.line(c.screen, RED, (1094, 472), (1108, 486), 4)
    pg.draw.line(c.screen, RED, (1094, 486), (1108, 472), 4)
    note = "Where should this wire go?"
    if checked:
        if wire:
            note = "Remove wire keeps the probes." if probing else "Choose an end to move."
        else:
            note = "Separate the marked contacts."
    board_text.show(c, (952, 511, 298, 28), note, WHITE, 24, centered=True)
