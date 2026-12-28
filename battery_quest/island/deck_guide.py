"""The FPGA practice bench's small, pixel-art lab assistant."""

from functools import lru_cache
from math import pi, sin

import pygame as pg

from battery_quest.island.island_art import SEA, SUN, center, wrap


INK = "#10162c"
STEEL = "#3b5270"
EDGE = "#7798aa"
TEAL = "#428d91"
MINT = "#92e3d2"
GLASS = "#183653"
SHINE = "#daf6ef"
PURPLE = "#9f81c5"
GOLD = "#ffc36b"
BRASS = "#a56546"
PEACH = "#ffab8d"


def _arm(image, side, dy, mood, frame, pointing):
    """An articulated sleeve and glove, with one extended finger for a cue."""
    x = 28
    y = 29 + dy
    raised = mood == "cheer" or mood in ("hello", "skipper") and side == 1
    if pointing:
        elbow, wrist = (x + 19 * side, y - 3), (x + 20 * side, y - 6)
    elif mood == "pair":
        elbow, wrist = (x + 21 * side, y - 7), (x + 21 * side, y - 19)
    elif raised:
        sway = 0 if frame < 0 else (0, 1, 2, 1, 0, -1, -2, -1)[frame % 8]
        elbow = (x + 18 * side, y - 6)
        wrist = (x + (20 + sway) * side, y - (15 if mood == "cheer" else 11))
    elif mood == "lantern" and side == 1:
        elbow, wrist = (x + 18, y + 1), (x + 18, y - 8)
    elif mood == "watch" and side == 1:
        elbow, wrist = (x + 18, y + 4), (x + 18, y - 3)
    elif mood == "think" and side == -1:
        elbow, wrist = (x - 20, y + 5), (x - 14, y + 1)
    elif mood == "porter":
        elbow, wrist = (x + 18 * side, y + 5), (x + 9 * side, y + 12)
    elif mood == "snap":
        elbow, wrist = (x + 19 * side, y + 7), (x + 8 * side, y + 12)
    elif mood == "draft":
        elbow, wrist = (x + 20 * side, y + 4), (x + 17 * side, y + (4 if side > 0 else 8))
    elif mood == "oops":
        elbow, wrist = (x + 19 * side, y + 3), (x + 22 * side, y + 1)
    else:
        elbow, wrist = (x + 19 * side, y + 3), (x + 20 * side, y + 7)
    path = ((x + 13 * side, y), elbow, wrist)
    for color, width in ((INK, 7), (STEEL, 5), (EDGE, 2)):
        pg.draw.lines(image, color, False, path, width)
    px, py = wrist
    if pointing:
        # The straight raised finger extends a few pixels beyond the cuff.
        for color, width in ((INK, 5), (SHINE, 3)):
            pg.draw.line(image, color, (px - side, py - 1), (px + 2 * side, py - 1), width)
    pg.draw.rect(image, INK, (px - 3, py - 3, 7, 7), border_radius=2)
    image.fill(MINT, (px - 2, py - 2, 5, 4))
    image.fill(SHINE, (px - 2, py - 2, 5, 1))
    if pointing:
        image.fill(SHINE, (px + (3 if side > 0 else -5), py - 2, 3, 2))


