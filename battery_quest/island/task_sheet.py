"""Large campaign Tasks drawer. Keep input and scoring in the native board editor."""

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import six_seven, task_meter
from battery_quest.island.aurora_levels import PAIR_GOALS
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SUN, center
from battery_quest.island.island_check import task_list, task_rect
from battery_quest.island.island_hint import EXPLAIN, HELP_BUTTON, REVIEW
from battery_quest.island.island_meter import difference, sample, volts
from battery_quest.island.island_parts import mounted_fixture, ordered_lamps
from battery_quest.island.island_route import difficulty, is_lab
from battery_quest.island.island_table import TABLE_BUTTON
from battery_quest.island.island_trials import input_action, tick_trace_label
from battery_quest.island.island_troubleshooting import review_button
from battery_quest.island.pier_instruments import station_preview


WIDTH = 1188
PAPER = "#fff8df"


def bounds(g, board):
    height = 278 if g.trials or len(g.probes) > 1 else 204
    return pg.Rect(board.centerx - WIDTH // 2, board.top, WIDTH, height)


def face(g, native, rect, index, done, *, enabled):
    """Use a moving arrow for the next check and a tick for completed work."""
    c = g.c
    x, y = rect.left + 23, rect.centery
    if index == done and enabled:
        hot = native.collidepoint(g.pointer)
        board_buttons.draw(c, rect, "", hot=hot)
        pg.draw.rect(c.screen, SUN, rect.inflate(-4, -4), 2)
        slide = c.menu.slide(c, ("task sheet", index), int(hot))
        x += round(6 * slide)
        for j, h in enumerate((24, 18, 12, 6)):
            c.box((x - 10 + 5 * j, y - h // 2, 5, h), GOLD)
        if 0 < slide < 1:
            c.box((rect.left + 6 + round((rect.w - 36) * slide), rect.top + 2, 24, 3), WHITE)
        return WHITE
    c.box(rect, DEEP, EDGE)
    cell = pg.Rect(x - 13, y - 13, 26, 26)
    if index < done:
        board_buttons.step(c.screen, cell, MINT, 3)
        pg.draw.lines(c.screen, INK, False, ((x - 8, y), (x - 2, y + 6), (x + 8, y - 6)), 4)
        return MINT
    pg.draw.rect(c.screen, EDGE, cell, 3)
    return FOAM


def fixture(c, lamp, at, lit, selector=None, width=78):
    art = mounted_fixture(lamp, (lit, 0, selector), (width, 2 * width // 3))
    c.screen.blit(art, art.get_rect(center=at))


def wave(c, right, y, phase, *, current):
    """Highlight the requested sample time on one cycle, without giving away volts."""
    def point(t):
        return right - 154 + round(36 * t), y - round(16 * volts((0, 1), t))

    c.box((right - 162, y - 26, 162, 52), DEEP, EDGE)
    c.box((right - 154, y - 1, 144, 2), EDGE)
    pg.draw.lines(c.screen, FOAM, False, [point(j / 10) for j in range(41)], 4)
    pg.draw.circle(c.screen, INK, point(phase), 10)
    pg.draw.circle(c.screen, GOLD if current else FOAM, point(phase), 7)


def step_art(g, i, box, label):
    """Show the task's requested observation, never a guessed live measurement."""
    c, right, y = g.c, box.right - 14, box.centery
    if not g.trials:
        if g.probes[i].phase is not None:
            active = g.tips is None and g.meter_keys_available and g.has_task_help and i == g.measured + 1
            wave(c, right, y, g.probes[i].phase, current=active)
            if g.has_task_help and i <= g.measured:
                held = sample(difference(g.lab_leads[i]), g.now, g.probes[i])
                label = ("High" if i == 1 else "Low") + f"   ·   {held:.2f} V"
            return label, right - 176
        image = station_preview(g.number)
        c.screen.blit(image, image.get_rect(midright=(right, y)))
        return label, right - image.get_width() - 18
    pattern = g.trials[i - 1][0]
    if g.number == 43 or g.number in PAIR_GOALS:
        # The pair in each of these task labels is the goal *after* Tick.
        label, pair = label.rsplit(" ", 1)
        for j, bit in enumerate(pair):
            cell = pg.Rect(right - 76 + 40 * j, y - 19, 36, 38)
            c.box(cell, SUN if bit == "1" else DEEP, EDGE)
            center(c, bit, cell.center, 22, INK if bit == "1" else WHITE, True)
        return label, right - 86
    if "Q0" in g.bits:
        # Recovery steps and wildcard memory patterns do not promise a specific bit.
        pg.draw.lines(c.screen, "#d7baff", False, ((right - 48, y + 12), (right - 31, y + 12),
                                                  (right - 31, y - 12), (right - 5, y - 12)), 5)
        return label, right - 60
    lamps = ordered_lamps(g.level)
    # Both legal one-crate choices and all equivalent vote choices have the same goal.
    goal = g.level.table[int(pattern, 2)] if g.level.table else ()
    selector = int(pattern[2]) if g.number == 14 else None
    width = 66 if len(lamps) == 2 and box.w < 480 else 78
    for lamp in reversed(lamps):
        lit = pattern == "0" if g.number == 3 else goal[g.level.outputs.index(lamp.pins[0])] == "1"
        fixture(c, lamp, (right - width // 2, y), lit, selector, width)
        right -= width + 4
    return label, right - 6


def action(g, native, rect, label, fill=TILE):
    """A larger face for an existing action. Do not create a second click target."""
    board_buttons.draw(g.c, rect, "", fill, hot=native.collidepoint(g.pointer))
    ink = WHITE if fill == TILE else INK
    board_text.show(g.c, rect.inflate(-18, -6), label, ink, 23, centered=True)
    return native, rect


def help_label(g):
    if g.has_task_help:
        return ("Reading help" if len(g.probes) > 1 and not g.ready else "Task help") + "   ·   Free", TILE
    if g.hints < 2:
        return "Get a hint   ·   Costs 1 star", GOLD
    if g.level.networks and not is_lab(g.number):
        return "View schematic", TILE
    return "Review wiring   ·   Free", TILE


def dock_status(g, done, total, status):
    """Point to controls that are visible while the instruments are folded away."""
    if not done or g.clock_pause_reason or g.moving_tip is not None:
        return status
    if done == total:
        return f"All checked. Go back and choose {g.check_caption}."
    if g.can_record:
        return "Select the gold arrow to check this step."
    if g.trial and (action := input_action(g.bits, g.trial[0])):
        pin, step = action
        if pin == "Tick":
            inputs = "D1 and D0" if "Q1" in g.bits else "D0"
            return f"Select the gold arrow to Tick and store {inputs}."
        return f"Go back to the board. {step}."
    return status


def draw(g, box, *, docked=False):
    """Lay out controls in the order of the actual checks, with advice underneath."""
    c, x, y = g.c, box.x + 14, box.y
    labels, done = task_list(g)
    goal_control = g.task_goal_control
    count = len(labels) - 1
    width = box.width - 28
    right = x + width
    buttons = [r for r, _ in c.targets]
    center(c, "TASKS", (x + 62, y + 24), 21, MINT, True)
    center(c, f"{done} / {len(labels)}", (x + 181, y + 24), 27, WHITE)
    end = right
    if EXPLAIN in buttons:
        end -= 284
        rect = pg.Rect(end, y + 5, 284, 40)
        review_button(g, rect, hot=EXPLAIN.collidepoint(g.pointer))
        yield EXPLAIN, rect
    elif g.trace_tick_button in buttons:
        end -= 284
        caption = tick_trace_label(g.circuit)
        yield action(g, g.trace_tick_button, pg.Rect(end, y + 5, 284, 40), caption + "   ·   Free", MINT)

    status = g.task_status
    if g.task_line and status.startswith(g.task_line):
        keys = status[len(g.task_line):].strip(" ·")
        status = f"Choose {keys}" if keys else "Tick paused" if g.clock_pause_reason else "Follow the guide below"
    if docked:
        status = dock_status(g, done, len(labels), status)
    if "M" in g.pins:
        task_meter.draw(g, pg.Rect(x + 250, y + 4, end - x - 262, 41), status)
    else:
        board_text.show(c, (x + 250, y + 5, end - x - 262, 38), status, SUN, 26)
    for i, text in enumerate(labels):
        native = task_rect(i, len(labels))
        if not i:
            rect = pg.Rect(x, y + 51, width, 61 if count else box.h - 143)
        else:
            pitch = (width + 12) // count
            rect = pg.Rect(x + (i - 1) * pitch, y + 121, pitch - 12, 65)
        compare_goal = not i and goal_control is not None
        active = 0 if compare_goal else done
        color = face(g, native, rect, i, active, enabled=native in buttons)
        if i == active and native in buttons:
            yield native, rect
        left, end = rect.x + 45, rect.right - 13
        if i:
            text, end = step_art(g, i, rect, text)
        else:
            label = goal_control[0] if compare_goal else "Goal"
            shift = 184 if compare_goal else 104
            center(c, label, (left + shift // 2 - 5, rect.centery), 20, SUN, True)
            left += shift
            if not count and not g.level.table:
                for lamp in reversed(ordered_lamps(g.level)):
                    fixture(c, lamp, (end - 39, rect.centery), True)
                    end -= 84
        board_text.show(c, (left, rect.top + 5, end - left, rect.h - 10), text,
                        color, 30 if rect.h > 70 else 26, rows=2)

    # The speaker and message share one line of sight with the task controls.
    bottom = box.bottom - 10
    if g.number in PAIR_GOALS and g.has_task_help:
        pair = f"{int(g.is_lit('L1'))}{int(g.is_lit('L0'))}"
        six_seven.signal(c, x + 57, bottom - 5, 68, pair)
    else:
        g.portrait(x + 57, bottom - 5, height=60)
    speech = pg.Rect(x + 124, bottom - 78, width - 466, 78)
    pg.draw.polygon(c.screen, PAPER, [(speech.x - 14, speech.centery), (speech.x, speech.centery - 11),
                                     (speech.x, speech.centery + 11)])
    board_buttons.step(c.screen, speech, PAPER, 5)
    area = speech.inflate(-24, -8)
    if g.hints:
        for i, native in enumerate(REVIEW):
            left = speech.right - 54 if i else speech.x + 6
            yield action(g, native, pg.Rect(left, speech.top + 10, 48, 54), ">" if i else "<")
        area.inflate_ip(-106, 0)
    line = g.task_line
    if g.shown_hint:
        line = f"Tip {g.shown_hint}  {g.hint_page + 1}/{len(g.hint_pages)}   ·   {line}"
    elif (len(g.probes) > 1 and g.tips is None and g.has_task_help and not g.ready
          and line == g.meter_instruction().text):
        if not g.meter_keys_available:
            line = "Close Tasks and finish your move. The meter will wait for you."
        elif g.number == 23:
            # Up and Down navigate this menu. Only the gold sample records the next reading.
            if not g.measured:
                line = "Watch W and the meter M. Tap the gold dot to hold the crest, the highest point."
            else:
                line = "Will M drop as far as W? Tap the gold dot to hold the trough, the lowest point."
    board_text.show(c, area, line, INK, 27, rows=3)

    if TABLE_BUTTON in buttons:
        label = "Testbench" if difficulty(g.number) else "Truth table   /   Live test"
        yield action(g, TABLE_BUTTON, pg.Rect(right - 326, bottom - 78, 326, 37), label)
    if HELP_BUTTON in buttons:
        height = 37 if TABLE_BUTTON in buttons else 54
        rect = pg.Rect(right - 326, bottom - height, 326, height)
        if TABLE_BUTTON not in buttons:
            rect.centery = speech.centery
        yield action(g, HELP_BUTTON, rect, *help_label(g))
