"""Fit larger game instructions into the existing rails around a scaled board."""

from functools import lru_cache
import re

import pygame as pg

from battery_quest.common.button_art import letters
from battery_quest.common.console import GOLD, INK, MINT, WHITE, font


def small_window(screen):
    """Use the limiting axis of a letterboxed SDL window. Offscreen captures stay native."""
    if screen is not pg.display.get_surface():
        return False
    width, height = pg.display.get_window_size()
    return width < 1100 or height < 674


# Keep a value and its unit together even at a line break.
UNIT = re.compile(r"(?<=\d) (?=(?:[kM]?Ω|m?V|mA|k?Hz)\b)")


def split(text, face, width):
    """Prefer a sentence break over an uneven fragment of the next instruction."""
    words = UNIT.sub("\u00a0", text).split(" ")
    candidates = []
    for i in range(1, len(words)):
        left = " ".join(words[:i]).replace("\u00a0", " ")
        a = face.size(left)[0]
        if a > width:
            break
        right = " ".join(words[i:]).replace("\u00a0", " ")
        # A line break can separate two readings in place of the dot.
        if left.endswith((" •", " ·")):
            left = left[:-2]
            a = face.size(left)[0]
        if right.startswith(("• ", "· ")):
            right = right[2:]
        b = face.size(right)[0]
        if b <= width:
            boundary = left.endswith((".", "?", "!")) or words[i] in ("•", "·")
            score = abs(a - b) - (width // 3 if boundary else 0)
            candidates.append((score, left, right))
    if candidates:
        _, a, b = min(candidates)
        return a, b


def third_line(text, face, width):
    """Fit a long guide reply on three lines without separating numbers and units."""
    words = UNIT.sub("\u00a0", text).split(" ")
    for i in range(1, len(words)):
        if face.size(" ".join(words[:i + 1]).replace("\u00a0", " "))[0] > width:
            first = " ".join(words[:i]).replace("\u00a0", " ")
            tail = split(" ".join(words[i:]).replace("\u00a0", " "), face, width)
            if tail and face.size(first)[0] <= width:
                return first, *tail
            break


@lru_cache(maxsize=512)
def layout(text, width, height, maximum, rows):
    """Use the ink bounds so two rows can share the space normally lost to font padding."""
    for size in range(maximum, 13, -1):
        face = font(size)
        lines = (text,)
        if face.size(text)[0] > width:
            if rows < 2 or size * 2 > height + 2 or face.size(text)[0] > width * rows + size:
                continue
            lines = split(text, face, width)
            if not lines and rows == 3 and size * 3 <= height + 2:
                lines = third_line(text, face, width)
            if not lines:
                continue
        # Use one baseline for 0 V, a negative reading and FLOAT.
        sample = face.render("Ag", True, WHITE).get_bounding_rect()
        bounds = [face.render(line, True, WHITE).get_bounding_rect() for line in lines]
        top = min(sample.y, *(box.y for box in bounds))
        extent = max(sample.bottom, *(box.bottom for box in bounds)) - top
        if len(lines) * extent + (len(lines) - 1) * 2 <= height:
            return size, lines, top, extent
    return 14, (text,), 0, font(14).get_height()


def show(c, area, text, color=WHITE, maximum=23, *, rows=1, centered=False):
    """Write full values and controls without covering a neighbouring target."""
    rect = pg.Rect(area)
    text = " ".join(str(text).split())
    if not text:
        return
    size, lines, top, extent = layout(text, *rect.size, maximum, rows)
    y = rect.centery - (len(lines) * (extent + 2) - 2) // 2 - top
    for line in lines:
        label = font(size).render(line, True, color)
        if label.get_width() > rect.w or extent > rect.h:
            # Very long player-defined labels still stay within their own field.
            label = label.subsurface(label.get_bounding_rect())
            label = pg.transform.smoothscale(label, (min(label.get_width(), rect.w), min(label.get_height(), rect.h)))
            y = rect.centery - label.get_height() // 2
        x = rect.centerx - label.get_width() // 2 if centered else rect.left
        c.screen.blit(label, (x, y))
        y += extent + 2


def key_row(c, area, keys, active, age, maximum=20):
    """Keep each action beside its own key, even beside the fixed Try button."""
    bar = pg.Rect(area)
    caps = [letters(label, INK, False, 1, 1) for label, _ in keys]
    gap = 10 if bar.w < 580 else 18
    fixed = sum(cap.get_width() + 15 + gap for cap in caps) - gap
    for size in range(maximum, 13, -1):
        spans = [font(size).size(text)[0] for _, text in keys]
        if fixed + sum(spans) <= bar.w:
            break
    left = bar.left
    for (key, text), image, span in zip(keys, caps, spans, strict=True):
        pressed = active == key and not c.reduced_motion and 0 <= age < .22
        depth = (2 if age < .08 else 1 if age < .14 else 0) if pressed else 0
        face = pg.Rect(left, bar.centery - 10 + depth, image.get_width() + 10, 18)
        c.box(face.move(0, 2 - depth), "#376481")
        c.box(face, MINT if pressed else GOLD if key == "ENTER" else "#98dce5")
        if pressed:
            x = face.left + round((face.w - 10) * age / .22)
            c.box((x, face.y, 10, 2), WHITE)
        c.screen.blit(image, image.get_rect(center=face.center))
        show(c, (face.right + 5, bar.y, span, bar.h), text, maximum=size)
        left = face.right + 5 + span + gap