def _chassis(image, dy, antenna):
    """Layer the metal feet, solder legs and enamel chip case."""
    for x in (17, 31):
        image.fill(INK, (x + 1, 35 + dy, 7, 11))
        image.fill(STEEL, (x + 2, 36 + dy, 5, 8))
        image.fill(EDGE, (x + 2, 40 + dy, 5, 1))
        pg.draw.rect(image, INK, (x - 2, 43 + dy, 12, 5), border_radius=2)
        image.fill(TEAL, (x - 1, 44 + dy, 10, 2))
        image.fill(MINT, (x + 1, 44 + dy, 3, 1))

    for x in (9, 41):
        for y in (18, 25, 32):
            image.fill(INK, (x, y + dy, 6, 4))
            image.fill(BRASS, (x + 1, y + dy + 1, 4, 2))
            image.fill(GOLD, (x + 1, y + dy + 1, 4, 1))

    image.fill(INK, (26, 7 + dy, 4, 8))
    image.fill(EDGE, (27, 7 + dy, 2, 7))
    pg.draw.rect(image, INK, (24, 3 + dy, 8, 6), border_radius=2)
    image.fill(antenna, (26, 4 + dy, 4, 3))
    image.fill(SHINE, (26, 4 + dy, 2, 1))

    shell = pg.Rect(12, 12 + dy, 32, 27)
    pg.draw.rect(image, INK, shell, border_radius=5)
    pg.draw.rect(image, STEEL, shell.inflate(-4, -4), border_radius=4)
    image.fill(TEAL, (15, 15 + dy, 26, 19))
    image.fill(EDGE, (17, 14 + dy, 22, 1))
    image.fill(MINT, (16, 17 + dy, 2, 9))
    image.fill(EDGE, (37, 34 + dy, 4, 2))
    image.fill(PURPLE, (24, 35 + dy, 8, 1))
    for x in (18, 37):
        image.fill(INK, (x, 35 + dy, 2, 2))

    # Small gold contacts look like the carriage of a socketed chip.
    for x in (19, 24, 29, 34):
        image.fill(BRASS, (x, 38 + dy, 3, 2))
        image.fill(GOLD, (x, 38 + dy, 3, 1))


def _expression(image, dy, mood, frame, point):
    """Give every reaction its own mouth and eye shape, even without motion."""
    pg.draw.rect(image, INK, (17, 17 + dy, 22, 17), border_radius=3)
    pg.draw.rect(image, GLASS, (18, 18 + dy, 20, 15), border_radius=2)
    image.fill("#315d70", (19, 19 + dy, 7, 1))
    image.fill("#315d70", (35, 19 + dy, 2, 6))
    look = -1 if point == "left" else 1 if point == "right" or mood == "draft" else 0
    if mood == "think" and frame >= 0 and frame % 12 >= 7 and not point:
        look = 1
    y = (22 if mood == "pair" else 24) + dy
    blink = frame in (17, 18) and mood in ("hello", "think", "skipper")
    for x in (23 + look, 32 + look):
        if mood == "cheer":
            pg.draw.lines(image, MINT, False, ((x - 2, y + 1), (x, y - 2), (x + 2, y + 1)), 2)
        elif blink:
            image.fill(MINT, (x - 2, y, 4, 1))
        else:
            high = mood != "think" or x < 30
            image.fill(GOLD if mood == "oops" else MINT, (x - 2, y - int(high), 4, 4 + int(high)))
            image.fill(SHINE, (x - 1, y - int(high), 2, 1))
            image.fill(TEAL, (x - 2, y + 3, 4, 1))
    if mood == "oops":
        pg.draw.line(image, PEACH, (21, y - 2), (24, y - 4))
        pg.draw.line(image, PEACH, (31, y - 4), (34, y - 2))
        pg.draw.rect(image, GOLD, (26, y + 5, 4, 4), 1, border_radius=1)
    elif mood in ("think", "draft", "inspect"):
        image.fill(SHINE, (32, y - 4, 4, 1))
        image.fill(MINT, (26, y + 7, 4, 1))
        if mood == "inspect":
            pg.draw.rect(image, GOLD, (29, y - 4, 10, 9), 1, border_radius=2)
    elif mood == "lantern":
        # Catch a warm reflection in Pip's eyes as the lantern rises.
        for x in (23, 32):
            image.fill(GOLD, (x + 1, y, 2, 2))
        pg.draw.lines(image, SHINE, False, ((24, y + 4), (27, y + 6), (31, y + 4)), 2)
    elif mood == "skipper":
        # A wink as the ferry flag goes up.
        if frame in (2, 3, 4):
            image.fill(GLASS, (29, y - 1, 7, 5))
            image.fill(MINT, (30, y + 1, 5, 1))
        pg.draw.lines(image, MINT, False, ((24, y + 5), (28, y + 7), (32, y + 5)), 2)
    elif mood == "snap":
        # Pip takes one picture of both inputs on the clock edge.
        image.fill(GOLD, (19, y - 4, 19, 2))
        if frame in (1, 2):
            image.fill(GLASS, (19, y - 2, 18, 6))
            image.fill(MINT, (20, y, 6, 2))
            image.fill(MINT, (30, y, 6, 2))
        image.fill(SHINE, (25, y + 6, 6, 2))
    elif mood == "cheer":
        image.fill(MINT, (24, y + 4, 8, 2))
        image.fill(SHINE, (25, y + 4, 6, 1))
        image.fill(MINT, (26, y + 6, 4, 2))
    else:
        pg.draw.lines(image, MINT, False, ((24, y + 4), (26, y + 6), (29, y + 6), (31, y + 4)))
    image.fill(PEACH, (19, y + 4, 2, 1))
    image.fill(PEACH, (35, y + 4, 2, 1))
    if mood == "compare":
        # The two lenses match the old and live switch cards.
        for x, color in ((23, "#d0b2ff"), (32, MINT)):
            pg.draw.rect(image, color, (x - 4, y - 4, 9, 9), 1, border_radius=2)
            if frame in (0, 1, 2, 3):
                image.fill(SHINE, (x - 3 + frame, y - 3, 2, 1))


