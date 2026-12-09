"""Original top-view drawings. Pin pads and pinout labels share the same coordinates."""

from functools import cache

import pygame as pg

from breadboard import BOARDS
from console import font

HEIGHT = 384
MASK, METAL, EDGE, COPPER = "#20272a", "#b9c7c8", "#778c91", "#dcb66e"


def silkscreen(surface, text, center, size=10, color="#e5eee4"):
    image = font(size).render(text, True, color)
    surface.blit(image, image.get_rect(center=center))


def chip(surface, rect, label):
    x, y, w, h = rect
    for dx in range(4, w-2, 5):
        pg.draw.rect(surface, METAL, (x+dx, y-3, 2, h+6))
    for dy in range(4, h-2, 5):
        pg.draw.rect(surface, METAL, (x-3, y+dy, w+6, 2))
    pg.draw.rect(surface, MASK, rect)
    pg.draw.circle(surface, EDGE, (x+5, y+5), 2)
    silkscreen(surface, label, (x+w//2, y+h//2), 9)


def usb(surface, x, y, width, height):
    pg.draw.rect(surface, EDGE, (x-2, y, width+4, height), border_radius=3)
    pg.draw.rect(surface, METAL, (x, y, width, height-3))
    for offset in (5, width-11):
        pg.draw.rect(surface, "#68787c", (x+offset, y+6, 6, 5))
    pg.draw.line(surface, "#e6ece9", (x+1,y+2), (x+width-1,y+2), 2)


def switch(surface, x, y, label):
    pg.draw.rect(surface, METAL, (x-12, y-9, 24, 18))
    pg.draw.circle(surface, MASK, (x,y), 7)
    silkscreen(surface, label, (x, y+18), 8)


def pads(surface, x, y, count):
    for i in range(count):
        pg.draw.circle(surface, COPPER, (x+i*15,y), 5)
        pg.draw.circle(surface, MASK, (x+i*15,y), 2)


def pico(surface):
    usb(surface, 53, 2, 54, 38)
    switch(surface, 49, 98, "BOOTSEL")
    chip(surface, (60, 161, 40, 40), "RP2040")
    pg.draw.rect(surface, MASK, (95, 101, 17, 22))
    pg.draw.rect(surface, METAL, (63, 236, 22, 12), border_radius=2)
    silkscreen(surface, "Raspberry Pi", (80, 280), 12)
    silkscreen(surface, "PICO", (80, 301), 16)
    pads(surface, 65, 371, 3)
    silkscreen(surface, "DEBUG", (80, 354), 8)
    for x in (37,123):
        for y in (33,354):
            pg.draw.circle(surface, COPPER, (x,y), 8)
            pg.draw.circle(surface, "#364249", (x,y), 5)


def nano(surface):
    usb(surface, 41, 3, 72, 65)
    # The square ATmega package is mounted at 45 degrees.
    package = pg.Surface((56, 56), pg.SRCALPHA)
    chip(package, (6,6,44,44), "MEGA328P")
    rotated = pg.transform.rotate(package, 45)
    surface.blit(rotated, rotated.get_rect(center=(77,143)))
    switch(surface, 77, 208, "RESET")
    silkscreen(surface, "NANO", (77, 290), 13)
    pg.draw.rect(surface, MASK, (47,331,60,36))
    for y in (340,357):
        for x in (56,77,98):
            pg.draw.rect(surface, COPPER, (x-3,y-3,6,6))
    silkscreen(surface, "ICSP", (77,319), 8)


def esp32(surface):
    pg.draw.rect(surface, MASK, (39, 2, 130, 184))
    trace = [(48,41),(48,12),(59,12),(59,29),(73,29),(73,12),(88,12),(88,29),
             (104,29),(104,12),(119,12),(119,29),(135,29),(135,12),(151,12),(151,43)]
    pg.draw.lines(surface, "#b99e68", False, trace, 3)
    pg.draw.rect(surface, EDGE, (43,50,122,122), border_radius=5)
    pg.draw.rect(surface, METAL, (46,52,116,116), border_radius=4)
    silkscreen(surface, "ESPRESSIF", (104,102), 14, MASK)
    silkscreen(surface, "WROOM-32E", (104,125), 12, MASK)
    pg.draw.rect(surface, METAL, (78,209,49,37))
    pg.draw.rect(surface, MASK, (88,213,40,30))
    chip(surface, (86,272,35,35), "UART")
    switch(surface, 46, 341, "EN")
    switch(surface, 162, 341, "BOOT")
    usb(surface, 78, 347, 51, 35)


def pin_positions(key):
    board = BOARDS[key]
    start, stop = board["rows"]
    count = len(board["left"])
    return [round(start + i*(stop-start)/(count-1)) for i in range(count)]


@cache
def board_art(key, powered=True):
    board = BOARDS[key]
    width = board["width"]
    surface = pg.Surface((width, HEIGHT), pg.SRCALPHA)
    top = 42 if key == "esp32" else 12
    pg.draw.rect(surface, board["color"], (0,top,width,HEIGHT-top-3), border_radius=6)
    for y in pin_positions(key):
        for x in (9,width-10):
            pg.draw.circle(surface, COPPER, (x,y), 6)
            pg.draw.circle(surface, MASK, (x,y), 3)
    {"pico": pico, "nano": nano, "esp32": esp32}[key](surface)
    for label, _, x, y in board["leds"]:
        lit = powered and label in ("ON", "5V")
        pg.draw.rect(surface, METAL, (x-6,y-3,12,6))
        pg.draw.rect(surface, "#ffbb61" if lit else "#ab834d", (x-3,y-3,6,6))
        silkscreen(surface, label, (x, y+11), 8)
    return surface


@cache
def thumbnail(key, powered):
    if key in BOARDS:
        board = pg.transform.rotate(board_art(key, powered), 90)
        return pg.transform.scale_by(board, min(169 / board.get_width(), 73 / board.get_height()))
    surface = pg.Surface((85,64), pg.SRCALPHA)
    if key == "led":
        for x in (30,50):
            pg.draw.rect(surface, EDGE, (x,35,3,25))
        pg.draw.circle(surface, "#b94642", (41,23), 18)
        pg.draw.rect(surface, "#913b3e", (21,34,40,7))
        pg.draw.circle(surface, "#ee8e78", (36,17), 5)
        return surface
    chip(surface, (22,16,43,33), "TMP117" if key == "tmp117" else "LOAD")
    if key == "bme280":
        pg.draw.rect(surface, METAL, (21,12,45,39), border_radius=4)
        pg.draw.circle(surface, MASK, (57,21), 3)
        silkscreen(surface, "BME280", (43,36), 9, MASK)
    return surface


def rail_contacts(key, rect):
    """Locate supply and return on the rotated thumbnail of each exact board."""
    if key == "led":
        return [(rect.x+31, rect.y+58), (rect.x+51, rect.y+58)]
    if key not in BOARDS:
        return [(rect.x+22, rect.centery), (rect.right-22, rect.centery)]
    board = BOARDS[key]
    supply = "VBUS" if key == "pico" else "5V"
    points = []
    for name in (supply, "GND"):
        side = "left" if name in board["left"] else "right"
        row = board[side].index(name)
        x = 9 if side == "left" else board["width"]-10
        # A counterclockwise quarter turn maps (x, y) to (y, width-1-x).
        points.append((rect.x+round(pin_positions(key)[row]*rect.width/HEIGHT),
                       rect.y+round((board["width"]-1-x)*rect.height/board["width"])))
    return points
