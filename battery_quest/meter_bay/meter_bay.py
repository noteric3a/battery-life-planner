"""A measurement campaign with its own progress, inside the Signal Island event loop."""

import json
from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE, font
from battery_quest.common.wiring import strip
from battery_quest.island.island_art import FOAM, SUN, center, point_out, wrap
from battery_quest.island.island_board import BOARD, address, point
from battery_quest.island.island_map import MapView
from battery_quest.island.island_progress import record_win, retry_save
from battery_quest.island.island_pulse import spark
from battery_quest.island.island_victory import REVEAL, draw_victory, victory_button
from battery_quest.meter_bay import rooftop, triple_t
from battery_quest.meter_bay.bench_board import contact, draw_bench, pad
from battery_quest.meter_bay.bench_drafts import LabDrafts, snapshot
from battery_quest.meter_bay.bench_instruments import MODES, POWER_SWITCH, SCOPE_FREEZE, SCOPE_SELECT, draw_instrument
from battery_quest.meter_bay.bench_lessons import DMM_LESSONS, LABS, SCOPE_LESSON
from battery_quest.meter_bay.bench_map import STOPS, draw_bay_map
from battery_quest.meter_bay.bench_session import Experiment
from battery_quest.meter_bay.rooftop import CYAN, EDGE, NIGHT, PANEL, PINK

LOG_READING = pg.Rect(938, 710, 324, 57)