@lru_cache(maxsize=96)
def _sprite(mood, frame, point):
    image = pg.Surface((55, 52), pg.SRCALPHA)
    if mood == "cheer":
        dy = -2 if frame < 0 else (0, -1, -2, -2, -1, 0, 0, 0)[frame % 8]
    elif mood == "oops":
        dy = 1 if frame < 0 else (0, -1, 0, 1, 1, 1, 0, 0)[frame % 8]
    elif mood in ("draft", "loaded"):
        # Pip lifts the draft cartridge, then gives one short acknowledgement nod.
        lift = (0, -1, -2, -2, -1, 0) if mood == "draft" else (0, -1, 1, 2, 1, 0)
        dy = 0 if frame < 0 else lift[min(frame, len(lift) - 1)]
    else:
        dy = 0 if frame < 0 else -(frame % 12 in (4, 5, 6, 7))
    pg.draw.ellipse(image, (8, 17, 32, 105), (12 - dy, 46, 31 + 2 * dy, 5))
    left, right = point == "left", point == "right"
    _arm(image, -1, dy, mood, frame, left)
    _arm(image, 1, dy, mood, frame, right)
    lamp = PEACH if mood == "oops" else GOLD if mood == "cheer" or frame in (4, 5, 6) else MINT
    _chassis(image, dy, lamp)
    _expression(image, dy, mood, frame, point)
    if mood == "lens":
        # Raise a hand lens, then glance between the draft and the stored sign.
        lift = 0 if frame < 0 else max(0, 4 - frame)
        gaze = 0 if frame < 0 else (-1, 0, 1, 0)[(frame // 6) % 4]
        cx, cy = 33 + lift * 2, 24 + dy + lift
        for ink, width in ((INK, 6), (BRASS, 4), (GOLD, 2)):
            pg.draw.line(image, ink, (cx + 4, cy + 4), (47, 36 + dy), width)
        for radius, ink in ((10, INK), (9, GOLD), (7, GLASS)):
            pg.draw.circle(image, ink, (cx, cy), radius)
        image.fill(MINT, (cx - 3 + gaze, cy - 3, 6, 7))
        image.fill(SHINE, (cx - 2 + gaze, cy - 3, 3, 2))
        image.fill(SHINE, (cx - 5, cy - 6, 4, 2))
        image.fill(SHINE, (cx - 6, cy - 4, 2, 3))
    elif mood == "lantern":
        # A brass handle keeps the lamp attached as it swings from Pip's glove.
        swing = 0 if frame < 0 else (0, 1, 2, 2, 1, 0, -1, -2, -2, -1, 0, 0)[frame % 12]
        x, y = 46 + swing, 35 + dy
        pg.draw.lines(image, BRASS, False, ((x - 5, y - 6), (46, 21 + dy), (x + 5, y - 6)), 2)
        image.fill(INK, (x - 6, y - 8, 13, 17))
        image.fill(BRASS, (x - 5, y - 7, 11, 15))
        image.fill(GOLD, (x - 4, y - 5, 9, 11))
        image.fill("#fff3b0", (x - 3, y - 4, 7, 8))
        image.fill(SHINE, (x - 1, y - 3, 3, 6))
        if frame in (1, 2, 5, 6):
            image.fill(GOLD, (46, y - 21, 1, 5))
            image.fill(SHINE, (44, y - 19, 5, 1))
    elif mood == "watch":
        # Pip raises a pocket watch. The hand sweeps once, then rests.
        x, y = 46, 19 + dy
        image.fill(GOLD, (x - 2, y - 10, 5, 3))
        for radius, ink in ((9, INK), (8, GOLD), (6, GLASS)):
            pg.draw.circle(image, ink, (x, y), radius)
        tip = (4, 0) if frame < 0 or frame >= 3 else ((0, -4), (2, -4), (4, -2))[frame]
        pg.draw.line(image, SHINE, (x, y), (x + tip[0], y + tip[1]), 2)
        image.fill(MINT, (x - 1, y - 1, 2, 2))
    elif mood in ("skipper", "porter"):
        # A white captain's cap with a brass badge and a small waving pennant.
        pg.draw.polygon(image, SHINE, [(12, 7 + dy), (27, 3 + dy), (43, 7 + dy),
                                      (40, 14 + dy), (16, 14 + dy)])
        image.fill(INK, (15, 12 + dy, 26, 4))
        image.fill(GOLD, (24, 8 + dy, 8, 5))
        image.fill(INK, (26, 9 + dy, 4, 2))
        if mood == "skipper":
            flutter = 0 if frame < 0 else (0, 1, 2, 1, 0, -1)[frame % 6]
            image.fill(BRASS, (48, 6 + dy, 2, 17))
            pg.draw.polygon(image, GOLD, [(48, 6 + dy), (48, 14 + dy), (38, 9 + dy + flutter)])
    elif mood == "snap":
        # A small instant camera, with the shutter closing once on entry.
        image.fill(INK, (19, 36 + dy, 18, 12))
        image.fill(GOLD, (20, 37 + dy, 16, 10))
        image.fill(INK, (24, 38 + dy, 8, 8))
        image.fill(TEAL, (25, 39 + dy, 6, 6))
        image.fill(SHINE, (26, 40 + dy, 2, 2))
        for x in (17, 34):
            image.fill(INK, (x, 39 + dy, 5, 6))
            image.fill(MINT, (x + 1, 40 + dy, 3, 4))
        if frame in (1, 2):
            image.fill(SHINE, (35, 34 + dy, 9, 3))
            image.fill(SHINE, (38, 31 + dy, 3, 9))
    elif mood == "draft":
        image.fill(INK, (42, 29 + dy, 10, 9))
        image.fill(GOLD, (43, 30 + dy, 8, 7))
        image.fill(BRASS, (45, 31 + dy, 4, 4))
        image.fill(SHINE, (43, 30 + dy, 6, 1))
    elif mood == "loaded":
        image.fill(MINT, (7, 12 + dy, 5, 1))
        image.fill(MINT, (9, 10 + dy, 1, 5))
        image.fill(MINT, (44, 8 + dy, 5, 1))
        image.fill(MINT, (46, 6 + dy, 1, 5))
    if mood == "cheer":
        for x, y in ((9, 7), (45, 6)):
            color = MINT if frame % 4 in (0, 1) else GOLD
            image.fill(color, (x - 2, y, 5, 1))
            image.fill(color, (x, y - 2, 1, 5))
    return pg.transform.scale_by(image, 2)


def draw_guide(c, pos, mood, age, point=None):
    """Draw a 110×104 guide centered at pos, optionally pointing left or right."""
    frame = -1 if c.reduced_motion else int(max(0, age) * 8) % 24
    if mood in ("snap", "watch") and age >= .5 and not c.reduced_motion:
        frame = 4
    guide = _sprite(mood, frame, point)
    c.screen.blit(guide, guide.get_rect(center=pos))


def show_pair(c, row, age):
    """Pip holds up the actual A/B pattern in the same order as the four row buttons."""
    lift = 0 if c.reduced_motion else round(8 * sin(min(1, age / .36) * pi))
    draw_guide(c, (139, 691 - lift), "pair", age)
    for i, bit in enumerate(divmod(row, 2)):
        x, y = 100 + 78 * i, 623 - lift
        c.box((x - 3, y + 14, 6, 24), STEEL)
        c.box((x - 35, y - 20, 70, 40), GOLD if bit else GLASS, BRASS if bit else EDGE)
        center(c, "AB"[i], (x - 16, y), 24, INK if bit else SHINE)
        center(c, bit, (x + 15, y + 1), 21, INK if bit else SHINE, True)


def hover(c, y, age, *, x=329, point="right", scale=.5, mood="oops"):
    """Point to a wire or a missed row without covering the player's controls."""
    frame = -1 if c.reduced_motion else int(max(0, age) * 8) % 24
    lift = 0 if c.reduced_motion else round(4 * sin(age * 6))
    guide = pg.transform.scale_by(_sprite(mood, frame, point), scale)
    c.screen.blit(guide, guide.get_rect(center=(x, y + lift)))


def retry_pose(c, pos, mood, age, *, small=False):
    """Play one short expression and keep its settled shape readable."""
    frame = -1 if c.reduced_motion or age is None else min(8, int(max(0, age) * 12))
    # Double take first, then follow the real failed row with the amber lens.
    if mood == "inspect" and frame in (0, 1):
        guide = _sprite("oops", frame, None)
    else:
        guide = _sprite(mood, frame, "right" if mood == "inspect" else None)
    if small:
        guide = pg.transform.scale_by(guide, .5)
    c.screen.blit(guide, guide.get_rect(center=pos))


def speech(c, title, line, age, revealed, reveal, *, size=21):
    """Keep Pip's text still while the letters arrive on both FPGA screens."""
    bubble = pg.Rect(227, 596, 732, 139)
    c.box(bubble, "#fff6dc", SUN)
    pg.draw.polygon(c.screen, "#fff6dc", [(209, 666), (230, 651), (230, 673)])
    c.text("PIP", 251, 611, 19, SEA, True)
    c.text(title, 332, 606, 22, SEA)
    visible = len(line) if revealed or c.reduced_motion else 6 + int(age * 70)
    wrap(c, line, (251, 638, 685, 94), size, INK, gap=3, characters=visible, dialogue=size >= 26)
    if visible < len(line):
        c.text("Space or tap to reveal", 697, 608, 20, SEA)
        c.targets.append((bubble, reveal))


def comparison_line(sample, board, *, before_load=False):
    """Describe only the two observed inputs and readings, never the target rule."""
    if before_load:
        return f"Last Tick came before Load. Saved reads {sample.saved}."
    if sample.row == board.inputs:
        if sample.saved != board.live:
            return "Same switches, new rule. Saved still holds the old result."
        return "These match. What could change Now without another Tick?"
    if sample.saved == board.live:
        return "Different switches, same light! What stayed the same?"
    return "The switches moved. Saved remembers the light at Tick."


def _pair(c, x, label, row, value, color, age):
    """A and B pick one lamp value on each side of the comparison."""
    c.box((x, 660, 335, 60), INK, color)
    center(c, label, (x + 47, 690), 20, color)
    for i, (name, bit) in enumerate(zip("AB", divmod(row, 2), strict=True)):
        left = x + 112 + i * 65
        center(c, name, (left - 15, 690), 19, SHINE)
        c.box((left, 672, 35, 36), GOLD if bit else STEEL, GOLD if bit else EDGE)
        center(c, bit, (left + 18, 690), 17, INK if bit else SHINE, True)
    c.box((x + 222, 688, 28, 4), color)
    pg.draw.polygon(c.screen, color, [(x + 255, 690), (x + 245, 681), (x + 245, 699)])
    if age is not None and 0 <= age < .34:
        c.box((x + 221 + round(24 * age / .34), 686, 7, 8), SHINE)
    lamp = GOLD if value else EDGE
    c.box((x + 267, 681, 26, 18), lamp)
    c.box((x + 272, 676, 16, 25), lamp)
    c.box((x + 274, 680, 6, 5), SHINE)
    c.box((x + 270, 700, 20, 5), BRASS)
    center(c, value, (x + 312, 690), 18, GOLD if value else SHINE, True)


def compare(c, sample, board, age, revealed, reveal, *, before_load=False):
    draw_guide(c, (147, 664), "compare", age, "right")
    bubble = pg.Rect(227, 596, 732, 139)
    c.box(bubble, "#fff6dc", SUN)
    pg.draw.polygon(c.screen, "#fff6dc", [(209, 666), (230, 651), (230, 673)])
    c.text("PIP", 246, 619, 19, SEA, True)
    line = comparison_line(sample, board, before_load=before_load)
    count = len(line) if revealed or c.reduced_motion else 6 + int(age * 70)
    wrap(c, line, (320, 599, 621, 60), 24, INK, 1, characters=count, dialogue=True)
    if count < len(line):
        c.targets.append((bubble, reveal))
    _pair(c, 250, "At Tick", sample.row, sample.saved, "#d0b2ff", None if c.reduced_motion else age)
    _pair(c, 600, "Now", board.inputs, board.live, MINT, None if c.reduced_motion else age - .36)


def pulse_clues(board, phase):
    """Keep each clue anchored to the signal the learner can see right now."""
    if phase == "catch":
        if board.q:
            return "cheer", "switch", (
                "Caught it! Saved went high. Can Now fall back to 0 while Saved stays at 1?",
                "A pulse goes up and back down. How could you finish this one?",
                "Either switch can keep Now high. Only a clock edge can change Saved.",
            )
        if board.live:
            return "think", "tick", (
                "Now is high. What would Saved see if the clock rose here?",
                "Each Tick makes one clock pulse. Find its rising side on the middle line.",
                "Follow the dotted line down from Now to Saved. That's when the copy happens.",
            )
        return "hello", "switch", (
            "A pulse goes up to 1 and back to 0. Try either switch. Each move adds a column.",
            "Read left to right. The top line is Now. The bottom line shows what Saved remembers.",
            "To catch a pulse, the clock needs to rise while Now is high. Take your time!",
        )
    if phase == "clear":
        if board.live:
            return "think", "switch", (
                "The clock caught a 1. Let's get Saved back to 0 before the next try.",
                "A or B can keep Now high. Look at the switches that are still on.",
                "What should the top line read when the clock rises to clear Saved?",
            )
        return "cheer", "tick", (
            "Now is 0 but Saved still holds 1. What would the next Tick save?",
            "Find the top line's 0. The bottom line waits for the clock to rise.",
            "To clear Saved, let the clock read a 0. Then we'll try a different pulse.",
        )
    if phase == "pulse":
        return "hello", "switch", (
            "Now try to miss a pulse. Can the top line go up and down between two ticks?",
            "Start a new pulse with either switch. Watch the top line.",
            "You're in charge of the clock. You can make several moves before the next Tick.",
        )
    if board.live:
        return "think", "switch", (
            "Now is high again. How can you end the pulse before the clock sees it?",
            "Watch the top line. Is there still a switch keeping it at 1?",
            "Changing Now leaves Saved alone. What should Now read at the next Tick?",
        )
    return "think", "tick", (
        "The pulse ended. Predict what Saved will show when the clock rises. Then test it!",
        "Look at the top line now. Does the clock remember what happened earlier?",
        "The clock reads one instant. Compare Now and Saved before and after Tick.",
    )
