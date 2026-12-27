"""Original two-pixel lettering and miniatures for the wiring controls."""

from functools import lru_cache

import pygame as pg


# Rows of an arcade alphabet, left bit first. Keep digits and key names crisp
# without scaling the title font down to fractional stroke widths.
ROWS = {
    "A": "0e 11 11 1f 11 11 11", "B": "1e 11 11 1e 11 11 1e",
    "C": "0f 10 10 10 10 10 0f", "D": "1e 11 11 11 11 11 1e",
    "E": "1f 10 10 1e 10 10 1f", "F": "1f 10 10 1e 10 10 10",
    "G": "0f 10 10 17 11 11 0f", "H": "11 11 11 1f 11 11 11",
    "I": "7 2 2 2 2 2 7", "J": "07 02 02 02 02 12 0c",
    "K": "11 12 14 18 14 12 11", "L": "8 8 8 8 8 8 f",
    "M": "11 1b 15 15 11 11 11", "N": "11 19 19 15 13 13 11",
    "O": "0e 11 11 11 11 11 0e", "P": "1e 11 11 1e 10 10 10",
    "Q": "0e 11 11 11 15 12 0d", "R": "1e 11 11 1e 14 12 11",
    "S": "0f 10 10 0e 01 01 1e", "T": "1f 04 04 04 04 04 04",
    "U": "11 11 11 11 11 11 0e", "V": "11 11 11 11 0a 0a 04",
    "W": "11 11 11 15 15 15 0a", "X": "11 11 0a 04 0a 11 11",
    "Y": "11 11 0a 04 04 04 04", "Z": "1f 01 02 04 08 10 1f",
    "0": "0e 11 13 15 19 11 0e", "1": "2 6 2 2 2 2 7",
    "2": "1e 01 01 0e 10 10 1f", "3": "1e 01 01 0e 01 01 1e",
    "4": "02 06 0a 12 1f 02 02", "5": "1f 10 10 1e 01 01 1e",
    "6": "0e 10 10 1e 11 11 0e", "7": "1f 01 02 04 08 08 08",
    "8": "0e 11 11 0e 11 11 0e", "9": "0e 11 11 0f 01 01 0e",
    "+": "0 4 4 1f 4 4 0", "−": "0 0 0 1f 0 0 0", "-": "0 0 0 f 0 0 0",
    "/": "1 1 2 4 8 10 10", "?": "1e 01 01 06 04 00 04",
    "<": "1 3 6 c 6 3 1", ">": "8 c 6 3 6 c 8",
    "[": "3 2 2 2 2 2 3", "]": "3 1 1 1 1 1 3",
    "·": "0 0 3 3 0 0 0", "•": "0 0 7 7 7 0 0",
    "%": "19 19 2 4 8 13 13", "&": "c 12 14 8 15 12 d",
    " ": "0 0 0 0 0 0 0",
}
# Compact forms keep two pixels per stroke even on the smallest key.
CONDENSED = {
    **ROWS, "A": "6 9 9 f 9 9 9", "B": "e 9 9 e 9 9 e", "C": "7 8 8 8 8 8 7",
    "D": "e 9 9 9 9 9 e", "E": "f 8 8 e 8 8 f", "F": "f 8 8 e 8 8 8",
    "G": "7 8 8 b 9 9 7", "H": "9 9 9 f 9 9 9", "K": "9 9 a c a 9 9",
    "N": "9 d d b b 9 9", "O": "6 9 9 9 9 9 6", "P": "e 9 9 e 8 8 8",
    "R": "e 9 9 e a 9 9", "S": "7 8 8 6 1 1 e", "U": "9 9 9 9 9 9 6",
    "0": "6 9 9 9 9 9 6", "2": "e 1 1 6 8 8 f", "3": "e 1 1 6 1 1 e",
}
GLYPHS = tuple({ch: tuple(int(row, 16) for row in line.split()) for ch, line in alphabet.items()}
               for alphabet in (ROWS, CONDENSED))
WIDTH = tuple({char: max(max(glyph).bit_length(), 2) * 2 for char, glyph in alphabet.items()}
              for alphabet in GLYPHS)


