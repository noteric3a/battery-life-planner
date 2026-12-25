"""A cutaway of the selected channel in the battery Sandbox's physical DIP packages."""

import textwrap
import webbrowser

import pygame as pg

from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, PANEL, WHITE, font
from battery_quest.common.logic import channels
from battery_quest.common.wiring import LOGIC, pin_end, pins


CHIP_BACK = pg.Rect(1097, 115, 158, 36)
SIGNAL = {"HIGH": MINT, "LOW": "#94d8ff", "?": GOLD, "OFF": MUTED}


def signals(nets, ref, output, inputs):
    """Use only the gate's own resolved output. A rail touching Y is not a gate drive."""
    states = {key: nets.logic_state(ref, key) for key in (*inputs, output)}
    if nets.root(pin_end(ref, output)) not in nets.logic_outputs and states[output] != "OFF":
        states[output] = "?"
    return states


def live_package(b, ref, art, turns, image):
    """Fit an active channel between the DIP labels. Never draw over the pins."""
    if ref not in b.nets.powered:
        return image
    gates = channels(pins(art))
    output = next(iter(gates))
    for end in (b.hover_end, b.pending):
        if end and end[:2] == ("pin", ref):
            output = next((out for out, group in gates.items() if end[2] in (*group, out)), output)
            break
    inputs = gates[output]
    states = signals(b.nets, ref, output, inputs)
    face = pg.Surface((122, 16))
    face.fill("#132032")
    clock = b.app.canvas.motion_time
    phase = (clock % 1.45) / 1.45 if clock is not None else -1
    for i, key in enumerate(inputs):
        y = 7 + (i * 2 - len(inputs) + 1) * 2
        ink = SIGNAL[states[key]]
        face.fill(ink, (1, y, 16, 2))
        if states[key] in ("LOW", "HIGH") and 0 <= phase < .45:
            face.fill(WHITE, (1 + round(phase * 28), y-1, 4, 4))
    face.fill("#48637a", (17, 1, 13, 14))
    digit = font(11).render(output[0], False, WHITE)
    face.blit(digit, digit.get_rect(center=(24, 8)))
    color = SIGNAL[states[output]]
    face.fill(color, (30, 7, 14, 2))
    if states[output] in ("LOW", "HIGH") and .5 <= phase < 1:
        face.fill(WHITE, (30 + round((phase - .5) * 20), 6, 4, 4))
    name = f"{art.upper()} {LOGIC[art]['gate']}"
    text = font(10 if font(11).size(name)[0] > 74 else 11).render(name, True, MINT)
    face.blit(text, text.get_rect(center=(84, 8)))
    sprite = image.copy()
    if turns:
        face = pg.transform.rotate(face, -90 * turns)
    sprite.blit(face, face.get_rect(center=(65 if turns else 75, 39)))
    return sprite


def trace(c, x, y, stop, state, phase):
    """Known input levels reach the gate before its driven output leaves it."""
    color = SIGNAL[state]
    c.box((x, y - 3, stop - x, 7), "#091726")
    if state in ("OFF", "?"):
        for dx in range(x, stop - 4, 10):
            c.box((dx, y - 1, 5, 3), color)
        return
    c.box((x, y - 1, stop - x, 3), color)
    for dx in (x + 4, stop - 5):
        c.box((dx - 3, y - 3, 7, 7), color)
    if not c.reduced_motion and 0 < phase < 1:
        px = x + 5 + round((stop - x - 10) * phase)
        c.box((px - 4, y - 5, 9, 11), color)
        c.box((px - 2, y - 3, 5, 7), WHITE)


def cutaway(c, gate, output, inputs, states):
    """Follow the signal path on one gate without moving any physical pin."""
    c.box((53, 350, 700, 136), "#161f30", "#65758d")
    c.box((61, 354, 685, 4), "#37485b")
    c.box((61, 478, 685, 4), "#0c1323")
    pg.draw.circle(c.screen, PANEL, (54, 418), 24)
    pg.draw.circle(c.screen, GOLD, (87, 461), 5)
    phase = (c.animation_time % 1.45) / 1.45
    for i, name in enumerate(inputs):
        y = 418 + 28 * i - 14 * (len(inputs) - 1)
        state = states[name]
        c.text(name, 103, y - 7, 14, WHITE, True)
        c.text(state, 148, y - 10, 15, SIGNAL[state])
        trace(c, 206, y, 336, state, phase * 2.2)
    state = states[output]
    trace(c, 474, 418, 599, state, (phase - .5) * 2.2)
    c.text(output, 615, 411, 14, WHITE, True)
    c.text(state, 658, 408, 15, SIGNAL[state])
    c.box((336, 365, 138, 106), "#091726", LINE)
    c.box((343, 372, 124, 92), INK, SIGNAL[state])
    for label, size, y, ink in ((f"Gate {output[0]}", 14, 394, MUTED), (gate, 18, 429, WHITE)):
        text = font(size, True).render(label, False, ink)
        c.screen.blit(text, text.get_rect(center=(405, y)))
    if state in ("HIGH", "LOW"):
        c.box((354, 451, 102, 4), WHITE if not c.reduced_motion and .45 < phase < .54 else SIGNAL[state])


