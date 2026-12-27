"""Compare a powered Nano trainer with the player's circuit, pin for pin."""

from functools import partial

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island.clock_art import control
from battery_quest.island.gate_display import TRACE, gate_values, moving_bit
from battery_quest.island.guide_buttons import keycap
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, wrap
from battery_quest.island.island_levels import BOOT_CAMP
from battery_quest.island.island_monitor import nano_reading
from battery_quest.island.island_nano import NANO_NAMES
from battery_quest.island.island_parts import nano_image, nano_pad, ordered_lamps, pixel_part
from battery_quest.island.island_pinout import PRINT, RUBY
from battery_quest.island.island_sheet import flip_pin, has_board_view, nano_path, next_inputs, practice_setup, sheet_keys
from battery_quest.island.nano_pads import ROLES


def copy_button(top):
    return pg.Rect(326, top - 58, 210, 52)


def advance(top):
    return pg.Rect(546, top - 58, 166, 52)


def card(top, pin):
    """Match the physical left-to-right order D4, D3, D2 on the practice Nano."""
    height = min(104, 77 + (532 - top) // 4)
    return pg.Rect({"E": 108, "J": 310, "I": 512}[pin], top + 9, 190, height)


def draw(game, top, result_top, values, program):
    c, module = game.c, game.sheet_module
    mounted = has_board_view(game, module)
    keys = sheet_keys(module)
    center(c, "Practice", (206, top - 32), 23, RUBY, True)
    setup = practice_setup(game, module) if mounted else None
    if setup and setup[0] != game.pin_setting:
        control(c, copy_button(top), "Copy board", game.copy_nano, "B", MINT, 24)
    else:
        center(c, "Same inputs" if setup else "Separate copy", copy_button(top).center, 24, PRINT)
    control(c, advance(top), "Next input", partial(next_inputs, game, module, len(keys)), size=24)

    c.box((98, top, 614, 746 - top), DEEP, EDGE)
    for key, (pin, mask) in keys.items():
        input_card(game, card(top, pin), key, pin, mask, values[pin])
    out = card(top, "E")
    c.box(out, SEA, EDGE)
    center(c, "E / D4", (out.centerx, out.y + out.h // 4), 23, WHITE, True)
    center(c, f"Out   {values['E']}", (out.centerx, out.y + out.h * 7 // 10), 31, TRACE[values["E"]])
    if "J" not in values:
        mid = card(top, "J")
        title = program or "Copy"
        center(c, title, (mid.centerx, mid.y + mid.h // 4), 28, SUN)
        rule = {"Invert": "Flip 0 and 1", "Always on": "Always 1"}.get(title, "E follows I")
        center(c, rule, (mid.centerx, mid.y + mid.h * 7 // 10), 24, WHITE)
    diagram(game, top, values)
    if mounted:
        board_panel(game, result_top)
    else:
        pin_key(game, result_top, program)


def input_card(game, rect, key, pin, mask, bit):
    c = game.c
    c.game_button(rect, "", partial(flip_pin, game, game.sheet_module, mask), TILE)
    pressed = c.press_point and rect.collidepoint(c.press_point)
    y = rect.y + rect.h // 4 + board_buttons.face_depth(c.press_age if pressed else None)
    cap = keycap(key)
    c.screen.blit(cap, cap.get_rect(midleft=(rect.x + 12, y + 2)))
    center(c, f"{pin} / {NANO_NAMES[pin]}", (rect.x + 112, y + 2), 21, WHITE, True)
    y += rect.h * 9 // 20
    center(c, ROLES[pin], (rect.x + 50, y), 24, WHITE)
    track = pg.Rect(rect.x + 96, y - 17, 80, 34)
    pg.draw.rect(c.screen, DEEP, track, border_radius=8)
    x = track.x + 18 + round(c.menu.slide(c, ("nano switch", game.sheet_module, pin), bit * 44))
    pg.draw.rect(c.screen, TRACE[bit], (x - 15, y - 14, 30, 28), border_radius=4)
    center(c, bit, (x, y), 20, INK, True)


def diagram(game, top, values):
    c = game.c
    row = card(top, "E").bottom
    gap = 22 if row > 600 else 34
    h = min(158, 731 - row - gap)
    board = pg.Rect(0, row + gap, round(h * 2.5), h)
    board.centerx = 316
    c.screen.blit(nano_image(board.size, True), board)
    for pin, bit in values.items():
        pad = nano_pad(board, pin)
        rect = card(top, pin)
        # The center path stays vertical, between the two outside elbows.
        x = pad[0] if pin == "J" else rect.centerx
        y = row + gap // 2
        path = ((x, row), pad) if pin == "J" else ((x, row), (x, y), (pad[0], y), pad)
        if pin == "E":
            path = path[::-1]
        pg.draw.lines(c.screen, TRACE[bit], False, path, 4)
        # Direction stays legible when the moving bits are turned off.
        if pin == "J":
            arrow = ((x - 7, y - 4), (x + 7, y - 4), (x, y + 7))
        else:
            mid = (x + pad[0]) // 2
            arrow = ((mid + 5, y - 7), (mid + 5, y + 7), (mid - 7, y))
        pg.draw.polygon(c.screen, TRACE[bit], arrow)
        pg.draw.circle(c.screen, DEEP, pad, 7)
        pg.draw.circle(c.screen, TRACE[bit], pad, 5)
        if not c.reduced_motion:
            phase = (game.now - game.pin_started) % 2.2 - (1 if pin == "E" else 0)
            if 0 <= phase < .9:
                moving_bit(c.screen, path, bit, phase / .9, inset=5, stop=5, size=7)
    # The + lead runs outside the ground lead so the two never cross.
    line = board.centery - 30
    status = "J blocks" if values.get("J") else "I passes" if "J" in values else "Power"
    center(c, status, (619, line), 25, GOLD if values.get("J") else MINT)
    for i, (pin, label, color) in enumerate((("G", "G   0 V", "#94d7ff"), ("V", "V  +5 V", "#ff9e92"))):
        pad = nano_pad(board, pin)
        y = line + 34 + 33 * i
        x, bottom = 526 + 12 * i, board.bottom - 2 + 10 * i
        path = (pad, (pad[0], bottom), (x, bottom), (x, y), (555, y))
        pg.draw.lines(c.screen, color, False, path, 3)
        pg.draw.circle(c.screen, DEEP, pad, 7)
        pg.draw.circle(c.screen, color, pad, 5)
        pg.draw.circle(c.screen, color, (555, y), 5)
        center(c, label, (624, y), 25, color)


def pin_key(game, top, program):
    c = game.c
    c.box((742, top, 440, 746 - top), SEA, EDGE)
    center(c, "Nano pin key", (962, top + 25), 23, SUN, True)
    for i, pin in enumerate(game.sheet_module.pins):
        y = top + 59 + i * min(45, (650 - top - 59) // 4)
        center(c, NANO_NAMES[pin], (817, y), 22, FOAM, True)
        center(c, pin, (923, y), 22, WHITE, True)
        c.text(ROLES[pin], 996, y - 14, 23, WHITE)
    note = "J = 1 blocks I. At J = 0, E follows I." if "J" in game.sheet_module.pins else "E copies the signal at I."
    if program:
        source = "Lesson" if game.sheet_return == "lesson" else "Loaded"
        note = f"{source} program   {program}"
    elif game.sheet_return == "lesson" and game.number == BOOT_CAMP and not game.example.powered:
        note = "Practice has power. Your lesson still needs both power leads."
    wrap(c, note, (760, 681, 406, 59), 23, SUN, 2, dialogue=True)


def board_panel(game, top):
    """Only this panel uses the live circuit. E need not be the lamp's driver."""
    c, module, row = game.c, game.sheet_module, game.live
    circuit = game.circuit
    values, supply = gate_values(game, module)
    labels = game.level.outputs
    actual = row.actual if row and not circuit.short else "?" * len(labels)
    index = int("".join(str(game.bits[p]) for p in game.level.inputs.split()), 2)
    target = game.level.table[index]
    note = nano_path(game, module, values, supply)
    c.box((742, top, 440, 746 - top), DEEP, EDGE)
    c.text(f"Board B{game.pins['V'][1] + 1}", 758, top + 12, 22, SUN, True)
    passed = sum(r.passed for r in circuit.rows)
    total = len(game.level.table)
    message = "Conflict" if circuit.short else f"{passed}/{total} rows match"
    center(c, message, (1074, top + 23), 21, MINT if not circuit.short and passed == total else GOLD)
    for i, pin in enumerate(module.pins):
        x = 742 + round(440 * (i + .5) / len(module.pins))
        text, ink = ("?", GOLD) if circuit.short else nano_reading(game, module, pin)
        c.box((x - 42, top + 47, 84, 65), SEA)
        center(c, pin, (x, top + 63), 22, WHITE, True)
        center(c, text, (x, top + 94), 20, ink)
    if total <= 4:
        lamp = ordered_lamps(game.level)[0]
        for x, label, bit in ((856, "Your lamp", actual), (1068, "Target", target)):
            center(c, label, (x, top + 132), 22, FOAM)
            if bit in "01":
                art = pixel_part(lamp, (bit == "1",), 4)
                c.screen.blit(art, art.get_rect(center=(x, top + 183)))
            else:
                center(c, bit, (x, top + 183), 32, GOLD, True)
            state = {"0": "0   OFF", "1": "1   ON", "?": "Unknown", "!": "Check resistor"}[bit]
            center(c, f"{labels[0]}   {state}", (x, top + 232), 22, WHITE if bit in "01" else GOLD)
        y = top + 254
    else:
        for i, (pin, bit, goal) in enumerate(zip(labels, actual, target, strict=True)):
            x = 742 + round(440 * (i + .5) / len(labels))
            center(c, f"{pin} = {bit}", (x, top + 143), 23, MINT if bit == goal else GOLD)
        if row and not circuit.short and not row.passed:
            pin, bit, goal = row.first_difference(labels)
            if bit in "01":
                note = f"{pin} needs {goal}. " + note
        y = top + 173
    wrap(c, note, (756, y, 412, 738 - y), 22, WHITE, 2, dialogue=True)