@lru_cache(maxsize=512)
def letters(label, ink, shadow, gap, compact):
    """Rasterize a short, already fitted caption. Never shrink a glyph."""
    widths = WIDTH[compact]
    width = sum(widths[ch] + gap for ch in label) - gap
    result = pg.Surface((width, 14 + (2 if shadow else 0)), pg.SRCALPHA)
    x = 0
    for ch in label:
        w = widths[ch] // 2
        for y, bits in enumerate(GLYPHS[compact][ch]):
            for i in range(w):
                if bits & (1 << (w - i - 1)):
                    box = pg.Rect(x + 2 * i, 2 * y, 2, 2)
                    if shadow:
                        result.fill("#10203b", box.move(0, 2))
                    result.fill(ink, box)
        x += w * 2 + gap
    return result


# Each miniature has its own silhouette, highlight and shadow.
PALETTE = dict(k="#0c1b37", w="#fff9df", a="#a2f8ff", b="#399bd2", t="#23749d",
               m="#61f1b3", g="#169568", y="#ffe165", o="#fa923c", r="#ed525c", p="#ab94ed")
ICONS = {
    "clock-edge": (
        "....kkk.....", "...kkmkk....", "..kkmmmkkkkk", "..kmmmmmmmmm",
        "..kkkmkkkkkk", "....kmk.....", "kkkkkmk.....", "mmmmmmk.....", "kkkkkkk....."),
    "rail-5": (
        "kkkkkkkkkkkkkk", "kwwwwwwwwwwwwk", "krrrrrrrrrrrrk", "krkkrrkkrrkkrk",
        "krkkrrkkrrkkrk", "kooooooooooook", "kkkkkkkkkkkkkk"),
    "rail-0": (
        "kkkkkkkkkkkkkk", "kaaaaaaaaaaaak", "kbbbbbbbbbbbbk", "kbkkbbkkbbkkbk",
        "kbkkbbkkbbkkbk", "kttttttttttttk", "kkkkkkkkkkkkkk"),
    "free-strip": (
        "kkkkkk", "kwyyok", "kykkok", "kyyyok", "kykkok",
        "kyyyok", "kykkok", "kyyyok", "kkkkkk"),
    "lift-left": (
        ".kkkkkkkkk.", "kwwwwwwwwwk", "kawwkwwwwak", "kawkkwwwwak", "kakkkkkkkak",
        "kawkkwwwwak", "kaawkwwaaak", "ktttttttttk", ".kkkkkkkkk."),
    "plus": (
        "..kkkk..", "..kwwk..", "kkkmmkkk", "kwmmmmmk",
        "kgmmmmgk", "kkkmmkkk", "..kggk..", "..kkkk.."),
    "minus": (
        "........", "........", ".kkkkkk.", "kyyyyook",
        "koooorrk", ".kkkkkk.", "........", "........"),
    "low": (
        "..kkkk..", ".kwwrrk.", "kwrrrrrk", "krrrrrrk",
        "krrrrrrk", "korrrrok", ".kooook.", "..kkkk.."),
    "high": (
        "..kkkk..", ".kggggk.", "kgwmmmgk", "kwmmmmmk",
        "kmmmmmmk", "kgmmmmgk", ".kggggk.", "..kkkk.."),
    "bolt": (
        ".....kkkk.", "....kwyyk.", "...kwyyk..", "..kwyyk...", ".kwyyyyyk.",
        ".kooyyyk..", ".kkkyok...", "...kyk....", "..kok.....", "..kk......"),
    "tasks": (
        "...kkk...", ".kkyyykk.", "kboyyyobk", "kawwwwwbk", "kawwwgwak",
        "kawmgwwak", "kaggwwwak", "kawwwwwak", "kaaaaaaak", ".kkkkkkk."),
    "paste": (
        "...kkk....", ".kkkykkk..", "kbwooowbk.", "kawwkkkkk.", "kawkkmmkk.",
        "kawkkmmkk.", "kawkmgggmk", "kaak.mgm.k", ".kkk..g.k.", "....kkkk.."),
    "tools": (
        ".....kk..", "....kwk.k", "....kakak", "....kwwwk", "...kwaak.",
        "..kwbkk..", ".kwbk....", "kwaak....", "kbak.....", ".kk......"),
    "parts": (
        "..w.w.w..", ".kkkkkkk.", "wkmggggkw", ".kgkkkgk.", "wkgkykgkw",
        ".kgkkkgk.", "wkmggggkw", ".kkkkkkk.", "..w.w.w.."),
    "preview": (
        "...kkkkk...", "..kwwwwwk..", ".kwwbbwwwk.", "kwwbwkkbwwk", "kawbkktbwak",
        ".kaatttaak.", "..kaaaaak..", "...kkkkk..."),
    "mouse": (
        "k.........", "kwk.......", "kwwk......", "kwwwk.....", "kwwwwk....",
        "kwwwwwk...", "kwwwwwwk..", "kwwakkkk..", "kwkkak....", "kk.kbak...", "...kkk...."),
    "lock": (
        "...kkkk...", "..kwwwwk..", ".kwakkawk.", ".kwk..ktk.", "kkkkkkkkkk",
        "kwyyyyyyok", "kyyykkyyok", "kyyykkyyok", "kyyykkyyok", "kooooooork", ".kkkkkkkk."),
    "book": (
        ".........", "kkkk.kkkk", "kwwwkwwwk", "kwyykwyyk", "kwwwkwwwk",
        "kwyykwyyk", "kaawkawwk", "kbbbkbbbk", ".kkkkkkk."),
    "back": (
        "...kk....", "..kwk....", ".kwwkkkkk", "kwwwwwwwk", "kaaaaaaak",
        ".kaakkkkk", "..kbk....", "...kk...."),
    "undo": (
        "...k.....", "..kwk....", ".kwykkkk.", "kwyyyyyyk", "koyyoooyk",
        ".koyk.kyk", "..kok.kyk", "...k.kok.", "....kkk.."),
    "erase": (
        ".....kk..", "....kwwk.", "...kwrrrk", "..kwrrrok", ".kkrrrok.",
        "kawkook..", "kabbkk...", ".kbk..kkk", "..kkkkkkk"),
    "move": (
        ".....w.....", "....www....", "...wwwww...", "..w..a..w..", ".ww..a..ww.",
        "wwwaayaawww", ".ww..a..ww.", "..w..a..w..", "...aaaaa...", "....aaa....", ".....a....."),
    "cut": (
        "kwk.....kwk", ".kwk...kwk.", "..kwk.kwk..", "...kawak...", "....kyk....",
        "..kkakaakk.", ".krrk.kkrrk", "krkkrkrkkrk", "krkkrkrkkrk", ".krrk.krrk.", "..kk...kk.."),
    "copy": (
        "kkkkkkk...", "kwwwwak...", "kwaaakkkkk", "kwawkwyook", "kwaakwwwyk",
        "kwwakyyyok", "kkkkkwyyok", "....kyyyok", "....kooook", "....kkkkkk"),
    "trash": (
        "...kkkk...", "..kkwwkk..", "kkrrrrrrkk", "kooooooook", ".kkkkkkkk.",
        ".krwrrwrk.", ".krwrrwrk.", ".krwrrwrk.", ".koooorok.", "..kkkkkk.."),
    "colors": (
        "....kkkkk..", "..kkwwwwwk.", ".kwwywwrrwk", "kwyyowwrrwk", "kwyowwwwwwk",
        "kwwwmmwppwk", "kwbbggwaak.", ".kbbwaakk..", "..kaaak....", "...kkk....."),
    "series": (
        "..kkkk...kkkk..", "..kwwk...kwwk..", "wwkyykwwwkmmkww",
        "aakoykaaakggkaa", "..kook...kggk..", "..kkkk...kkkk.."),
    "parallel": (
        "....kkkkk....", "..wwkwywkww..", "..aakoyokaa..", "..a.kkkkk.a..",
        "wwa.......aww", "..a.kkkkk.a..", "..aakwmwkaa..", "..aakgggkaa..", "....kkkkk...."),
    "hint": (
        "...kkk...", "..kwyyk..", ".kwyyyyk.", ".kyyyyyk.", ".koyyyok.",
        "..koook..", "...kwk...", "..kaabk..", "...kkk..."),
    "lens": (
        "..kkkk....", ".kwwwwk...", "kwwbbawk..", "kwabbawk..", "kwaaaawk..",
        "kwbbbbwk..", ".kwwwwkkk.", "..kkkkkyok", ".......koo", "........kk"),
    "meter": (
        ".kkkkkkkk.", "kyyyyyyyyk", "kykmmmmkyk", "kykkkkkkyk", "kyobbbboyk",
        "kybkwkbbyk", "kybkkkbbyk", "kybbbbbbyk", "kyrbkbwbyk", ".kkkkkkkk."),
    "scope": (
        ".kkkkkkkk.", "kaaaaaaaak", "kbkkkkkkbk", "kbkmkkkkbk", "kbmkmkkkbk",
        "kbkkmkmmbk", "kbkkkmkkbk", "kbkkkkkkbk", "ktatatyttk", ".kkkkkkkk."),
    "board": (
        ".kkkkkkkkk.", "kwwwwwwwwwk", "kwrrrrrrrwk", "kwtktktktwk", "kwwwwwwwwwk",
        "ktttttttttk", "kwwwwwwwwwk", "kwtktktktwk", "kwbbbbbbbwk", ".kkkkkkkkk."),
    "probe": (
        ".....kk..", "....kwrk.", "....korrk", "...kwrok.", "..krrkk..",
        "...kk....", "..aw.....", ".aw......", "w........"),
    "aim": (
        "....kk....", ".kkkwwkkk.", ".kawwwwwk.", ".kwkkkkwk.", "kwwkyykwwk",
        "kaakyykaak", ".kbkkkkbk.", ".kbaaaabk.", ".kkkbbkkk.", "....kk...."),
    "probe_black": (
        ".....kk..", "....kawk.", "....ktbkk", "...kakkb.", "..kkbkk..",
        "...kk....", "..aw.....", ".aw......", "w........"),
    "tips": (
        ".a...a.", ".w...w.", ".w...w.", "kkk.kkk", "kwk.kak",
        "krk.kbk", "krk.ktk", "kok.ktk", "kkk.kkk", ".k...k."),
    "save": (
        "kkkkkkkk.", "kbwwwwkbk", "kbwwbwkbk", "kbkkkkkbk", "kbbbbbbbk",
        "kbkkkkkbk", "kbaaaaabk", "kbawwwabk", "kkkkkkkkk"),
    "battery": (
        "...kkk...", "..kkkkk..", ".kwwwwwk.", ".kmgggmk.", ".kmmmmmk.",
        ".kgggggk.", ".kmmmmmk.", ".kgggggk.", ".kkkkkkk."),
    "log": (
        ".......kk", "......kwk", ".....kwmk", "....kwmgk", "kk.kwmgk.",
        "kwkwmgk..", "kmwmgk...", ".kmgk....", "..kk....."),
    "play": (
        "..kk.....", "..kwk....", "..kwwk...", "..kwwwk..", "..kwwwwk.",
        "..kaawk..", "..kaak...", "..kbk....", "..kk....."),
    "step-next": (
        "kk.......kkkk", "kwkk.....kwwk", "kwwwkk...kyyk", "kwwwwwkk.kyyk",
        "kwwwwwwk.kyyk", "kwwwwwwwkkyyk", "kaaaaaak.kyyk", "kaaaaakk.kyyk",
        "kaaakk...kyok", "kbkk.....kook", "kk.......kkkk"),
    "pause": (
        "kkkk.kkkk", "kwwk.kwwk", "kwyk.kwyk", "kyyk.kyyk", "kyyk.kyyk",
        "kyyk.kyyk", "kyok.kyok", "kook.kook", "kkkk.kkkk"),
    "speed": (
        "kk...kk....", "kwk..kwk...", "kyyk.kyyk..", ".kyyk.kyyk.", "..kyyk.kyyk",
        ".kyok.kyok.", "kyok.kyok..", "kok..kok...", "kk...kk...."),
    "chart": (
        "kkkkkkkkkkk", "kwwwwwwwwwk", "kaaaaaaaagk", "kaagaaaaggk", "kagggaaggak",
        "kggagggaabk", "kgaaaaaabbk", "kaaaaaaabbk", "kkkkkkkkkkk"),
    "guides": (
        "..kkk..kkk..", ".kwwwkkwwwk.", "kwwwwwkwwwwk", "kwkwkwkwkwkk",
        "kawawakawwak", ".kaakkkaakk.", "..kkgmkkkk..", ".kmgggkbbbk.",
        "kmmggggkbbbk", "kkkkkkkkkkkk"),
    "map": (
        "..kk...kk.", ".kwwkkkyyk", "kwyykwkyyk", "kyggkykwrk", "kymgkykryk",
        "kyywkokoak", "kwookykabk", "kyykkwkakk", "kkk..kkk.."),
    "warning": (
        ".....kkk.....", "....kwwwk....", "....kwyyk....", "...kwykyyk...",
        "...kwykyyk...", "..kwyykyyyk..", "..kwyykyyyk..", ".kwyyyyyyyyk.",
        ".kwyyykyyyyk.", "kwoooooooorok", ".kkkkkkkkkkk."),
    "replay": (
        "..k.kkkk..", ".kykywwwk.", ".kyyykkwyk", ".kyyyk.kyk", ".kkkkk.kyk",
        ".......kyk", "kok....kyk", ".kykkkkyok", "..kooyyok.", "...kkkkk.."),
    "finish": (
        ".kkkkk....", "kykwwkkkkk", ".kkwwkkwwk", ".kkkkwwkkk", ".kkkkwwkkk",
        ".kkwwkkwwk", ".kkwwkkwwk", ".kkkkkkkkk", ".kk.......", "kkkk......"),
    "ferry": (
        "...kk.....", "...krkk...", "...kokk...", "..kwwwwk..", "..kbbwbk..",
        "kkwwwwwwkk", "krrrrrrok.", ".koooook..", "..kkkkk...", "aabbaabbaa"),
    "lab": (
        "...kkkk...", "...kwwk...", "...kaak...", "...kawk...", "..kwmmak..",
        ".kwmmgmmk.", ".kmmwmmgk.", "kmgmmmgmgk", "kgmgggmggk", ".kkkkkkkk."),
    "swap": (
        ".....kw..", ".kkkkkww.", "kwwwwwwwk", ".kkkkkwk.", "..w..kk..",
        ".wwkkkkk.", "kwwwwwwwk", ".wwkkkkk.", "..w......"),
}


