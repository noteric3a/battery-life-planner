"""Draw the Signal Deck PCB. Its animated traces follow the programmed bits."""

from math import sin

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.island.clock_art import control
from battery_quest.island.deck_trace import draw_pair, draw_trace
from battery_quest.island.gate_display import TRACE, capture_phase, moving_bit, storage_cell
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_pulse import clock_wave


PCB, TRACK, SILK = "#0e464b", "#26706d", "#bce4d7"
DARK, METAL = "#071b2c", "#9dafbb"
SWITCHES = tuple(pg.Rect(110, 242 + 111 * i, 188, 68) for i in range(2))
EDITS = tuple(pg.Rect(496, 232 + 63 * i, 102, 45) for i in range(4))
PAIRS = tuple(pg.Rect(386, edit.y - 2, 99, 49) for edit in EDITS)
WIDE_PAIRS = tuple(pg.Rect(389, edit.y - 2, 168, 49) for edit in EDITS)
UP = pg.Rect(102, 452, 51, 42)
DOWN = pg.Rect(263, 452, 51, 42)
CHECK = pg.Rect(102, 502, 212, 50)
COMPARE = pg.Rect(99, 502, 228, 50)
LOAD = pg.Rect(441, 502, 261, 50)
TICK = pg.Rect(939, 502, 218, 50)
SAMPLE = pg.Rect(815, 440, 260, 53)
SAMPLE_INK = "#d0b2ff"
CLEAR_CHECK_TIME = .28


def board_base(c):
    """Solder mask, copper tracks, mounting screws and chip leads."""
    c.box((75, 166, 1130, 412), PCB, MINT)
    c.box((78, 169, 1124, 406), PCB, TRACK)
    for side, dx in ((88, 1), (1192, -1)):
        for y in (180, 564):
            for r, color in ((9, DARK), (6, METAL)):
                c.box((side - r, y - r, r * 2, r * 2), color)
            c.box((side - 4, y - 1, 8, 2), SEA)
        for i in range(3):
            x, y = side + dx * (4 + i * 6), 305 + 14 * i
            pg.draw.lines(c.screen, TRACK, False, ((x, 215), (x, y), (x + 10 * dx, y + 10)), 2)
            c.box((x + dx * 10 - 3, y + 7, 7, 7), TRACK, PCB)
    for i in range(14):
        for x in (353, 765):
            y = 206 + i * 20
            c.box((x, y, 21, 10), METAL, DARK)
            c.box((x + 2, y + 2, 16, 2), WHITE)
    c.box((366, 185, 405, 302), DARK, EDGE)
    c.box((370, 189, 397, 294), DEEP, SEA)
    c.box((378, 197, 6, 6), METAL)


def trace(c, path, bit, age, duration=.48):
    pg.draw.lines(c.screen, DARK, False, path, 9)
    pg.draw.lines(c.screen, TRACE[bit], False, path, 4)
    if age is not None and 0 <= age < duration:
        moving_bit(c.screen, path, bit, age / duration, size=6)


def switch_panel(c, deck, actions, age):
    center(c, "Switches", (205, 206), 19, SILK, True)
    for i, rect in enumerate(SWITCHES):
        bit = deck.board.inputs >> (1 - i) & 1
        y = rect.centery
        trace(c, (rect.midright, (364, y)), bit, age)
        c.button(rect, "", actions[tuple(rect)], TILE)
        center(c, "AB"[i], (138, y), 22, WHITE, True)
        c.box((166, y - 19, 76, 38), DARK, EDGE)
        x = round(c.menu.slide(c, ("deck switch", i), 171 + 34 * bit))
        c.box((x, y - 15, 32, 30), GOLD if bit else METAL)
        c.box((x, y - 15, 32, 4), WHITE)
        for offset in (10, 15, 20):
            c.box((x + offset, y - 6, 2, 15), "#855031" if bit else EDGE)
        center(c, bit, (268, y), 22, TRACE[bit], True)
        caption = "ON" if bit else "OFF"
        if deck.stage == 3:
            caption = ("Ready", "Storm")[i] + "   " + caption
        center(c, caption, (205, y + 50), 21, SUN if bit else WHITE)
    if deck.pairs:
        for rect, picture in ((UP, "up"), (DOWN, "down")):
            c.game_button(rect, "", actions[tuple(rect)], picture=picture)
        center(c, f"Row {deck.board.inputs + 1}", (208, 472), 24, WHITE)
    if deck.editable:
        control(c, CHECK, "Check row", actions[tuple(CHECK)], "C", TILE if deck.board.dirty else MINT)
    elif tuple(COMPARE) in actions:
        label = "Live" if deck.pair_at is not None else "Compare"
        control(c, COMPARE, label, actions[tuple(COMPARE)], "V", GOLD)
    else:
        center(c, "0 off      1 on", (205, 527), 21, WHITE)


