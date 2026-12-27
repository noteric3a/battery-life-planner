"""A full Nano and a six-times view of the same row of contacts."""

import pygame as pg

from battery_quest.common.button_art import icon
from battery_quest.common.console import GOLD, INK, MINT, WHITE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_nano import NANO_NAMES
from battery_quest.island.island_parts import nano_face, nano_image, nano_pad
from battery_quest.island.practice_choice import draw_choice


OVERVIEW = pg.Rect(43, 164, 460, 184)
DETAIL = pg.Rect(552, 246, 672, 204)
SCALE = 6
ROLES = {"V": "Power", "G": "Ground", "I": "Input", "J": "Block", "E": "Output"}


class Header:
    def __init__(self, pins):
        self.power = "V" in pins
        self.pins = pins
        # Crop the original pixels before enlarging. Keep the unused pad between
        # V and G, and between E and I on boards without a blocking input.
        original = nano_face(not self.power)
        face = original.get_rect()
        self.view = DETAIL.move(0, -45 if self.power else 0)
        self.crop = pg.Rect(0, 0, DETAIL.w // SCALE, DETAIL.h // SCALE)
        self.crop.centerx = (nano_pad(face, pins[0])[0] + nano_pad(face, pins[-1])[0]) // 2
        if self.power:
            self.crop.bottom = face.bottom
        self.image = pg.transform.scale_by(original.subsurface(self.crop), SCALE)
        self.contacts = tuple(self.contact(face, pin) for pin in pins)
        # The letter, socket and space between them are one continuous target.
        self.tags = tuple(pad.move(0, -91 if self.power else 91).inflate(-40, -40) for pad in self.contacts)
        self.targets = tuple(pad.union(tag.inflate(12, 12))
                             for pad, tag in zip(self.contacts, self.tags, strict=True))
        xs = (658, 888, 1118) if len(pins) == 3 else (718, 1058)
        self.controls = tuple(pg.Rect(x - 106, 478 if self.power else 111, 212, 82) for x in xs)

    def contact(self, face, pin):
        x, y = nano_pad(face, pin)
        pad = pg.Rect(0, 0, 106, 106)
        pad.center = (self.view.x + (x - self.crop.x) * SCALE + SCALE // 2,
                      self.view.y + (y - self.crop.y) * SCALE + SCALE // 2)
        return pad

    def overview(self, c, selected):
        center(c, "Nano", (OVERVIEW.centerx, 119), 28, WHITE, True)
        c.screen.blit(nano_image(OVERVIEW.size, not self.power), OVERVIEW)
        box = self.crop.scale_by(OVERVIEW.width / nano_face(False).get_width())
        box.x = OVERVIEW.left + round(self.crop.left * OVERVIEW.width / nano_face(False).get_width())
        if self.power:
            box.bottom = OVERVIEW.bottom
        else:
            box.top = OVERVIEW.top
        pg.draw.rect(c.screen, DEEP, box.inflate(9, 9), 7)
        pg.draw.rect(c.screen, SUN, box.inflate(5, 5), 4)
        if selected is not None:
            pad = nano_pad(OVERVIEW, selected)
            pg.draw.circle(c.screen, DEEP, pad, 13)
            pg.draw.circle(c.screen, GOLD, pad, 10, 6)

    def draw(self, c, choice, age):
        selected = self.pins[choice] if choice is not None else None
        self.overview(c, selected)
        role_card(c, selected)
        c.screen.blit(self.image, self.view)
        for i, pin in enumerate(self.pins):
            rect, end = self.controls[i], self.contacts[i].center
            active = i == choice
            fill = GOLD if active else MINT
            start = rect.midtop if self.power else rect.midbottom
            y = 439 if self.power else 219
            rim = end[0], end[1] + (42 if self.power else -42)
            path = (start, (start[0], y), (end[0], y), rim)
            for width, ink in ((14, DEEP), (6, fill)):
                pg.draw.lines(c.screen, ink, False, path, width)
            pg.draw.circle(c.screen, DEEP, end, 47, 16)
            pg.draw.circle(c.screen, fill, end, 43, 8)
            if active and age is not None and 0 <= age < .42:
                pg.draw.circle(c.screen, SUN, end, 56 - round(age * 22), 4)
            tag = self.tags[i].center
            pg.draw.circle(c.screen, fill, tag, 33)
            center(c, pin, tag, 33, INK, True)
            draw_choice(c, rect, i + 1, f"{pin} / {NANO_NAMES[pin]}", fill, contact=self.targets[i])
        caption = "Bottom row" if self.power else "Top row"
        y = 141 if self.power else 515
        lens = pg.transform.scale_by(icon("lens"), 2)
        c.screen.blit(lens, lens.get_rect(center=(722, y)))
        center(c, caption, (915, y), 27, SUN, True)


def role_card(c, pin):
    """Show the job of a pin separately from any live signal on the player's wires."""
    pg.draw.rect(c.screen, DEEP, (48, 380, 452, 173), border_radius=9)
    if pin is None:
        center(c, "One pin, two names", (274, 429), 34, WHITE)
        center(c, "Game / Nano", (274, 502), 30, FOAM, True)
        return
    center(c, f"{pin} / {NANO_NAMES[pin]}", (320, 437), 30, WHITE, True)
    center(c, ROLES[pin], (320, 496), 38, GOLD)
    if pin in ("V", "G"):
        center(c, "+" if pin == "V" else "−", (126, 466), 82, GOLD)
    elif pin == "J":
        pg.draw.polygon(c.screen, "#f16a55", ((106, 423), (145, 423), (169, 447), (169, 485),
                                            (145, 509), (106, 509), (82, 485), (82, 447)))
        c.box((97, 458, 57, 16), WHITE)
    else:
        x = 85 if pin == "E" else 176
        c.box((x - 14, 426, 28, 80), FOAM)
        c.box((x - 7, 440, 14, 52), SEA)
        c.box((104, 460, 49, 12), GOLD)
        pg.draw.polygon(c.screen, GOLD, ((129, 439), (157, 466), (129, 493)))
