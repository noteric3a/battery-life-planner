"""A measurement campaign with its own progress, inside the Signal Island event loop."""

import json
from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE, font
from battery_quest.common.wiring import strip
from battery_quest.island.island_art import FOAM, SUN, center, point_out, stars, wrap
from battery_quest.island.island_board import BOARD, address, point
from battery_quest.island.island_progress import record_win, retry_save
from battery_quest.island.island_pulse import spark
from battery_quest.island.island_victory import REVEAL, draw_victory, victory_button
from battery_quest.meter_bay import rooftop, triple_t
from battery_quest.meter_bay.bench_board import contact, draw_bench, pad
from battery_quest.meter_bay.bench_drafts import LabDrafts
from battery_quest.meter_bay.bench_instruments import draw_instrument
from battery_quest.meter_bay.bench_lessons import LABS
from battery_quest.meter_bay.bench_map import draw_bay_map
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL, PINK


def scores(path):
    """Load consecutive lab scores, stopping at the first missing or invalid rating."""
    try:
        saved = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    result = {}
    for n in range(1, len(LABS) + 1):
        value = saved.get(str(n)) if isinstance(saved, dict) else None
        if type(value) is not int or value not in (1, 2, 3):
            break
        result[n] = value
    return result


class MeterBay:
    """Coordinate the lab map, instrument controls, feedback and results."""

    total = 3 * len(LABS)

    def __init__(self, game):
        """Set up the lab session, saved scores and resumable attempts for this game."""
        self.game = game
        self.c = game.c
        self.path = game.path.with_name("meter-bay.json")
        self.best = scores(self.path)
        self.drafts = LabDrafts(self.path.with_name("meter-drafts.json"), self.current)
        self.focus = self.current
        self.number = None
        self.screen = "bench"
        self.save_error = ""
        self.pending_wins = {}

    @property
    def current(self):
        """Return the furthest unlocked lab, capped at the end of the course."""
        return min(len(self.best) + 1, len(LABS))

    @property
    def time(self):
        """Use the parent game's clock for lab animations."""
        return self.game.time

    @property
    def hints(self):
        """Return the hint cost accumulated in this experiment."""
        return self.session.hints

    @property
    def rating(self):
        """Deduct hint costs while guaranteeing one star for completing the lab."""
        return max(1, 3 - self.hints)

    def draw_map(self):
        """Show lab progress and mark attempts that can be resumed."""
        resume = self.drafts.entries.keys()
        draw_bay_map(
            self.c,
            LABS,
            self.best,
            self.focus,
            self.current,
            resume,
            self.request_entry,
            self.game.now,
            self.game.draw_destination,
        )

    def leave(self):
        """Retry pending saves and return to the Meter Bay map."""
        retry_save(self)
        self.session.cancel_move()
        self.game.mode = "map"
        self.game.visit(3)

    def request_entry(self, n):
        """Preview a lab using the same entry controls as the story levels."""
        self.game.request_entry(n, bay=True)

    def choose(self, n):
        """Open an unlocked lab, retaining the active attempt when reselected."""
        retry_save(self)
        self.focus = n
        self.c.targets.clear()
        if n > self.current:
            return
        self.game.world = 3
        self.game.mode = "bay"
        if n == self.number and self.screen != "win":
            return
        self.number = n
        self.session, self.screen = self.drafts.open(n)
        self.indication = None

    def win(self):
        """Record the completion, start the star reveal and unlock the next draft."""
        self.screen = "win"
        self.win_started = self.time
        self.focus = self.number
        if self.number < len(LABS):
            self.focus += 1
        record_win(self)
        self.drafts.unlock_through(self.current)

    def next_action(self):
        """Choose the main button and callback for this stage of the experiment."""
        s = self.session
        if not s.logged:
            return "Log reading", self.log
        if s.index + 1 < len(s.lab.tasks):
            return "Next reading  >", s.advance
        if s.lab.question:
            return "Compare readings  >", self.ask
        return "Finish lab  >", self.win

    def log(self):
        """Try to record the reading and flag a misplaced probe without revealing the answer."""
        s = self.session
        s.log()
        self.indication = None
        if s.logged or s.moving or not s.black or s.mode != s.task.mode or s.matches(s.task.pair):
            return
        # Point out the suspect probe without giving away the target hole.
        # Either end can close the ammeter gap. Teach polarity once current flows.
        reversible = s.mode == "Ω" or (s.mode == "mA" and not s.powered)
        valid_red = s.task.pair if reversible else s.task.pair[:1]
        suspect = s.black if s.net(s.red) in map(s.net, valid_red) else s.red
        if s.mode == "Scope" and s.net(s.black) != s.net("-"):
            suspect = s.black
        self.indication = (point(suspect), self.time, s.message)

    def ask(self):
        """Open the comparison question after measurements are recorded."""
        self.screen = "question"
        self.session.message = ""

    def review(self):
        """Return to the bench to inspect the recorded readings."""
        self.screen = "bench"
        self.session.message = ""

    def answer(self, i):
        """Finish on a correct choice or show the question's clue for a retry."""
        question = self.session.lab.question
        if question.answer == i:
            self.win()
            return
        self.session.message = question.clue

    def guide(self):
        """Toggle the field guide and cancel any pending probe move."""
        self.session.cancel_move()
        self.screen = "guide" if self.screen == "bench" else "bench"

    def hint(self):
        """Ask the experiment for the next step and present it through the guide."""
        self.session.hint()
        if self.indication:
            # The hint takes a snapshot. Remove the pointing pose before Triple T walks in.
            self.indication = None
            self.draw()
        self.game.show_hint("Meter Bay", (self.session.message,))

    def skip(self):
        """Advance the victory animation to its final frame."""
        self.win_started = self.time - REVEAL

    def event(self, event):
        """Dispatch input and save unfinished work after key presses or clicks."""
        self._handle_event(event)
        if self.screen != "win" and event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN):
            self.drafts.save(self.session, self.screen)

    def _handle_event(self, event):
        """Route keyboard and pointer input to the current lab screen."""
        if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            self.game.pointer = event.pos
        if event.type == pg.KEYDOWN:
            if event.key == pg.K_ESCAPE:
                if self.screen == "bench" and self.session.moving:
                    self.session.cancel_move()
                elif self.screen == "guide":
                    self.guide()
                elif self.screen == "question":
                    self.review()
                else:
                    self.leave()
            elif self.screen == "win" and event.key in (pg.K_SPACE, pg.K_RETURN):
                self.skip()
            elif self.screen == "bench" and event.key == pg.K_RETURN:
                self.next_action()[1]()
            self.c.targets.clear()
            return
        if event.type != pg.MOUSEBUTTONDOWN:
            return
        if self.screen == "bench" and BOARD.collidepoint(event.pos):
            if event.button == 3:
                self.session.clear()
            elif event.button == 1 and (h := contact(event.pos)):
                self.session.probe(h)
        elif event.button == 1:
            self.c.hit(event.pos)
            self.c.targets.clear()

    def draw(self):
        """Render the current lab screen and its active controls."""
        if self.screen == "win":
            self.draw_win()
            return
        if self.screen in ("guide", "question"):
            if self.screen == "guide":
                self.draw_guide()
            else:
                self.draw_question()
            return
        c, s = self.c, self.session
        c.screen.fill(NIGHT)
        c.box((18, 66, 905, 2), EDGE)
        c.box((18, 66, 99, 2), PINK)
        c.box((779, 66, 144, 2), CYAN)
        c.button((18, 18, 99, 40), "< Map", self.leave)
        c.text(f"METER BAY  {self.number:02}/{len(LABS)}", 137, 28, 16, CYAN, True)
        c.text(s.lab.title, 440, 24, 22, SUN, True)
        c.button((779, 18, 144, 40), "Field guide", self.guide)
        if s.logged:
            c.box((938, 18, 324, 40), PANEL, EDGE)
            center(c, f"Power {'ON' if s.powered else 'OFF'}   ·   Reading locked", (1100, 38), 16, FOAM)
        else:
            c.button(
                (938, 18, 324, 40),
                "Power ON   ·   Switch off" if s.powered else "Power OFF   ·   Switch on",
                s.power,
                MINT if s.powered else TILE,
                INK if s.powered else WHITE,
            )
        c.box((18, 78, 905, 70), PANEL, EDGE)
        center(c, f"{s.index + 1} / {len(s.lab.tasks)}", (80, 113), 16, MINT, True)
        c.box((137, 93, 2, 40), EDGE)
        wrap(c, s.task.goal, (158, 91, 747, 49), 18)
        reading = s.read()
        legend = draw_bench(c, s, reading, s.next_pad(), self.game.pointer, self.game.now)
        if self.indication and self.indication[2] == s.message:
            target, start, _ = self.indication
            point_out(c, target, self.time - start, self.game.pointer, gesture=triple_t.point_at)
        draw_instrument(
            c,
            s.mode,
            reading,
            self.game.now,
            powered=s.powered,
            scope_unlocked=self.number >= 16,
            scale=s.scale,
            frozen=s.frozen,
            logged=s.logged,
            pointer=self.game.pointer,
            select_mode=s.select,
            cycle_scale=s.cycle_scale,
            toggle_freeze=s.freeze,
        )
        self.draw_controls()
        self.coach(reading, legend)

    def draw_controls(self):
        """Offer probe and supply controls or the logged reading, plus the next action."""
        c, s = self.c, self.session
        if s.logged:
            c.box((18, 620, 905, 42), PANEL, EDGE)
            c.text("RECORDED", 35, 632, 15, MINT, True)
            self.draw_history(196, 631)
        else:
            c.button((18, 620, 128, 40), "Clear tips", s.clear)
            c.button((156, 620, 128, 40), "Swap tips", s.swap)
            if s.rig.gap:
                link = "Open link" if s.linked else "Close link"
                pair = " to ".join(s.rig.gap.replace("-", "−"))
                c.button((294, 620, 216, 40), f"{link}   {pair}", s.link, GOLD, INK)
            if s.task.hz:
                c.button((294, 620, 216, 40), f"Generator   {s.frequency:,} Hz  >", s.generator, GOLD, INK)

            def name(h):
                """Prefer the test point's label over the raw hole address on its strip."""
                return next(
                    (p.replace("-", "−") for p in "+-" + s.rig.points if strip(pad(p)) == strip(h)),
                    address(h).split(" / ")[-1],
                )

            if s.black and not s.frozen and not (s.powered and s.mode == "mA"):
                for x, color, tip, tint in ((524, "red", s.red, "#ffaba0"), (731, "black", s.black, FOAM)):
                    selected = s.moving == color
                    caption = "Cancel move" if selected else f"Move {color}   ·   {name(tip)}"
                    c.button(
                        (x, 620, 192, 40),
                        caption,
                        partial(s.move_tip, color),
                        MINT if selected else TILE,
                        INK if selected else tint,
                    )
            else:
                c.text("Red", 544, 631, 16, "#ff9284")
                c.text(name(s.red) if s.red else "Place first", 587, 631, 16, WHITE)
                c.text("Black", 720, 631, 16, FOAM)
                c.text(name(s.black) if s.black else "Place next", 777, 631, 16, WHITE)
        c.box((938, 591, 324, 105), PANEL, EDGE)
        stars(c, 1000, 615, 14, self.rating)
        c.text("1 hint used" if self.hints == 1 else f"{self.hints} hints used", 1089, 606, 16, WHITE)
        caption = "Show hint again" if s.tried_hint else "Ask for a hint   ·   −1 star"
        if not s.logged:
            c.button((951, 639, 298, 41), caption, self.hint, GOLD, INK)
        else:
            center(c, "Reading logged", (1100, 658), 18, MINT, True)
        caption, action = self.next_action()
        c.button((938, 710, 324, 57), caption, action, MINT, INK)

    def draw_history(self, x, y):
        """Lay out the recorded measurements in task order."""
        for i, value in enumerate(self.session.history, 1):
            self.c.text(f"{i}.   {value}", x, y, 17, WHITE)
            x += 318

    def coach(self, reading, legend):
        """Show the guide's feedback and explain the current animation."""
        c, s = self.c, self.session
        c.box((18, 676, 905, 92), PANEL, EDGE)
        rooftop.window(c, (24, 682, 106, 80), self.game.now)
        triple_t.portrait(c, 77, 758, 72, self.game.now, pointing=bool(s.message))
        c.text(triple_t.NAME.upper(), 145, 688, 14, SUN, True)
        if self.drafts.error:
            c.text("Autosave failed. Keep the game open to preserve this lab.", 345, 687, 16, GOLD)
        elif legend:
            color, label = legend
            image = font(15).render(label, True, color)
            rect = image.get_rect(midright=(897, 697))
            c.screen.blit(spark(color, 6), (rect.left - 36, 678))
            c.screen.blit(image, rect)
        text, color = s.lab.intro, WHITE
        if s.red and not s.black:
            text = s.probe_prompt()
        if reading and not reading.error:
            text = "Choose Log reading to check it. Move one tip to compare points, or click the board to start a new pair."
            if s.mode == "mA":
                text = "Log the reading or power down to move the current probes."
            if s.mode == "Scope":
                text = "Hover over the trace to read time and voltage. Each square is 1 V high. Change ms/div to see more or less time."
            if s.frozen:
                text = "The trace is held. Log your measurement or press Resume to make adjustments."
        if s.previous and s.task.mode == "mA" and (s.mode != "mA" or not s.red):
            text = f"Last reading  {s.history[-1]}.  {s.guidance()}"
        elif reading and reading.error:
            text, color = reading.error, GOLD
        elif s.previous and (
            not s.red or s.settings() == {**s.previous[-1], "frozen": False, "tried_hint": False}
        ):
            text = "Last reading  " + s.history[-1] + ".  " + s.lab.tasks[s.index - 1].takeaway
        if s.moving:
            fixed = "black" if s.moving == "red" else "red"
            text, color = (
                f"Click a new hole for {s.moving}. The {fixed} tip stays in place. Press Esc to cancel.",
                WHITE,
            )
        if s.message:
            text, color = s.message, SUN
        if s.logged:
            text, color = s.task.takeaway, MINT
        wrap(c, text, (145, 711, 757, 51), 17, color)

    def draw_guide(self):
        """Render the field guide for the lab instruments."""
        c, s = self.c, self.session
        rooftop.frame(c, (166, 73, 948, 635), 872, 118)
        c.text("FIELD GUIDE", 200, 105, 24, SUN, True)
        c.button((907, 98, 171, 41), "Back to bench", self.guide, MINT, INK)
        rooftop.window(c, (200, 151, 207, 112), self.game.now)
        triple_t.portrait(c, 303, 255, 96, self.game.now, pointing=True)
        wrap(c, s.lab.intro, (433, 167, 644, 101), 19)
        rows = [
            (
                "PROBES",
                "Click red first, then black. Hover to see which holes share a connection. Use Move red or Move black to change one tip. Right-click to clear both.",
            ),
            (
                "V",
                "Measure a voltage difference with power on. Red reads relative to black. Leave the circuit intact and touch opposite ends of a part.",
            ),
            (
                "Ω",
                "Turn power off. The meter sends a small test current through every connected path. A display of OL means there's no path. 1 kΩ is 1,000 Ω.",
            ),
            (
                "mA",
                "Power off, open the link and choose mA. Replace the link with the two tips, then switch on. Never use mA across the supply. 1 mA is 0.001 A.",
            ),
        ]
        if self.number >= 16:
            rows[-2:] = [
                (
                    "SCOPE",
                    "Put red on the signal and black on ground. Hover over the trace for time and voltage. Vpp is the difference between the highest and lowest voltages.",
                ),
                (
                    "ms/div",
                    "Ten grid squares span the screen. At 0.1 ms per square, you see 1 ms in total. Freeze holds the trace. Choose Resume to change the settings.",
                ),
            ]
        for i, (mode, text) in enumerate(rows):
            y = 280 + i * 100
            c.box((200, y, 878, 89), NIGHT, EDGE)
            center(c, mode, (280, y + 44), 16, CYAN, True)
            wrap(c, text, (365, y + 13, 688, 69), 17)

    def draw_question(self):
        """Present the comparison choices alongside the recorded measurements."""
        c, s = self.c, self.session
        q = s.lab.question
        rooftop.frame(c, (150, 144, 980, 484), 1087, 191)
        c.text("LAB NOTES", 192, 180, 22, SUN, True)
        c.button((706, 171, 213, 40), "< Review reading", self.review)
        c.box((193, 239, 894, 56), NIGHT, EDGE)
        self.draw_history(231, 257)
        center(c, q.prompt, (640, 346), 21, WHITE)
        for i, option in enumerate(q.options):
            c.button((193 + 304 * i, 393, 286, 54), option, partial(self.answer, i), MINT, INK)
        rooftop.window(c, (193, 474, 194, 120), self.game.now)
        triple_t.portrait(c, 290, 585, 100, self.game.now, pointing=True)
        wrap(
            c,
            s.message
            or "Use your measurements to decide. Try as many times as you like. A guess won't cost a star.",
            (410, 500, 646, 91),
            19,
            SUN if s.message else WHITE,
        )

    def draw_win(self):
        """Animate the earned stars and offer the next unlocked destination."""
        n, s = self.number, self.session
        notes = {
            5: "Next up, measure resistance with the supply off.",
            10: "Time to put the meter in the current path!",
            15: "You've unlocked the oscilloscope!",
            20: "Meter Bay complete! You tested a working low-pass filter.",
        }
        draw_victory(
            self,
            f"Lab {n}  /  {s.lab.title}",
            notes.get(n, "Measurements complete. Nice work!"),
            readings=len(s.history),
            guide=triple_t.NAME,
        )
        victory_button(self.c, 356, "Map", self.leave)
        victory_button(self.c, 509, "Replay", partial(self.request_entry, n))
        if n == len(LABS):
            victory_button(self.c, 662, "Finish Meter Bay", self.leave, primary=True)
        else:
            victory_button(self.c, 662, f"Lab {n + 1}   >", partial(self.request_entry, n + 1), primary=True)
        self.c.targets.append((self.c.screen.get_rect(), self.skip))
