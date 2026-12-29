"""Signal Yard, a side trip from the FPGA trainer with its own station badges."""

import json
from functools import partial
from typing import NamedTuple

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import deck_guide, workshop_yard, yard_preview
from battery_quest.island.clock_art import control
from battery_quest.island.digit_zoom import ZOOM, DigitZoom
from battery_quest.island.ferry_trial import TEST_RUN, RouteTrial, split_corners
from battery_quest.island.firefly_book import FieldBook
from battery_quest.island.gate_display import TRACE
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_progress import write_progress
from battery_quest.island.parcel_replay import ParcelReplay
from battery_quest.island.signal_deck import BACK, HELP, RESET
from battery_quest.island.swap_replay import REPLAY, SwapReplay
from battery_quest.island.tower_replay import TowerReplay
from battery_quest.island.workshop_counter import DRAFT, TRIP, Counter, word
from battery_quest.island.workshop_digit import LOADED_ROWS, Digit
from battery_quest.island.workshop_firefly import Firefly
from battery_quest.island.workshop_shift import Shift
from battery_quest.island.workshop_swap import Swap
from battery_quest.island.workshop_tower import Tower, arrow


class Station(NamedTuple):
    key: str
    title: str
    goal: str
    build: type


STATIONS = (
    Station("fpga.swap-edge", "Swap on Tick", "Pick the next pair. Try both starting pairs, 01 and 10.", Swap),
    Station("fpga.counter-four", "Route counter", "Visit all four stops once and loop back to your start.", Counter),
    Station("fpga.digit-decoder", "Fix the display", "Load your edits. Tick to test all four.", Digit),
    Station("fpga.parcel-shift", "Parcel ferry", "Match each code and send both ferries.", Shift),
    Station("fpga.clock-tower", "Clock tower", "Count up or down. One lap in 4 Ticks.", Tower),
    Station("fpga.firefly", "Firefly grove", "Try each pair from both off and on.", Firefly),
)
GO = pg.Rect(981, 675, 208, 54)
RETRY = pg.Rect(475, 45, 312, 45)
NUMPAD = {getattr(pg, f"K_KP{i}"): pg.K_0 + i for i in range(10)}
NUMPAD[pg.K_KP_ENTER] = pg.K_RETURN