def draw_chip(app, boxes, chosen):
    c, ref, nets = app.canvas, app.pin_ref, app.bench.nets
    profile = app.board[ref].profile
    art = profile.art
    operation = LOGIC[art]["gate"]
    contacts = pins(art)
    gates = channels(contacts)
    active = next((y for y, inputs in gates.items() if chosen.key in (*inputs, y)), next(iter(gates)))
    states = {p.key: nets.logic_state(ref, p.key) for p in contacts if p.role in ("vin", "ground", "reserved")}
    for output, inputs in gates.items():
        states.update(signals(nets, ref, output, inputs))
    c.text(f"{art.upper()}  /  {operation}", 24, 126, 20, WHITE, True)
    c.button(CHIP_BACK, "Sandbox", app.back, picture="back")
    c.box((24, 171, 758, 510), PANEL, LINE)
    c.text("DIP-14   ·   Top view", 47, 191, 16, MINT, True)
    c.text("Point at a pin or use the arrows to see its gate. Click to wire.", 48, 225, 16, MUTED)
    for number, pin in enumerate(contacts, 1):
        box = boxes[pin.key]
        x, y = box.centerx, box.y
        related = pin.key in (*gates[active], active)
        color = SIGNAL[states[pin.key]]
        leg_y = 486 if pin.pitch else 331
        c.box((x - 14, leg_y, 28, 19), color if related else "#899bad")
        if related:
            c.box((x - 4, leg_y, 8, 19), WHITE)
        name = "NC" if pin.role == "reserved" else pin.key
        c.button(box, f"{number}  {name}", lambda k=pin.key: app.pin_map.return_to_pin(app, k),
                 active=pin.key == chosen.key)
        if pin.role != "reserved":
            label = font(15).render(states[pin.key], True, color)
            c.screen.blit(label, label.get_rect(center=(x, y + 51)))
    cutaway(c, operation, active, gates[active], states)
    c.text("Pin 14 = VCC (2–6 V)      Pin 7 = GND      A–D = inputs      Y = output", 49, 602, 16)
    c.text("Tie unused inputs to a defined level. Leave NC pins open.", 49, 637, 15, MUTED)
    c.box((800, 171, 455, 510), PANEL, LINE)
    c.text("Gate states", 825, 191, 16, MINT, True)
    for index, (output, inputs) in enumerate(sorted(gates.items())):
        y = 240 + index * 41
        if output == active:
            c.box((811, y - 6, 432, 32), "#244462")
            cursor = round(c.menu.slide(c, "chip gate", y))
            c.box((810, cursor - 6, 4, 32), GOLD)
        c.text(f"Gate {output[0]}", 825, y, 15, WHITE if output == active else MUTED)
        for n, name in enumerate(inputs):
            c.text(states[name], 896 + 49 * n, y, 14, SIGNAL[states[name]])
        pg.draw.line(c.screen, GOLD, (1099, y + 9), (1113, y + 9), 2)
        pg.draw.polygon(c.screen, GOLD, [(1110, y + 4), (1117, y + 9), (1110, y + 14)])
        c.text(f"{output}   {states[output]}", 1130, y, 15, SIGNAL[states[output]])
    for i, line in enumerate(textwrap.wrap(profile.basis, 45)):
        c.text(line, 825, 497 + 21 * i, 15, WHITE)
    c.text("? means an input or output is unresolved.", 825, 575, 15, MUTED)
    c.button((825, 617, 180, 36), "Edit load", lambda: app.dialogs.edit(app, ref), picture="tools")
    datasheet = f"https://www.ti.com/lit/ds/symlink/sn{art}.pdf"
    c.button((1021, 617, 205, 36), "TI datasheet", lambda: webbrowser.open(datasheet), picture="book")