def result_mark(c, x, y, status, *, clearing=False, clear_age=None):
    c.box((x - 14, y - 14, 28, 28), DARK, EDGE)
    length = 8 if clearing else 0
    if not clearing and status is None and clear_age is not None and 0 <= clear_age < CLEAR_CHECK_TIME:
        length = round(8 * (1 - clear_age / CLEAR_CHECK_TIME))
    if length:
        for dx, dy in ((-1, -1), (1, 1)):
            left, top = x + dx * 12, y + dy * 12
            pg.draw.lines(c.screen, GOLD, False,
                          ((left, top - dy * length), (left, top), (left - dx * length, top)), 2)
    if status is None:
        c.box((x - 6, y - 1, 12, 3), FOAM)
    elif status:
        pg.draw.lines(c.screen, MINT, False, ((x - 9, y), (x - 3, y + 6), (x + 10, y - 7)), 4)
    else:
        for dy in (-7, 7):
            pg.draw.line(c.screen, RED, (x - 7, y - dy), (x + 7, y + dy), 4)


def lookup(c, deck, actions, load_age, sample_age):
    b = deck.board
    matched = b.matched(deck.target)
    clearing = b.checks_to_clear
    n = len(matched)
    headings = ((411, "A"), (459, "B"), (548, "Draft"), (645, "Chip"), (724, f"{n}/4"))
    if not deck.stage:
        headings = ((432, "A"), (514, "B"), (649, "Light"))
    for x, label in headings:
        center(c, label, (x, 207), 23, FOAM)
    # Follow a moving switch with one cursor. The highlighted row, numeric
    # readout and circuit always show the settled selection immediately.
    cursor = round(c.menu.slide(c, (deck, "reading"), EDITS[b.inputs].centery))
    pg.draw.polygon(c.screen, MINT, ((362, cursor - 10), (378, cursor), (362, cursor + 10)))
    for i, rect in enumerate(EDITS):
        y = rect.centery
        picked, active = i == b.inputs, b.active >> i & 1
        c.box((383, y - 27, 371, 55), "#195562" if picked else SEA, MINT if picked else SEA)
        pair = deck.pairs[i]
        c.game_button(pair, "", actions[tuple(pair)], MINT if picked else TILE)
        sampled = deck.mark_sample and deck.last_capture.row == i
        if sampled:
            # Keep the live row's green outline distinct, even when it shares this row.
            marker = pg.Rect(741, y - 10, 8, 20)
            c.box(marker, SAMPLE_INK, DARK)
            if sample_age is not None and 0 <= sample_age < .31:
                grow = round(5 + 8 * sample_age / .31)
                pg.draw.rect(c.screen, SAMPLE_INK, marker.inflate(4, 2 * grow), 2)
        for (x, _), bit in zip(headings, divmod(i, 2)):
            c.box((x - 18, y - 19, 36, 35), GOLD if bit else DARK, GOLD if bit else EDGE)
            center(c, bit, (x, y - 1), 20, INK if bit else WHITE, True)
            if sampled:
                c.box((x - 17, y + 20, 34, 4), SAMPLE_INK)
        if deck.stage:
            draft = b.draft >> i & 1
            if draft != active:
                pg.draw.rect(c.screen, GOLD, rect.inflate(6, 6), 2)
            c.button(rect, "", actions[tuple(rect)],
                     GOLD if draft else TILE, INK if draft else WHITE)
            center(c, f"[{i + 1}]", (rect.x + 26, y), 21, INK if draft else FOAM)
            center(c, draft, (rect.x + 72, y), 21, INK if draft else WHITE, True)
            if load_age is not None and load_age < .38 and deck.changed_rows & (1 << i):
                x = rect.right + round(29 * load_age / .38)
                c.box((x, y - 9, 5, 18), WHITE)
            center(c, active, (645, y), 22, TRACE[active], True)
            clear_age = load_age if deck.action == "load" and i in deck.cleared_checks else None
            result_mark(c, 724, y, i in matched if i in b.tested else None,
                        clearing=i in clearing, clear_age=clear_age)
        else:
            c.box((574, y - 2, 38, 4), SILK)
            pg.draw.polygon(c.screen, SILK, ((618, y), (607, y - 8), (607, y + 8)))
            center(c, "ON" if active else "OFF", (677, y), 19, SUN if active else FOAM, True)
    if deck.stage:
        label = "Load draft" if b.dirty else "Loaded"
        control(c, LOAD, label, actions[tuple(LOAD)], "L", GOLD if b.dirty else TILE)
    else:
        center(c, "Tap a pair to set A and B", (568, 527), 25, WHITE)


