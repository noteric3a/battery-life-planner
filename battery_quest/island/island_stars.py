"""A map index for finding open challenges and stars still to earn."""

from functools import partial

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import INK, MINT, MUTED, TILE, WHITE
from battery_quest.common.menu_motion import ease
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, star, stars
from battery_quest.island.island_choices import MODIFIERS
from battery_quest.island.island_entry import objective_icons, star_goal
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_route import PIER_LABS, STORY, chapter, stop_name
from battery_quest.island.island_victory import trophy
from battery_quest.meter_bay.bench_lessons import LABS
from battery_quest.meter_bay.bench_map import CHAPTERS

COUNTER = pg.Rect(1064, 9, 99, 50)
TABS = tuple(pg.Rect(242 + i * 268, 153, 260, 46) for i in range(3))
ROWS = tuple(pg.Rect(242, 249 + i * 78, 796, 70) for i in range(5))
ROWS_AREA = ROWS[0].union(ROWS[-1]).inflate(24, 8)
CLOSE = pg.Rect(887, 86, 151, 44)
PREV = pg.Rect(730, 657, 99, 42)
NEXT = pg.Rect(939, 657, 99, 42)
BOOK_KEYS = {
    pg.K_LEFT: (pg.Rect(242, 657, 42, 42), "back"),
    pg.K_RIGHT: (pg.Rect(287, 657, 42, 42), "forward"),
    pg.K_UP: (pg.Rect(397, 657, 42, 42), "up"),
    pg.K_DOWN: (pg.Rect(442, 657, 42, 42), "down"),
    pg.K_RETURN: (pg.Rect(539, 657, 84, 42), None),
}


def draw_counter(c, scope, earned, total, action):
    """Keep the local score on the map and make the book discoverable."""
    face = c.button_face(COUNTER)
    c.box(face, TILE if action else DEEP, EDGE)
    star(c.screen, face.left + 13, face.y + 14, 10, 1)
    center(c, f"{scope} [S]" if action else scope, (face.centerx + 11, face.y + 14), 14, SUN)
    center(c, f"{earned:g} / {total}", (face.centerx, face.y + 35), 15)
    if action:
        c.targets.append((COUNTER, action))
        if COUNTER.collidepoint(pg.mouse.get_pos()):
            pg.draw.rect(c.screen, WHITE, face, 2)