def read_badges(path):
    """Leave newer or unreadable saves intact. A missing file is a new visit."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return set()
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        return None
    keys = data.get("badges")
    if isinstance(keys, list) and all(isinstance(key, str) for key in keys):
        return set(keys)
    return None


class Workshop:
    """Keep each bench intact on a visit. Only earned badges go to disk."""

    def __init__(self, game):
        self.game = game
        self.path = game.path.with_name("fpga-workshop.json")
        self.badges = read_badges(self.path) or set()
        self.unsaved = False
        self.focus = next((i for i, s in enumerate(STATIONS) if s.key not in self.badges), 0)
        self.boards = {}
        self.replay = None
        self.route_split = None
        self.shown_capture = None
        self.page = None
        self.shown = False

    def save(self):
        if not self.unsaved:
            return True  # Retry may still be on screen after the first press worked.
        existing = read_badges(self.path)
        if existing is not None:
            self.badges.update(existing)
            self.unsaved = not write_progress(self.path, {"version": 1, "badges": sorted(self.badges)})
        return not self.unsaved

    @property
    def board(self):
        return self.boards.get(self.page)

    def visit(self, page):
        self.replay = None
        self.route_split = None
        self.shown_capture = None
        self.shown_dispatch = None
        self.book_ready = False
        self.page = page
        self.shown = self.go_shown = False
        self.started = None
        self.reward_at = None
        self.game.c.targets.clear()
        self.say()

    def open_station(self, index):
        self.focus = index
        station = STATIONS[index]
        if station.key not in self.boards:
            self.boards[station.key] = station.build()
        self.visit(station.key)

    def reset(self):
        self.boards[self.page] = STATIONS[self.focus].build()
        self.visit(self.page)

    def back(self):
        if not self.shown:
            return
        if self.replay:
            self.toggle_replay()
        else:
            self.visit(None if self.page == "yard" else "yard")

    @property
    def capture(self):
        if isinstance(self.board, Swap):
            return self.board.last
        if isinstance(self.board, Shift):
            return self.board.last_tick
        if isinstance(self.board, Tower):
            return self.board.reading

    def toggle_replay(self):
        """Pause the clock for a replay, practice run or close look at a draft."""
        if not self.shown:
            return
        if self.replay:
            if isinstance(self.replay, RouteTrial):
                self.route_split = self.replay.split_row
            elif isinstance(self.replay, (DigitZoom, FieldBook)) and self.replay.changed:
                self.started = None
                self.say()
            self.replay = None
        elif isinstance(self.board, Digit):
            self.replay = DigitZoom(self.game, self.board, self.back)
        elif isinstance(self.board, Counter):
            self.replay = RouteTrial(self.game, self.board, self.back)
        elif isinstance(self.board, Firefly) and self.book_ready:
            self.replay = FieldBook(self.game, self.board, self.back)
        elif self.shown_capture and self.shown_capture is self.capture:
            if isinstance(self.board, Shift):
                self.replay = ParcelReplay(self.game, self.board.history, self.board.ticks, self.back)
            elif isinstance(self.board, Tower):
                self.replay = TowerReplay(self.game, self.shown_capture, self.back)
            else:
                self.replay = SwapReplay(self.game, self.shown_capture, self.back)
        else:
            # A queued V must never open an unseen clock edge.
            return
        self.shown = self.go_shown = False
        self.game.c.targets.clear()

    def go(self):
        if not self.go_shown:
            return
        if self.page == "yard":
            self.open_station(self.focus)
        elif self.focus + 1 < len(STATIONS):
            self.open_station(self.focus + 1)
        else:
            self.visit("yard")

    def say(self, clue=0):
        self.hover = None
        self.clue = clue
        self.since = self.game.time
        self.revealed = False

    def help(self):
        self.say((self.clue + 1) % 3)

    def reveal(self):
        self.revealed = True

    def act(self, action):
        """A mouse action and its keyboard counterpart use the same clock and record."""
        if not self.shown:
            return
        board = self.board
        # An immediate second Send must not replace a departure before its first frame.
        if (isinstance(board, Shift) and action == board.send and board.action == "send"
                and board.last_send.result == "sent" and board.last_send is not self.shown_dispatch):
            return
        was_done = board.done
        action()
        self.route_split = None
        self.book_ready = False
        self.started = self.game.time
        self.say()
        if board.done and not was_done:
            self.reward_at = self.game.time
            if self.page not in self.badges:
                self.badges.add(self.page)
                self.unsaved = True
                self.save()

    def bind(self, action):
        return partial(self.act, action)

    def point(self, pos):
        """Preview after a short rest. Crossing the signs en route to Help keeps the current clue."""
        if not self.shown or self.page != "yard":
            return
        for i, (button, house) in enumerate(zip(workshop_yard.STOPS, workshop_yard.HOUSES, strict=True)):
            if i != self.focus and (button.collidepoint(pos) or house.collidepoint(pos)):
                if not self.hover or self.hover[0] != i or self.hover[1].distance_squared_to(pos) > 64:
                    self.hover = i, pg.Vector2(pos), self.game.time
                return
        self.hover = None

    def controls(self):
        yield BACK, pg.K_ESCAPE, self.back
        yield HELP, pg.K_h, self.help
        if self.unsaved:
            yield RETRY, pg.K_s, self.save
        if self.go_shown:
            yield GO, pg.K_RETURN, self.go
        if self.page == "yard":
            for i, rect in enumerate(workshop_yard.STOPS):
                yield rect, pg.K_1 + i, partial(self.open_station, i)
        else:
            yield RESET, pg.K_r, self.reset
            if isinstance(self.board, Counter):
                yield TEST_RUN, pg.K_v, self.toggle_replay
            elif isinstance(self.board, Digit):
                yield ZOOM, pg.K_v, self.toggle_replay
            elif isinstance(self.board, Firefly):
                yield REPLAY, pg.K_v, self.toggle_replay
            elif self.shown_capture and self.shown_capture is self.capture:
                yield REPLAY, pg.K_v, self.toggle_replay
            for rect, key, action in self.board.controls():
                yield rect, key, self.bind(action)

    def key(self, key):
        if not self.shown:
            return
        if self.replay:
            self.replay.key(NUMPAD.get(key, key))
            return
        if key == pg.K_SPACE:
            self.reveal()
            return
        if self.page == "yard" and key in (pg.K_LEFT, pg.K_RIGHT):
            self.focus = (self.focus + (1 if key == pg.K_RIGHT else -1)) % len(STATIONS)
            self.say()
            return
        for rect, code, action in self.controls():
            if code == NUMPAD.get(key, key):
                self.game.c.press(rect.center)
                action()
                return

    def draw(self):
        c = self.game.c
        yard = self.page == "yard"
        self.shown = True
        if self.replay:
            self.replay.draw()
            return
        self.go_shown = yard or self.board.done
        completed = [station.key in self.badges for station in STATIONS]
        c.box((44, 22, 1192, 738), DEEP, EDGE)
        c.text("Signal Yard", 82, 56, 24, SUN, True)
        if self.unsaved:
            c.button(RETRY, "Unsaved   Retry [S]", self.save, GOLD, INK)
        else:
            c.text("FPGA workshop", 395, 56, 21, FOAM)
            reward_age = None if self.reward_at is None or c.reduced_motion else self.game.time - self.reward_at
            workshop_yard.badges(c, completed, None if yard else self.focus, reward_age)
        control(c, BACK, "Deck" if yard else "Yard", self.back, "Esc")
        c.box((75, 108, 1130, 46), SEA)
        if yard:
            self.draw_yard(c, completed)
        else:
            self.draw_station(c)

    def draw_yard(self, c, completed):
        if self.hover and self.game.time - self.hover[2] >= .14:
            self.focus = self.hover[0]
            self.say()
        center(c, f"{sum(completed)} / {len(STATIONS)} badges", RESET.center, 20, MINT)
        c.text("Pick a station", 94, 124, 16, SUN, True)
        if any(not board.done for board in self.boards.values()):
            notice = "1–6 to visit  ·  Practice resets when you close the game."
            if not self.unsaved:
                notice += " Badges stay."
            c.text(notice, 362, 116, 22, WHITE)
        else:
            c.text("Hover or use Left / Right to preview. Click or press 1–6 to visit.", 362, 116, 24, WHITE)
        workshop_yard.draw(c, STATIONS, completed, self.focus, self.open_station)
        mood, clues = workshop_yard.guide(self.focus, all(completed))
        age = self.game.time - self.since
        if self.clue:
            mood = "think" if self.clue == 1 else "snap"
        deck_guide.draw_guide(c, (135, 668), mood, age, "right" if self.clue else None)
        yard_preview.draw(c, self.focus, STATIONS[self.focus].title, self.clue, clues[self.clue],
                          age, self.revealed, self.reveal)
        c.button(HELP, ("Show me", "More", "Again")[self.clue] + "  [H]", self.help, TILE, WHITE)
        c.button(GO, "Visit  [Enter]", self.go, MINT, INK)

    def draw_station(self, c):
        station = STATIONS[self.focus]
        control(c, RESET, "Reset", self.reset, "R")
        swap = isinstance(self.board, Swap)
        digit = isinstance(self.board, Digit)
        shift = isinstance(self.board, Shift)
        tower = isinstance(self.board, Tower)
        firefly = isinstance(self.board, Firefly)
        self.book_ready = firefly
        c.text(station.title, 94, 121, 16 if isinstance(self.board, Counter) else 19, SUN, True)
        self.shown_capture = self.capture
        self.shown_dispatch = self.board.last_send if shift else None
        if self.shown_capture:
            c.text("Match both starts, 01 and 10." if swap else station.goal, 390, 115, 25, WHITE)
            control(c, REPLAY, "Replay Tick" if swap or tower else "Replay", self.toggle_replay, "V", GOLD)
        elif swap or shift or tower:
            c.text(station.goal, 390, 115, 25, WHITE)
        elif firefly:
            c.text(station.goal, 393, 115, 25, WHITE)
            control(c, REPLAY, "Field book", self.toggle_replay, "V", GOLD)
        elif digit:
            c.text(station.goal, 422, 115, 24, WHITE)
            control(c, ZOOM, f"Zoom {self.board.zoom_row}", self.toggle_replay, "V", GOLD)
        elif isinstance(self.board, Counter):
            c.text("Visit all four stops, then return home.", 398, 115, 24, WHITE)
            c.button(TEST_RUN, "Test run  [V]", self.toggle_replay, GOLD, INK, picture="play")
        else:
            c.text(station.goal, 431, 117, 21, WHITE)
        age = None if c.reduced_motion or self.started is None else self.game.time - self.started
        if tower:
            self.board.draw(c, age, self.bind, clue=self.clue, replay=self.toggle_replay)
        else:
            self.board.draw(c, age, self.bind)
        mood, clues = self.board.advice()
        ferry = isinstance(self.board, Counter)
        if ferry and self.route_split is not None:
            left, right = DRAFT[self.route_split]
            split_corners(c.screen, left.union(right).inflate(10, 6))
            mood, clues = "compare", (
                f"Test run split at row {word(self.route_split)}. Compare its draft with the chip.",
                "Both ferries read that row. Where did each plan send them?",
                "Keep testing before you Load. A different route can still make a full loop.",
            )
        title = "Badge earned!" if self.board.done and mood == "cheer" else f"Clue {self.clue + 1} of 3"
        label = "Next" if self.focus + 1 < len(STATIONS) else "Yard"
        age = self.game.time - self.since
        if mood == "trace":
            q = self.board.focus
            c.box((78, 613, 125, 103), SEA, EDGE)
            center(c, f"Q{q}", (140, 640), 25, FOAM, True)
            bit = self.board.saved >> q & 1
            center(c, bit, (140, 687), 34, TRACE[bit], True)
        elif firefly and mood == "flag":
            self.board.show_flag(c, self.clue, age)
        elif mood == "oops":
            self.show_reading(c, age)
        else:
            if ferry and mood == "think":
                mood = "draft" if self.board.dirty else "loaded" if self.board.action == "load" else "skipper"
            if digit and mood == "think":
                mood = "draft" if self.board.dirty else "loaded" if self.board.action == "load" else "compare"
            deck_guide.draw_guide(c, (147, 664), mood, age, "right" if mood == "think" else None)
        deck_guide.speech(c, title, clues[self.clue], age, self.revealed, self.reveal, size=26)
        control(c, HELP, "More help", self.help, "H")
        if self.go_shown:
            control(c, GO, label, self.go, "Enter", MINT)

    def show_reading(self, c, age):
        """Pip points at the evidence. Repeat the observed bits by the speech bubble."""
        board = self.board
        width = 2
        if isinstance(board, Swap):
            deck_guide.hover(c, 377, age, x=1200, point="left")
            label, bits = "You chose", board.last.guess
        elif isinstance(board, Counter):
            old, _ = board.last_tick
            if self.clue == 0:
                # Point out the repeated visit first. Let the player find the row.
                deck_guide.draw_guide(c, (147, 664), "oops", age)
                pg.draw.rect(c.screen, SUN, TRIP[len(board.route) - 1].inflate(4, 4), 3)
                return
            y = DRAFT[old][0].centery
            deck_guide.hover(c, y, age, x=67, scale=.86)
            x, span = (484, 107) if self.clue == 1 else (218, 224)
            pg.draw.rect(c.screen, SUN, (x, y - 29, span, 59), 3)
            label, bits = "From", old
        elif isinstance(board, Shift):
            y = (384, 282, 526)[self.clue] if board.ready is not None else (384, 425, 384)[self.clue]
            deck_guide.hover(c, y, age, x=1206, point="left", scale=.67,
                             mood=("oops", "lens", "think")[self.clue])
            label, bits, width = "Tried", board.last_send.word, 3
        elif isinstance(board, Tower):
            # Keep the pair beside Pip even while the player reads the second and third clues.
            center(c, f"{board.last.before:02b}", (98, 616), 24, WHITE, True)
            arrow(c.screen, 144, 616, MINT)
            center(c, f"{board.last.after:02b}", (190, 616), 24, MINT, True)
            deck_guide.hover(c, 692, age, x=143, scale=1.13, point="right",
                             mood=("oops", "lens", "think")[self.clue])
            return
        elif isinstance(board, Firefly):
            deck_guide.hover(c, board.row_y(board.last.inputs), age, x=1214, point="left", scale=.76)
            label, bits, width = "Before", board.last.before, 1
        else:
            row = LOADED_ROWS[board.q]
            deck_guide.hover(c, row.centery, age, x=1206, point="left", scale=.66)
            pg.draw.rect(c.screen, SUN, row.inflate(5, 5), 3)
            label, bits = "Tested", board.q
        c.box((86, 620, 122, 90), SEA, EDGE)
        center(c, label, (147, 643), 18, FOAM)
        center(c, f"{bits:0{width}b}", (147, 680), 26, SUN, True)