def lamp(c, y, bit, age):
    """Stepped glass lens, threaded collar and a brief burst when the signal rises."""
    x = 1116
    if bit:
        for step, color in ((45, "#34574b"), (39, "#70633b")):
            pg.draw.circle(c.screen, color, (x, y - 3), step)
        for dx, dy in ((0, -1), (1, 0), (-1, 0), (-1, -1), (1, -1)):
            reach = 39 + (round(10 * (1 - age / .5)) if age is not None and age < .5 else 0)
            r = round(reach * .74) if dx and dy else reach
            c.box((x + dx * r - 3, y + dy * r - 5, 7, 7), SUN)
    for top, width, height, color in (
        (-32, 16, 6, DARK), (-26, 23, 8, DARK), (-18, 29, 34, DARK),
        (-27, 12, 6, "#ffdf69" if bit else METAL), (-21, 18, 8, "#ffdf69" if bit else METAL),
        (-13, 24, 29, "#ff982c" if bit else EDGE), (-14, 17, 25, "#fff382" if bit else "#50839b"),
        (15, 34, 13, DARK), (19, 29, 5, "#d08a42" if bit else METAL), (28, 22, 6, DARK),
    ):
        c.box((x - width, y + top, width * 2, height), color)
    c.box((x - 12, y - 16, 9, 13), WHITE)
    c.box((x - 3, y - 21, 6, 6), WHITE)
    center(c, "1  ON" if bit else "0  OFF", (x, y + 53), 21, SUN if bit else WHITE)


def sample_note(c, deck, actions):
    """Read the last actual edge without changing the switches or copying another bit."""
    sample = deck.last_capture
    if sample is None:
        center(c, "Tick copies Now", (950, 450), 22, WHITE)
        center(c, "No sample yet", (950, 476), 20, FOAM)
        return
    a, b = divmod(sample.row, 2)
    c.button(SAMPLE, "", actions[tuple(SAMPLE)], "#493867" if deck.mark_sample else TILE)
    c.box((SAMPLE.x + 6, SAMPLE.y + 8, 5, 34), SAMPLE_INK)
    when = "Before Load" if deck.done and deck.sample_before_load else f"A{a} B{b} at Tick"
    center(c, f"{when}  ·  Q {sample.previous} to {sample.saved}", (949, 453), 19, WHITE)
    label = "Unmark row [V]" if deck.mark_sample else "Compare [V]"
    center(c, label, (949, 476), 21, SAMPLE_INK)


