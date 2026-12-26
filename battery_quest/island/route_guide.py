"""Guide a player from two inputs to one live lamp in Choose a route."""

from math import pi, sin

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.common.contact_motion import along, arc_lengths
from battery_quest.island import guide_reaction, island_elephant
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center


def selected(demo):
    return "B" if demo.bits["C"] else "A"


def prompt(demo):
    """Ask about the current experiment without prescribing breadboard wiring."""
    if not demo.powered:
        return "EN is open. The lamp has no reading (?). Use Enable [E] to get the signal back."
    choice = selected(demo)
    other = "A" if choice == "B" else "B"
    if demo.step == demo.last_step:
        return f"C picks {choice}. Can you change {other} without changing the lamp?"
    action = demo.next_input
    if action:
        pin, instruction = action
        if pin == "C":
            return f"{instruction}. Watch which input reaches the lamp."
        if demo.step == 1 and demo.bits["A"] == demo.bits["B"]:
            return f"{instruction}. Use different input values so you can see C change the lamp."
        if pin == choice:
            return f"{instruction}. C picks {choice}. What will the lamp show?"
        if demo.step == 3:
            return f"{instruction}. C still picks {choice}. Will the lamp change?"
        return f"{instruction} to get ready. The lamp still follows {choice}."
    value = demo.result["L"]
    if demo.step == 3:
        return f"A is off. The lamp still shows {value} because C picks B. Choose Next."
    return f"C picks {choice}. The lamp shows {value}, just like {choice}. Choose Next."


def changed(c, demo, key, value):
    """Play a single visual response to a newly painted input value."""
    slide = c.menu.motion(c, (demo, "route guide", key), value, .44)
    if slide.origin == slide.target:
        return 1.0
    return min(1.0, (c.animation_time - slide.start) / slide.duration)


def lamp_ink(value):
    return GOLD if value is None else MINT if value else FOAM


def draw(c, demo, *, large=False):
    """Show the chosen path independently of its bit, and the actual lamp reading."""
    choice, value = selected(demo), demo.result["L"]
    other = "A" if choice == "B" else "B"
    color = lamp_ink(value)
    light = "?" if value is None else str(value)
    ages = {pin: changed(c, demo, pin, bit) for pin, bit in demo.bits.items()}
    enabled = changed(c, demo, "EN", int(demo.powered))
    traveling = min(ages["C"], ages[choice], enabled)
    reaction = min(traveling, ages[other])
    if large:
        # Leave the zoom diagram, shortcut rail, and navigation at their normal positions.
        c.box((478, 724, 394, 44), SEA, EDGE)
        center(c, f"C = {demo.bits['C']} picks {choice}", (572, 746), 20, GOLD)
        c.box((665, 733, 2, 26), EDGE)
        center(c, f"Lamp {light}", (728, 738 if value is None else 746), 20, color)
        if value is None:
            center(c, "EN open", (728, 757), 15, WHITE)
        if reaction < 1:
            pg.draw.rect(c.screen, color, (478, 724, 394, 44), 2)
        pose = island_elephant.POINT if reaction < 1 else island_elephant.IDLE
        image = island_elephant.sprite(pose, 58)
        c.screen.blit(image, image.get_rect(midbottom=(825, 767)))
        return

    pose = island_elephant.POINT if reaction < 1 or (c.reduced_motion and demo.powered) else island_elephant.IDLE
    lift = round(6 * sin(pi * reaction))
    pg.draw.ellipse(c.screen, DEEP, (285, 361, 98, 12))
    image = island_elephant.sprite(pose, 150)
    c.screen.blit(image, image.get_rect(midbottom=(334, 369 - lift)))
    if reaction < 1:
        mark = "!" if value is None else "?" if ages[other] < traveling else "bulb"
        image = guide_reaction.thought(mark)
        c.screen.blit(image, image.get_rect(center=(445, 271 - lift)))

    c.box((142, 391, 385, 189), DEEP, EDGE)
    heading = f"C = {demo.bits['C']} picks {choice}"
    center(c, heading, (334, 412), 20, GOLD, True)
    c.box((387, 441, 121, 88), SEA, color)
    center(c, "LAMP", (447, 454), 14, FOAM, True)
    center(c, light, (447, 481), 28, color, True)
    label = "EN open" if value is None else "Lit" if value else "Dark"
    center(c, label, (447, 513), 18, WHITE)
    for pin, y in (("A", 459), ("B", 511)):
        picked = pin == choice
        accent = GOLD if picked else FOAM
        c.box((160, y - 19, 94, 38), SEA, accent)
        center(c, f"{pin} = {demo.bits[pin]}", (207, y), 18, accent)
        pg.draw.line(c.screen, accent if picked else EDGE, (255, y), (311, y), 4)
        if ages[pin] < 1:
            inset = round(9 + 21 * ages[pin])
            c.box((160 + inset, y + 17, 94 - 2 * inset, 4), WHITE)
        if picked:
            points = ((255, y), (345, y), (345, 485), (386, 485))
            if demo.powered:
                pg.draw.lines(c.screen, GOLD, False, points, 4)
                if traveling < 1:
                    lengths = arc_lengths(points)
                    _, (x, ty) = along(points, lengths, lengths[-1] * traveling)
                    c.box((x - 4, ty - 4, 8, 8), WHITE)
            else:
                c.box((308, y - 4, 8, 8), GOLD)
                pg.draw.lines(c.screen, FOAM, False, ((357, 476), (367, 485), (386, 485)), 3)
        else:
            c.box((307, y - 4, 8, 8), EDGE)
    center(c, "C = 0 picks A   /   C = 1 picks B", (334, 554), 18, FOAM)