def scope_explanation(reading):
    """Read back the actual swing, time and average of a recorded trace."""
    offset, amplitude, hz = reading.value, reading.amplitude, reading.frequency
    if not amplitude or not hz:
        return (f"I see a flat line at {offset:.2f} V. The voltage holds steady, so its swing is 0 V.",)
    return (
        f"I read {offset - amplitude:.2f} V at the bottom and {offset + amplitude:.2f} V at the top. "
        f"That makes {2 * amplitude:.2f} V peak to peak around a {offset:.2f} V average.",
        f"I count {hz:,g} repeats every second. One full repeat takes {1000 / hz:g} ms.",
    )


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
        self.map_view = MapView(STOPS)
        self.focus = self.current
        self.number = None
        self.screen = "bench"
        self.pending_dialogue = None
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
            self.map_view,
            LABS,
            self.best,
            self.focus,
            self.current,
            resume,
            self.request_entry,
            self.focus_lab,
            self.game.now,
            self.game.draw_destination,
        )

    def leave(self):
        """Retry pending saves and return to the Meter Bay map."""
        retry_save(self)
        self.session.cancel_move()
        self.game.mode = "map"
        self.game.visit(3)

    def request_entry(self, n, *, restart=False):
        """Preview a lab using the same entry controls as the story levels."""
        self.game.request_entry(n, bay=True, restart=restart)

    def focus_lab(self, n):
        """Reveal a lab on the map so the player can select its marker."""
        self.focus = n
        self.map_view.reveal(n)
        self.c.targets.clear()

    def choose(self, n, *, restart=False):
        """Open an unlocked lab, retaining the active attempt when reselected."""
        retry_save(self)
        self.focus = n
        self.c.targets.clear()
        if n > self.current:
            return
        self.game.world = 3
        self.game.mode = "bay"
        if n == self.number and not restart:
            if self.screen == "win":
                # Repeat the last reading with the same probes and instrument.
                self.screen = "bench"
                del self.session.history[self.session.index :]
                self.session.message = ""
            return
        self.number = n
        if restart:
            self.session, self.screen = Experiment(n), "bench"
            self.drafts.save(self.session, self.screen)
        else:
            self.session, self.screen = self.drafts.open(n)
        self.indication = None
        if restart or n not in self.drafts.entries:
            if self.session.lab.meter_intro:
                self.teach_meter(self.session.task.mode)
            else:
                self.speak("Lab briefing", self.session.lab.intro)

    def win(self):
        """Record the completion, start the star reveal and unlock the next draft."""
        self.screen = "win"
        self.win_started = self.time
        self.focus = self.number
        if self.number < len(LABS):
            self.focus += 1
        record_win(self, snapshot(self.session, "bench"))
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
        """Explain the recorded reading or flag a misplaced probe for another try."""
        s = self.session
        if s.logged:
            return
        s.log()
        self.indication = None
        if s.logged:
            details = scope_explanation(s.read()) if s.mode == "Scope" else ()
            self.speak("Reading logged", *details, s.task.takeaway)
            return
        if s.moving or not s.black or s.mode != s.task.mode or s.matches(s.task.pair):
            return
        if s.setup_correction():
            return
        reading = s.read()
        if reading.fault_tip:
            suspect = s.red if reading.fault_tip == "red" else s.black
        elif s.mode == "Scope" and s.net(s.black) != s.net("-"):
            suspect = s.black
        else:
            # Either end can close the ammeter gap. Teach polarity once current flows.
            reversible = s.mode == "Ω" or (s.mode == "mA" and not s.powered)
            valid_red = s.task.pair if reversible else s.task.pair[:1]
            suspect = s.black if s.net(s.red) in map(s.net, valid_red) else s.red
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
        self.speak("Try again", question.clue)

    def guide(self):
        """Toggle the field guide and cancel any pending probe move."""
        self.session.cancel_move()
        self.screen = "guide" if self.screen == "bench" else "bench"

    def hint(self):
        """Ask the experiment for the next step and present it through the guide."""
        self.session.hint()
        self.indication = None
        self.speak("Hint", self.session.message)

    def teach_meter(self, mode):
        """Let Triple T introduce or replay the selected instrument guide."""
        if mode == "Scope":
            self.speak("Oscilloscope", *SCOPE_LESSON)
        else:
            self.speak("DMM", *DMM_LESSONS[mode])

    def speak(self, title, *lines):
        """Queue dialogue so the guide appears over the freshly drawn bench or notes."""
        self.pending_dialogue = title, lines

    def skip(self):
        """Advance the victory animation to its final frame."""
        self.win_started = self.time - REVEAL

    def event(self, event):
        """Dispatch input and save unfinished work after key presses or clicks."""
        if self.pending_dialogue:
            return  # Wait for the visit to capture the updated screen.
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
        else:
            self.draw_measurement()
        if self.pending_dialogue:
            self.game.show_hint(*self.pending_dialogue)
            self.pending_dialogue = None
            self.game.hint_visit.draw()

    def draw_measurement(self):
        """Draw the live board and instruments underneath any pending dialogue."""
        c, s = self.c, self.session
        c.screen.fill(NIGHT)
        c.box((18, 66, 905, 2), EDGE)
        c.box((18, 66, 99, 2), PINK)
        c.box((779, 66, 144, 2), CYAN)
        c.button((18, 18, 99, 40), "< Map", self.leave)
        c.text(f"METER BAY  {self.number:02}/{len(LABS)}", 137, 28, 16, CYAN, True)
        c.text(s.lab.title, 440, 24, 22, SUN, True)
        c.button((779, 18, 144, 40), "Field guide", self.guide)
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
            toggle_power=s.power,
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
        count = "1 hint used" if self.hints == 1 else f"{self.hints} hints used"
        center(c, count, (1100, 615), 16, WHITE)
        caption = "Show hint again" if s.tried_hint else "Ask for a hint"
        if not s.logged:
            c.button((951, 639, 298, 41), caption, self.hint, GOLD, INK)
        else:
            center(c, "Reading logged", (1100, 658), 18, MINT, True)
        caption, action = self.next_action()
        c.button(LOG_READING, caption, action, MINT, INK)

    def draw_history(self, x, y):
        """Lay out the recorded measurements in task order."""
        for i, value in enumerate(self.session.history, 1):
            self.c.text(f"{i}.   {value}", x, y, 17, WHITE)
            x += 318

    def coach(self, reading, legend):
        """Keep bench instructions and measurement notes available during play."""
        c, s = self.c, self.session
        c.box((18, 676, 905, 92), PANEL, EDGE)
        c.text("BENCH NOTES", 35, 688, 14, FOAM, True)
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
            if s.frozen:
                text = "Trace is frozen. I can log it right here. Press Resume if you need to adjust the scope."
            elif s.mode == "V":
                volts = round(reading.value, 2)
                if volts:
                    direction = "higher" if volts > 0 else "lower"
                    text = f"I read red {abs(volts):.2f} V {direction} than black. Press Log reading to check the pair."
                else:
                    text = "I read 0.00 V. My tips show no voltage difference. Press Log reading to check the pair."
            elif s.mode == "Ω":
                text = "I read the resistance of all paths between my tips. kΩ means thousands of ohms."
            elif s.mode == "mA":
                text = "I read current through my meter in thousandths of an amp. Power off before moving a tip."
            else:
                text = "One volt per square up the screen. I use ms/div to set the time across it."
        if s.previous and s.task.mode == "mA" and (s.mode != "mA" or not s.red):
            text = f"Last reading  {s.history[-1]}.  {s.guidance()}"
        elif correction := s.setup_correction():
            text, color = correction, GOLD
        elif reading and reading.error:
            text, color = reading.error, GOLD
        elif s.previous and (
            not s.red or s.settings() == {**s.previous[-1], "frozen": False, "tried_hint": False}
        ):
            text = "Last reading  " + s.history[-1] + ".  " + s.lab.tasks[s.index - 1].takeaway
        if s.frozen and not s.logged and (correction := s.guidance(reading)):
            text, color = correction, GOLD
        if s.moving:
            fixed = "black" if s.moving == "red" else "red"
            text, color = (
                f"I’m keeping {fixed} parked. Move {s.moving} to a new hole, or press Esc to cancel.",
                WHITE,
            )
        if s.message:
            text, color = s.message, SUN
        if s.logged:
            text, color = s.task.takeaway, MINT
        elif self.number == 16:
            instruction, focus = self.first_scope_step()
            if not s.message:
                text, color = instruction, WHITE
            if focus:
                pg.draw.rect(c.screen, GOLD, focus.inflate(6, 6), 2, border_radius=4)
        wrap(c, text, (35, 711, 867, 51), 17, color)

    def first_scope_step(self):
        """Coach the next real control or probe placement during the first trace."""
        s = self.session
        if s.mode != "Scope":
            return "I start by choosing Scope on the instrument.", SCOPE_SELECT
        if not s.powered:
            return "I switch on the circuit supply so there's a signal to see.", POWER_SWITCH
        if not s.red:
            return "I place the red tip on A to pick up the signal.", None
        if not s.black:
            return "I place the black tip on the blue − rail for the 0 V reference.", None
        if not s.matches(s.task.pair):
            return "I need red on signal A and black on the blue − rail. I can move one tip at a time.", None
        if not s.frozen:
            return "I can hover along the trace to read time and volts. I press Freeze when I'm ready to log it.", SCOPE_FREEZE
        return "I have a frozen trace. I choose Log reading to record the swing and frequency.", LOG_READING

    def draw_guide(self):
        """Render the field guide for the lab instruments."""
        c, s = self.c, self.session
        rooftop.frame(c, (166, 73, 948, 635), 872, 118)
        c.text("FIELD GUIDE", 200, 105, 24, SUN, True)
        c.button((907, 98, 171, 41), "Back to bench", self.guide, MINT, INK)
        rooftop.window(c, (200, 151, 207, 112), self.game.now)
        if not self.pending_dialogue:
            triple_t.portrait(c, 303, 255, 96, self.game.now, pointing=True)
        wrap(c, s.lab.intro, (433, 157, 644, 60), 19)
        modes = [(mode, f"{name} ({mode})") for mode, name in MODES.items()]
        if self.number >= 16:
            modes.append(("Scope", "Scope tutorial"))
        width = 645 // len(modes)
        for i, (mode, name) in enumerate(modes):
            c.button((433 + i * width, 224, width - 15, 36), name, partial(self.teach_meter, mode))
        rows = [
            (
                "PROBES",
                "Red first, then black. I hover to check a strip. Use Move red or Move black for one tip, or right-click to clear both.",
            ),
            (
                "V",
                "V mode. Power stays on. I put a tip at each end of the part with the circuit intact. The meter reads red relative to black.",
            ),
            (
                "Ω",
                "Power off for Ω. I let the meter send its own test current through the connected paths. OL means the path is open. 1 kΩ is 1,000 Ω.",
            ),
            (
                "mA",
                "Power off. Open the link. I put the mA meter in the gap, then switch on. Across the supply I use V. 1 mA is 0.001 A.",
            ),
        ]
        if self.number >= 16:
            rows[-2:] = [
                (
                    "SCOPE",
                    "Red on signal, black on ground. I hover to read time and volts. For Vpp I take the lowest voltage away from the highest.",
                ),
                (
                    "ms/div",
                    "Ten squares across. At 0.1 ms per square I get 1 ms on the screen. Freeze holds the trace. Resume lets me change settings.",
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
        if not self.pending_dialogue:
            triple_t.portrait(c, 290, 585, 100, self.game.now, pointing=True)
        wrap(
            c,
            s.message
            or "I start with the measurements on the bench. Take another look if you need to. I keep your stars while you work.",
            (410, 500, 646, 91),
            19,
            SUN if s.message else WHITE,
        )

    def draw_win(self):
        """Animate the earned stars and offer the next unlocked destination."""
        n, s = self.number, self.session
        notes = {
            5: "I’ll switch the supply off for our next job, measuring resistance.",
            10: "I’m ready to put the meter in the current path. We’ll power down first.",
            15: "I’ve got the scope ready for you. Let’s see what the signal does over time.",
            20: "I’d sign off on that filter. That’s every lab in Meter Bay.",
        }
        draw_victory(
            self,
            f"Lab {n}  /  {s.lab.title}",
            notes.get(n, "I’ve got the readings I needed. Good work."),
            readings=len(s.history),
            guide=triple_t.NAME,
        )
        victory_button(self.c, 356, "Map", self.leave)
        victory_button(self.c, 509, "Replay", partial(self.request_entry, n))
        self.c.button((362, 650, 555, 30), "Start over", partial(self.request_entry, n, restart=True))
        if n == len(LABS):
            victory_button(self.c, 662, "Finish Meter Bay", self.leave, primary=True)
        else:
            victory_button(self.c, 662, f"Lab {n + 1}   >", partial(self.request_entry, n + 1), primary=True)
        self.c.targets.append((self.c.screen.get_rect(), self.skip))