def outputs(c, deck, actions, age, tick_age):
    b = deck.board
    y = EDITS[b.inputs].centery
    # One result fans out to both Now and D. The lower pulse stops at the
    # cell input. Only the separate Tick animation can travel along Q.
    fork = (844, 331)
    travel = .22
    split = None if age is None else age - travel
    trace(c, ((755, y), (798, y), (798, 331), fork), b.live, age, travel)
    trace(c, (fork, (844, 254), (1077, 254)), b.live, split)
    c.box((838, 325, 13, 13), TRACE[b.live], DARK)
    pg.draw.line(c.screen, TRACE[b.live], fork, (844, 408), 4)
    center(c, "Now", (963, 213), 19, SUN, True)
    a, b_input = divmod(b.inputs, 2)
    center(c, f"From A{a} B{b_input}", (962, 288), 23, WHITE)
    center(c, "Saved", (963, 358), 19, SUN, True)
    center(c, f"D = {b.live}", (893, 385), 24, SUN if b.live else WHITE)
    center(c, f"Q = {b.q}", (1028, 385), 24, SUN if b.q else WHITE)
    storage_cell(c.screen, (961, 408), (844, 408), (1077, 408),
                 (b.live, b.q), capture_phase(tick_age), large=True)
    if split is not None and 0 <= split < .48:
        moving_bit(c.screen, (fork, (844, 408), (929, 408)), b.live, split / .48, size=6)
    lamp(c, 254, b.live, split if split is not None and split >= 0 else None)
    lamp(c, 408, b.q, tick_age)
    sample_note(c, deck, actions)


def milestones(c, phase):
    step = {"catch": 0, "clear": 1, "pulse": 2, "sample": 2, "won": 3}[phase]
    for i, label in enumerate(("Catch", "Clear", "Miss")):
        x = 378 + 145 * i
        if i < step:
            result_mark(c, x, 527, True)
        else:
            c.box((x - 14, 513, 28, 28), GOLD if i == step else DARK, EDGE)
            center(c, i + 1, (x, 527), 17, INK if i == step else WHITE, True)
        c.text(label, x + 24, 515, 20, SUN if i == step else WHITE)


def draw(game, deck, actions, focus):
    c = game.c

    def elapsed(start):
        return None if c.reduced_motion or start is None else game.time - start

    board_base(c)
    age = elapsed(deck.signal_at)
    switch_panel(c, deck, actions, age)
    if deck.trial is not None:
        if deck.pair_at is None:
            draw_trace(c, deck.trial.samples, elapsed(deck.last_sample))
        else:
            draw_pair(c, deck.trial, elapsed(deck.pair_at))
        milestones(c, deck.trial.phase)
    else:
        lookup(c, deck, actions, elapsed(deck.loaded_at), elapsed(deck.sample_at))
        outputs(c, deck, actions, age, elapsed(deck.tick_at))
    clock_wave(c.screen, (802, 512, 112, 30), elapsed(deck.tick_at))
    control(c, TICK, "Tick", actions[tuple(TICK)], "T", MINT)
    if focus is None:
        return
    if focus in ("switch", "edit"):
        # Highlight the whole set without choosing a switch or giving away an answer.
        for rect in SWITCHES if focus == "switch" else EDITS:
            pg.draw.rect(c.screen, SUN, rect.inflate(5, 5), 2)
        return
    if isinstance(focus, int):
        pg.draw.rect(c.screen, RED, EDITS[focus].inflate(6, 6), 3)
        return
    target = {"load": LOAD, "tick": TICK, "check": CHECK}[focus]
    x, y = target.midleft
    if not c.reduced_motion:
        x += round(2 * sin(game.time * 8))
    pg.draw.polygon(c.screen, SUN, ((x - 17, y - 8), (x - 17, y + 8), (x - 5, y)))