def input_key(number, high):
    """An ivory key with a separate lamp under its face. The bit stays beside the pin."""
    image = pg.Surface((22, 22), pg.SRCALPHA)
    ink = PALETTE["k"]
    image.fill(ink, (2, 0, 18, 22))
    image.fill(ink, (0, 2, 22, 18))
    image.fill(PALETTE["w"], (2, 2, 18, 16))
    image.fill(PALETTE["m" if high else "r"], (2, 18, 18, 2))
    digit = letters(number, ink, False, 2, False)
    image.blit(digit, digit.get_rect(center=(11, 10)))
    return image


@lru_cache(maxsize=80)
def icon(name, muted=False):
    if name.startswith(("high-", "low-")):
        level, number = name.split("-")
        return input_key(number, level == "high")
    if name == "redo":
        return pg.transform.flip(icon("undo", muted), True, False)
    if name == "step-back":
        return pg.transform.flip(icon("step-next", muted), True, False)
    if name == "lift-right":
        return pg.transform.flip(icon("lift-left", muted), True, False)
    if name in ("up", "down", "forward"):
        return pg.transform.rotate(icon("back", muted), {"up": -90, "down": 90, "forward": 180}[name])
    rows = ICONS[name]
    image = pg.Surface((2 * len(rows[0]), 2 * len(rows)), pg.SRCALPHA)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                image.fill(PALETTE[ch], (2 * x, 2 * y, 2, 2))
    if muted:
        image.fill("#95afc8", special_flags=pg.BLEND_RGB_MULT)
    return image