class StarBook:
    """Keep the current page and selection while previewing a stop on any route."""

    def __init__(self, game, route=None):
        self.game = game
        self.totals = game.star_totals()
        self.routes = (STORY[1:], PIER_LABS, range(1, len(LABS) + 1))
        self.cleared = [sum(n in self.scores(i) for n in stops) for i, stops in enumerate(self.routes)]
        self.bookmarks = [0] * len(self.routes)
        self.pressed = None
        self.pressed_at = -1
        self.notice = ""
        if route is None:
            route = 2 if game.world == 3 else int(game.world == 0 and game.focus in PIER_LABS)
        self.select(route)

    def scores(self, route):
        """Lab numbers in Meter Bay are independent of story save IDs."""
        return self.game.bay.best if route == 2 else self.game.best

    @property
    def page(self):
        return self.index // len(ROWS)

    def select(self, route):
        """Put playable new stops first, then imperfect wins, then full replays."""
        self.route = route % len(self.routes)
        self.index = self.bookmarks[self.route]
        self.page_time = self.game.c.animation_time
        self.notice = ""
        best = self.scores(self.route)
        if self.route == 2:
            available = range(1, self.game.bay.current + 1)
        elif self.route == 0 and 0 not in best:
            available = [0]
        else:
            available = [n for n in self.routes[self.route] if self.game.unlocked(n)]
        # A returning player may also have earlier gaps from new lessons.
        current = self.game.current if self.route == 0 else None
        self.stops = sorted(available, key=lambda n: (
            n in best, best.get(n) == 3, n not in best and n != current,
        ))
        self.game.c.targets.clear()

    def close(self):
        self.game.star_book = None
        self.game.c.targets.clear()

    def preview(self, index):
        """Let the standard entry card handle hint costs, restarts and travel."""
        self.index = self.bookmarks[self.route] = index
        self.notice = ""
        self.game.request_entry(self.stops[index], bay=self.route == 2)

    def move(self, step):
        index = max(0, min(len(self.stops) - 1, self.index + step))
        if index // len(ROWS) != self.page:
            self.page_time = self.game.c.animation_time
            self.game.c.targets.clear()
        self.index = self.bookmarks[self.route] = index

    def turn_page(self, direction):
        """Start at the first stop on a new page. Never move past the last one."""
        first = (self.page + direction) * len(ROWS)
        if 0 <= first < len(self.stops):
            self.move(first - self.index)
        else:
            self.notice = "First page" if direction < 0 else "Last page"

    def use_key(self, key):
        """One press cue for mouse, wheel and keyboard, including blocked moves."""
        self.pressed = key
        self.pressed_at = self.game.c.animation_time
        self.notice = ""
        if key in (pg.K_LEFT, pg.K_RIGHT):
            self.select(self.route + (-1 if key == pg.K_LEFT else 1))
        elif not self.stops:
            self.notice = "Pier bonus levels locked"
        elif key in (pg.K_PAGEUP, pg.K_PAGEDOWN):
            self.turn_page(-1 if key == pg.K_PAGEUP else 1)
            if len(self.stops) <= len(ROWS):
                self.notice = "Only one page"
        elif key == pg.K_RETURN:
            self.preview(self.index)
        else:
            up = key in (pg.K_UP, pg.K_HOME)
            self.pressed = pg.K_UP if up else pg.K_DOWN
            count = len(self.stops) if key in (pg.K_HOME, pg.K_END) else 1
            old = self.index
            self.move(-count if up else count)
            if self.index == old:
                self.notice = "First level" if up else "Last level"
                if len(self.stops) == 1:
                    self.notice = "Only one level"

    def event(self, event):
        """Consume map gestures even at the ends of the list."""
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            self.game.c.hit(event.pos)
        elif event.type == pg.MOUSEWHEEL and event.y:
            self.use_key(pg.K_PAGEUP if event.y > 0 else pg.K_PAGEDOWN)
        elif event.type == pg.KEYDOWN:
            key = event.key
            mods = getattr(event, "mod", 0) & MODIFIERS
            if mods and (key != pg.K_TAB or mods & ~pg.KMOD_SHIFT):
                return
            if key in (pg.K_UP, pg.K_DOWN, pg.K_PAGEUP, pg.K_PAGEDOWN, pg.K_HOME, pg.K_END):
                self.use_key(key)
            elif getattr(event, "repeat", False):
                return
            elif key in (pg.K_ESCAPE, pg.K_s):
                self.close()
            elif key == pg.K_TAB:
                self.use_key(pg.K_LEFT if mods else pg.K_RIGHT)
            elif key in (pg.K_LEFT, pg.K_RIGHT, pg.K_RETURN, pg.K_KP_ENTER):
                self.use_key(pg.K_RETURN if key == pg.K_KP_ENTER else key)

    def draw(self):
        c = self.game.c
        c.targets.clear()
        panel = pg.Rect(218, 57, 844, 665)
        phase = c.menu.panel(c, "stars", panel, SUN, (3, 12, 26, 183))
        c.box(panel.move(0, 8).inflate(10, 10), "#061320")
        c.box(panel, SEA, EDGE)
        c.box((panel.x, panel.y, panel.w, 5), SUN)
        earned = sum(score for _, _, score in self.totals)
        total = sum(count for _, count, _ in self.totals)
        lift = round(8 * (1 - phase))
        if sum(self.cleared) == total:
            c.screen.blit(trophy(earned == total * 3), (238, 68 + lift))
        else:
            star(c.screen, 278, 109 + lift, 34, 1)
        c.text("STAR BOOK", 332, 96, 24, SUN, True)
        center(c, f"{earned:g} / {total * 3} stars", (716, 108), 21)
        c.game_button(CLOSE, "Map [Esc]", self.close, picture="map")
        for i, (name, count, score) in enumerate(self.totals):
            fill, ink = (MINT, INK) if i == self.route else (TILE, WHITE)
            c.game_button(TABS[i], f"{name}   {score:g} / {count * 3}", partial(self.select, i), fill, ink,
                          picture=("map", "lab", "meter")[i])
        x = round(c.menu.slide(c, "star-tab", TABS[self.route].centerx))
        c.box((x - 32, 204, 64, 4), MINT)
        _, count, _ = self.totals[self.route]
        complete = self.cleared[self.route]
        board_text.show(c, (249, 209, 235, 32), f"{complete} / {count} complete", FOAM,
                        20 if c.small_window else 17)
        missing = sum(0 < self.scores(self.route).get(n, 0) < 3 for n in self.stops)
        if missing:
            caption = f"{missing} {'win' if missing == 1 else 'wins'} below three stars"
        elif complete == count:
            caption = "All stars earned on this route!"
        elif complete:
            caption = "Your best score stays safe when you replay."
        else:
            caption = f"Finish all {total} challenges to earn the silver cup."
        age = c.animation_time - self.pressed_at
        notice = self.notice if 0 <= age < 1 else ""
        if notice:
            caption = notice
            # An empty route has no row keys to flash. Carry the same cue on
            # the rule under the caption, without introducing a new hit area.
            span = 84 if c.reduced_motion else round(84 * ease(age))
            c.box((759 - span, 240, 2 * span, 3), SUN)
        board_text.show(c, (487, 209, 545, 32), caption, SUN if notice or missing or complete == count else MUTED,
                        20 if c.small_window else 17, centered=True)
        page = self.page
        first = page * len(ROWS)
        if self.stops:
            y = round(c.menu.slide(c, "star-row", ROWS[self.index % len(ROWS)].centery))
            c.box((232, y - 16, 5, 32), MINT)
        for offset, number in enumerate(self.stops[first:first + len(ROWS)]):
            self.draw_row(c, ROWS[offset], first + offset, number)
        if not self.stops:
            center(c, "Finish level 6 to open the Pier bonus levels.", (640, 388), 21, SUN)
            c.game_button((505, 438, 270, 48), "View story", partial(self.select, 0), MINT, INK, picture="map")
        elif first == 0 and len(self.stops) < 3:
            hint = "Use only the wires you need and skip paid hints for three stars."
            if self.stops == [0]:
                hint = "Finish the tutorial to start earning stars in level 1."
            elif self.route == 2:
                hint = "Try as many readings as you like. Only paid hints cost stars."
            center(c, hint, (640, 490), 18, FOAM)
        self.draw_keys(c, page, age, notice)

    def draw_keys(self, c, page, age, notice):
        """Keep both paging keys in place, even at the ends of a long route."""
        def keycap(key, rect, label, icon, blocked=False):
            current = self.pressed == key
            edge = current and notice
            c.game_button(rect, label, partial(self.use_key, key), SUN if edge else TILE, INK if edge else WHITE,
                          picture=icon, age=age if current else -1, muted=blocked and not edge)

        for key, (rect, icon) in BOOK_KEYS.items():
            if self.stops or key in (pg.K_LEFT, pg.K_RIGHT):
                keycap(key, rect, "Enter" if key == pg.K_RETURN else "", icon)
        size = 18 if c.small_window else 16
        board_text.show(c, (335, 657, 60, 41), "Route", MUTED, size)
        if not self.stops:
            return
        board_text.show(c, (490, 657, 48, 41), "Level", MUTED, size)
        board_text.show(c, (631, 657, 93, 41), "Preview", WHITE, size)
        pages = (len(self.stops) + len(ROWS) - 1) // len(ROWS)
        if pages > 1:
            keycap(pg.K_PAGEUP, PREV, "Prev", "back", page == 0)
            keycap(pg.K_PAGEDOWN, NEXT, "Next", "forward", page + 1 == pages)
            center(c, f"{page + 1} / {pages}", (884, 672), 19)
            for i in range(pages):
                c.box((884 + (2 * i - pages + 1) * 5 - 3, 690, 7, 5), MINT if i == page else EDGE)

    def draw_row(self, c, rect, index, number):
        """Show the device from the board, personal best and a goal for the next try."""
        bay = self.route == 2
        level = LABS[number - 1] if bay else ALL_LEVELS[number]
        score = self.scores(self.route).get(number, 0)
        focus = index == self.index
        face = c.button_face(rect)
        c.box(face, "#1d455c" if focus else DEEP, MINT if focus else EDGE)
        if focus:
            c.box((face.x, face.y, 5, face.h), MINT)
        hover = rect.collidepoint(c.pointer)
        if hover:
            pg.draw.rect(c.screen, WHITE, face, 2)
        c.targets.append((rect, partial(self.preview, index)))
        y = face.centery
        icons = objective_icons(level, number, bay)
        age = c.animation_time - self.page_time - .018 * (index % len(ROWS))
        offset = 0 if c.reduced_motion else round(10 * (1 - ease(age)))
        for i, (sprite, _) in enumerate(icons):
            x = 320 + offset + (2 * i - len(icons) + 1) * 33
            c.screen.blit(sprite, sprite.get_rect(center=(x, y)))
        if bay:
            label = f"Level {number}   /   {CHAPTERS[(number - 1) // 5][0]}"
        else:
            label = stop_name(number)
            if not self.route:
                label += f"   /   {chapter(number)}"
        board_text.show(c, (398, y - 29, 266, 25), label, FOAM, 18 if c.small_window else 16)
        board_text.show(c, (398, y - 3, 266, 29), level.title, WHITE, 22 if c.small_window else 19)
        if number:
            goal = star_goal(score) if score else "Unfinished"
            stars(c, 776, y - (12 if goal else 1), 15, score)
            if goal:
                board_text.show(c, (667, y + 6, 220, 24), goal, SUN if score else MUTED,
                                18 if c.small_window else 16, centered=True)
        verb = self.game.entry_verb(number, bay)
        button = pg.Rect(895, rect.centery - 21, 133, 42)
        board_buttons.draw(c, button, verb, MINT if focus else TILE, INK if focus else WHITE, hot=hover,
                           picture="replay" if verb == "Replay" else "play")
