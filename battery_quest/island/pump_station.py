"""A separately powered pump with a light-sensitive command input."""

from functools import cache

import pygame as pg

from battery_quest.common.console import GOLD, MINT, RED, WHITE
from battery_quest.island.island_art import DEEP, FOAM, center


def pump_status(command, dry):
    """Read the protected LED path. An unsafe or unknown signal cannot drive the motor."""
    if command == "1":
        return "Dry run" if dry else "Pumping"
    return {"0": "Stopped", "!": "Check wiring"}.get(command, "No signal")


@cache
def pump_scene(request, dry, status, phase):
    """Show the request, reservoir level, pump and planter in reading order."""
    scene = pg.Surface((146, 28))
    scene.fill(DEEP)
    outline = "#8eb3bd"
    water, spray = "#488ec1", "#8be7ed"
    flow = status == "Pumping"
    turning = flow or status == "Dry run"

    # A asks for water. The raised droplet gives it a cue independent of color.
    pg.draw.rect(scene, "#965345", (14, 12, 13, 5))
    pg.draw.lines(scene, "#84c68b", False, [(15, 5), (20, 9), (20, 12), (20, 9), (25, 5)], 2)
    if request:
        pg.draw.polygon(scene, spray, [(32, 4), (35, 9), (34, 11), (30, 11), (29, 9)])

    # The float remains low during a dry run, even if the motor is turning.
    level = 14 if dry else 8
    if not dry:
        pg.draw.rect(scene, water, (57, level, 19, 16 - level))
    pg.draw.lines(scene, outline, False, [(55, 5), (55, 17), (77, 17), (77, 5)], 2)
    pg.draw.line(scene, outline, (60, 4), (60, level))
    pg.draw.rect(scene, "#ffe096", (58, level - 1, 6, 3))

    # The pipe and impeller depict motor motion separately from water flow.
    route = ((77, 14), (91, 14), (91, 11), (109, 11), (118, 6), (134, 6), (134, 9))
    pg.draw.lines(scene, outline, False, route, 3)
    pg.draw.lines(scene, spray if flow else DEEP, False, route)
    pg.draw.circle(scene, outline, (100, 11), 7)
    pg.draw.circle(scene, "#27635f" if turning else DEEP, (100, 11), 6)
    blade = ((4, 0), (3, 3), (0, 4), (-3, 3))[phase]
    dx, dy = blade
    tint = spray if flow else "#ffe096" if turning else outline
    pg.draw.line(scene, tint, (100 - dx, 11 - dy), (100 + dx, 11 + dy), 2)
    pg.draw.line(scene, tint, (100 + dy, 11 - dx), (100 - dy, 11 + dx), 2)
    pg.draw.line(scene, "#ae7456", (120, 17), (141, 17), 2)
    for x in (123, 130, 137):
        pg.draw.lines(scene, "#84c68b", False, [(x - 2, 12), (x, 14), (x, 17), (x, 14), (x + 2, 12)])
    if flow:
        scene.set_at((134, 10 + phase), spray)
    elif status == "Dry run":
        pg.draw.line(scene, "#ffad93", (117, 11), (117, 14), 2)
        scene.set_at((117, 16), "#ffad93")
    return pg.transform.scale_by(scene, 2)


def draw_pump(g, area, *, compact=False):
    """Use live observations, including wrong wiring, and preserve the static water level."""
    command = "!" if g.circuit.short else g.live.actual if g.live else "?"
    request, dry = g.bits["A"], g.bits["B"]
    status = pump_status(command, dry)
    phase = 0
    if status in ("Pumping", "Dry run") and not g.c.reduced_motion:
        phase = int(g.now * 9) % 4
    c = g.c
    art = pump_scene(request, dry, status, phase)
    if compact:
        c.box(area, DEEP)
        motor = pg.transform.scale(art.subsurface((180, 8, 104, 28)), (68, 19))
        c.screen.blit(motor, (area.x + 143, area.y + 3))
        left, tank, right, y = 35, 102, 253, area.centery
    else:
        c.screen.blit(art, area)
        left, tank, right, y = 45, 135, 240, area.bottom - 11
    for x, label in ((left, "A Ask" if request else "A Idle"), (tank, "B Dry" if dry else "B Full")):
        center(c, label, (area.x + x, y), 19, WHITE)
    color = MINT if status == "Pumping" else RED if command == "!" or status == "Dry run" else GOLD
    caption = "Fault" if compact and command == "!" else status
    center(c, caption, (area.x + right, y), 19, color if command != "0" else FOAM)
