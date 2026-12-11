"""Play Meter Bay through the same controls and breadboard contacts as a player."""

import json
import os
import tempfile
import unittest
from math import hypot, tau
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, font
from battery_quest.common.wiring import hole
from battery_quest.island.island_board import point
from battery_quest.island.island_entry import ENTER
from battery_quest.meter_bay import triple_t
from battery_quest.meter_bay.bench_board import connected_pads, pad
from battery_quest.meter_bay.bench_drafts import LabDrafts
from battery_quest.meter_bay.bench_instruments import GRID, PANEL, POWER_SWITCH, scope_sample
from battery_quest.meter_bay.bench_lessons import DMM_LESSONS, SCOPE_LESSON
from battery_quest.meter_bay.field_guide import ASK_TRIPLE_T, BACK_TO_BENCH, REPLAY_DEMO, STEP_SECONDS
from battery_quest.planner.breadboard import load_catalog
from battery_quest.workbench.game import Workbench

BUTTONS = {
    "move_red": (620, 640),
    "move_black": (820, 640),
    "power": POWER_SWITCH.center,
    "swap": (220, 640),
    "link": (399, 640),
    "generator": (399, 640),
    "Ω": (1100, 279),
    "mA": (1195, 279),
    "scope": (1200, 110),
    "scale": (1031, 463),
    "freeze": (1175, 463),
    "e16": point(hole(0, 15, 4)),  # A free hole in B's strip.
}
LOG_OR_NEXT = (1100, 738)
ANSWERS = {5: 0, 10: 1, 15: 2, 17: 0, 18: 1, 20: 2}


def filter_peak(hz):
    """Compute the expected peak voltage of the lab's 1 kΩ, 100 nF low-pass filter."""
    return 2 / hypot(1, tau * hz * 1000 * 100e-9)


# Click sequences and independent expectations: unit, DC value, optional peak and frequency.
# Lab 3 uses the return pad C instead of the rail. Lab 8 probes the other parallel branch.
LAB_RUNS = (
    (("+ -", "V", 5),),
    (("A B", "V", 5), ("swap", "V", -5)),
    (("e16 C", "V", 2.5),),
    (("A B", "V", 1.25), ("B C", "V", 3.75)),
    (("A -", "V", 5), ("B -", "V", 1.25)),
    (("power Ω B A", "Ω", 1000),),
    (("power Ω B C", "Ω", 2200), ("A C", "Ω", 3200)),
    (("power Ω D E", "Ω", 500),),
    (("power Ω B C", "Ω", 1000), ("A C", "Ω", 2000)),
    (("power Ω A C", "Ω", 5700), ("B C", "Ω", 4700)),
    (("mA + A power", "mA", 5),),
    (("power link mA + A power", "mA", 2.5),),
    (("A C", "V", 5), ("power link mA C - power", "mA", 2.5)),
    (("power link mA A D power", "mA", 2.5),),
    (("power Ω A B", "Ω", 2000 / 3), ("link mA + A power", "mA", 7.5)),
    (("scope A - freeze", "V", 2.5, 2, 1000),),
    (("scope A - scale freeze", "V", 2.5, 2, 500),),
    (("A -", "V", 2.5), ("scope", "V", 2.5, 2, 1000)),
    (("scope A -", "V", 2.5, 2, 1000), ("B -", "V", 1.25, 1, 1000)),
    (
        ("scope B - scale scale freeze", "V", 2.5, filter_peak(100), 100),
        ("generator scale scale scale freeze", "V", 2.5, filter_peak(2000), 2000),
    ),
)


class MeterBayPlay(unittest.TestCase):
    """Drive the measurement lessons through the on-screen controls."""

    @classmethod
    def setUpClass(cls):
        """Create the shared display and load the catalog for simulated clicks."""
        pg.init()
        font.cache_clear()
        cls.surface = pg.display.set_mode(SIZE)
        cls.catalog = load_catalog()

    @classmethod
    def tearDownClass(cls):
        """Release cached fonts and shut down the test display."""
        font.cache_clear()
        pg.quit()

    def click(self, pos, *, dismiss_dialogue=True):
        """Reach the next control, dismissing any guide visit before a bench action."""
        self.app.advance(0.032)
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        self.app.draw()
        if dismiss_dialogue:
            self.dismiss_dialogue()
        for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(event, pos=pos, button=1))

    def dismiss_dialogue(self):
        """Skip a visible guide visit and refresh the newly exposed controls."""
        if self.app.campaign and self.app.campaign.hint_visit:
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
            self.app.advance(0.7)
            self.app.draw()

    def click_stop(self, index):
        """Select a lab marker and press Play when its popup is available."""
        view = self.game.map_view
        view.reveal(index)
        self.click(view.point(index))
        if self.game.entry:
            self.click(ENTER.center)

    def ask_hint(self):
        """Read the bench hint in place and wait for Triple T to walk away."""
        self.click((1095, 657))
        self.app.draw()
        self.assertEqual((self.game.mode, self.game.bay.screen), ("bay", "bench"))
        self.assertEqual(self.game.hint_visit.guide, triple_t.NAME)
        self.assertEqual(self.game.hint_visit.lines[0], self.game.bay.session.message)
        self.app.advance(0.8)
        self.click((1118, 719), dismiss_dialogue=False)
        self.app.advance(0.7)
        self.assertIsNone(self.game.hint_visit)

    def open_bay(self, directory):
        """Start the workbench with isolated saves and navigate to the Meter Bay map."""
        self.app = Workbench(self.surface, self.catalog, Path(directory))
        self.app.settings.update(confirm_entry=False, entry_animation=False)
        self.click((310, 584))
        self.click((850, 35))
        self.game = self.app.campaign
        self.assertEqual((self.game.mode, self.game.world), ("map", 3))
        self.assertEqual(self.game.guide, "Triple T")
        return self.game.bay

    def test_triple_t_walks_in_and_explains_the_reading_before_lab_can_finish(self):
        """Give the briefing and takeaway the same focused entrance as a hint."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            self.click_stop(1)
            self.app.draw()
            visit = self.game.hint_visit
            self.assertEqual((visit.guide, visit.lines), (triple_t.NAME, DMM_LESSONS["V"]))
            self.assertTrue(visit.entering)
            self.dismiss_dialogue()
            for name in "+-":
                self.click(point(pad(name)))
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.session.history, ["5.00 V"])
            # A second input in the same frame cannot skip the takeaway and finish.
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN, mod=0))
            self.assertEqual(bay.screen, "bench")
            with patch.object(triple_t, "hint_pose", wraps=triple_t.hint_pose) as pose:
                self.app.draw()
                visit = self.game.hint_visit
                self.assertEqual(visit.lines, (bay.session.task.takeaway,))
                self.assertTrue(pose.call_args.args[2])  # Walking.
                self.app.advance(0.8)
                self.app.draw()
                self.assertTrue(pose.call_args.args[4])  # Speaking.
            board_point = (500, 210)
            self.assertLess(sum(self.surface.get_at(board_point)[:3]), sum(visit.board.get_at(board_point)[:3]))
            self.click((1118, 719), dismiss_dialogue=False)
            self.app.advance(0.7)
            self.assertIsNone(self.game.hint_visit)
            self.click(LOG_OR_NEXT)
            self.assertEqual((bay.screen, bay.best), ("win", {1: 3}))

    def test_dmm_walkthroughs_replay_from_the_field_guide(self):
        """Open each mode's teaching dialogue without changing the bench setup or hint cost."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            self.click_stop(1)
            self.click(point(pad("+")))
            settings = bay.session.settings()
            self.click((845, 40))
            for i, mode in enumerate(("V", "Ω", "mA"), 1):
                with self.subTest(mode=mode):
                    self.click((200 + i * 281, 145))
                    self.click(ASK_TRIPLE_T.center)
                    self.app.draw()
                    self.assertEqual(self.game.hint_visit.lines, DMM_LESSONS[mode])
                    self.dismiss_dialogue()
                    self.assertEqual(bay.screen, "guide")
            self.click(BACK_TO_BENCH.center)
            self.assertEqual(bay.screen, "bench")
            self.assertEqual(bay.session.settings(), settings)
            self.assertEqual(bay.session.hints, 0)

    def test_field_guide_illustrates_connections_without_changing_the_lab(self):
        """Animate the probes and verify the slide readings in reduced motion."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            self.click_stop(1)
            session = bay.session.settings()
            self.click((845, 40))
            guide = bay.field_guide
            self.app.draw()
            self.assertIsNone(guide.example.red)
            self.app.advance(0.75)
            self.app.draw()
            self.assertEqual(guide.example.red, pad("+"))
            self.assertIsNone(guide.example.black)
            self.app.advance(STEP_SECONDS)
            self.app.draw()
            self.assertEqual(guide.example.black, pad("-"))
            self.assertEqual(guide.example.read().value, 5)

            self.game.c.reduced_motion = True
            for i, expected in enumerate((5, 2.5, 1000, 5)):
                self.click((200 + i * 281, 145))
                for _ in guide.slides[i].steps[1:]:
                    self.click(REPLAY_DEMO.center)
                self.app.draw()
                self.assertAlmostEqual(guide.example.read().value, expected)
            self.click(BACK_TO_BENCH.center)
            self.assertEqual(bay.session.settings(), session)
            self.assertEqual((bay.session.history, bay.session.hints), ([], 0))

    def test_first_scope_tutorial_guides_real_controls_and_explains_the_logged_wave(self):
        """Walk through the first trace on the live bench and replay the tutorial."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.best.update(dict.fromkeys(range(1, 16), 3))
            self.click_stop(16)
            self.app.draw()
            visit = self.game.hint_visit
            self.assertEqual((visit.guide, visit.lines), (triple_t.NAME, SCOPE_LESSON))
            self.assertTrue(visit.entering)
            self.dismiss_dialogue()
            self.assertIn("choosing Scope", bay.first_scope_step()[0])

            self.click((845, 40))
            self.click((1076, 145))
            self.click(ASK_TRIPLE_T.center)
            self.app.draw()
            self.assertEqual(self.game.hint_visit.lines, SCOPE_LESSON)
            self.dismiss_dialogue()
            self.click(BACK_TO_BENCH.center)
            self.click(BUTTONS["scope"])
            self.assertIn("red tip on A", bay.first_scope_step()[0])
            self.click(point(pad("A")))
            self.assertIn("black tip", bay.first_scope_step()[0])
            self.click(point(pad("-")))
            self.assertIn("Freeze", bay.first_scope_step()[0])
            self.click(BUTTONS["freeze"])
            self.assertIn("Log reading", bay.first_scope_step()[0])
            self.click(LOG_OR_NEXT)
            self.app.draw()
            self.assertEqual(bay.session.history, ["4.00 Vpp  ·  1000 Hz"])
            details = self.game.hint_visit.lines
            self.assertIn("0.50 V at the bottom and 4.50 V at the top", details[0])
            self.assertIn("One full repeat takes 1 ms", details[1])
            self.assertIn("sine wave", details[2])
            self.dismiss_dialogue()
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.screen, "win")

    def test_one_probe_move_preserves_reference_and_reopens_at_last_real_contact(self):
        """Keep the reference probe fixed and restore only committed tip positions."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            self.click_stop(1)
            s = bay.session
            self.click(point(pad("A")))
            self.click(point(pad("+")))
            self.click(LOG_OR_NEXT)
            self.assertIn("jumper", s.message)
            before = bay.drafts.path.read_bytes()
            self.click(BUTTONS["move_black"])
            self.assertEqual(s.next_pad(), "-")
            self.click(point(pad("A")))
            self.assertIn("holds red", s.message)
            self.click(LOG_OR_NEXT)
            self.assertFalse(s.logged)
            self.assertEqual(before, bay.drafts.path.read_bytes())
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
            self.assertEqual(self.game.mode, "bay")
            self.assertIsNone(s.moving)
            self.click(BUTTONS["move_black"])
            self.click(point(pad("B")))
            self.assertEqual((s.red, s.black), (pad("A"), pad("B")))
            self.click(BUTTONS["move_red"])
            self.assertEqual(s.next_pad(), "+")
            self.click(point(pad("+")))
            self.click(BUTTONS["move_black"])
            bay = self.open_bay(directory)
            self.click_stop(1)
            s = bay.session
            self.assertEqual((s.red, s.black, s.moving), (pad("+"), pad("B"), None))
            self.click(LOG_OR_NEXT)
            self.assertEqual(s.history, ["5.00 V"])
            self.assertEqual(s.hints, 0)

    def test_voltage_feedback_fixes_setup_before_pointing_to_probes(self):
        """Ask for the link and supply before marking a misplaced lead."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 13), 3)), encoding="utf-8")
            bay = self.open_bay(directory)
            self.click_stop(13)
            s = bay.session
            self.click(BUTTONS["power"])
            self.click(BUTTONS["link"])
            self.click(point(pad("+")))
            self.click(point(pad("B")))
            self.assertFalse(s.linked or s.powered)

            with patch("battery_quest.meter_bay.meter_bay.wrap") as notes:
                self.app.draw()
            self.assertIn("Close the link", notes.call_args.args[1])
            self.click(LOG_OR_NEXT)
            self.assertTrue(s.message.startswith("Close the link"))
            self.assertIsNone(bay.indication)
            self.click(BUTTONS["power"])
            self.click(LOG_OR_NEXT)
            self.assertIn("switch the circuit supply off", s.message.lower())
            self.assertIsNone(bay.indication)

            self.click(BUTTONS["power"])
            self.click(BUTTONS["link"])
            self.click(LOG_OR_NEXT)
            self.assertIn("power switch", s.message)
            self.assertIsNone(bay.indication)

            self.click(BUTTONS["power"])
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.indication[0], point(pad("B")))
            self.assertFalse(s.logged)
            self.click(point(pad("A")))
            self.click(point(pad("C")))
            self.click(LOG_OR_NEXT)
            self.assertEqual(s.history, ["5.00 V"])
            self.assertEqual(s.hints, 0)

    def test_follow_up_current_coach_tracks_open_links_and_mode_after_a_restart(self):
        """Match the resumed coach prompt to the link position and meter mode."""
        def coach():
            """Capture the instruction rendered in the bench's coaching panel."""
            with patch("battery_quest.meter_bay.meter_bay.wrap") as lines:
                self.app.draw()
            return lines.call_args.args[1]

        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 15), 3)))
            bay = self.open_bay(directory)
            for n, first, second, expected in (
                (13, "A C", "C-", "2.50 mA"),
                (15, "power link Ω A B", "+A", "7.50 mA"),
            ):
                with self.subTest(lab=n):
                    self.click_stop(n)
                    for token in first.split():
                        self.click(BUTTONS[token] if token in BUTTONS else point(pad(token)))
                    self.click(LOG_OR_NEXT)
                    self.click(LOG_OR_NEXT)
                    if n == 13:
                        self.assertIn("Switch off", coach())
                        self.click(BUTTONS["power"])
                        self.assertIn("open the link", coach())
                        self.click(BUTTONS["link"])
                    self.assertFalse(bay.session.linked)
                    self.assertIn("Select mA", coach())
                    bay = self.open_bay(directory)
                    self.click_stop(n)
                    self.assertIn(bay.session.history[0], coach())
                    self.assertIn("Select mA", coach())
                    self.click(BUTTONS["mA"])
                    self.assertIn("dashed gap", coach())
                    self.click(BUTTONS["link"])
                    self.assertIn("open the link", coach())
                    self.click(BUTTONS["link"])
                    for name in second:
                        self.click(point(pad(name)))
                    self.assertIn("Turn power on", coach())
                    self.click(BUTTONS["power"])
                    self.click(LOG_OR_NEXT)
                    self.assertEqual(bay.session.history[-1], expected)
                    self.assertEqual(bay.session.hints, 0)
                    self.click((64, 38))

    def test_current_gap_tracks_open_links_and_protects_live_probes(self):
        """Follow the open jumper and block live ammeter probe moves."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.best = dict.fromkeys(range(1, 14), 3)
            bay.choose(14)
            s = bay.session
            self.assertEqual(connected_pads(s, pad("D")), ["+", "A", "D"])
            self.click(BUTTONS["power"])
            self.click(BUTTONS["link"])
            self.assertEqual(connected_pads(s, pad("D")), ["D"])
            self.assertEqual(connected_pads(s, hole(0, 6, 4)), ["+", "A"])
            self.assertEqual(connected_pads(s, hole(0, 4, 5)), [])
            self.click(point(pad("D")))
            self.click(point(pad("A")))
            self.click(BUTTONS["mA"])
            self.assertIn("negative", s.read().error)
            self.click(BUTTONS["swap"])
            self.click(BUTTONS["power"])
            self.click(BUTTONS["move_red"])
            self.click(point(pad("B")))
            self.assertIsNone(s.moving)
            self.assertEqual((s.red, s.black), (pad("A"), pad("D")))
            self.click(LOG_OR_NEXT)
            self.assertEqual(s.history, ["2.50 mA"])

    def test_scope_does_not_recommend_swapping_to_a_floating_signal(self):
        """Avoid recommending a polarity swap that would leave the signal floating."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.best = dict.fromkeys(range(1, 16), 3)
            bay.choose(16)
            s = bay.session
            self.click(BUTTONS["scope"])
            self.click(point(pad("-")))
            self.click(point(hole(0, 9, 3)))
            self.click(LOG_OR_NEXT)
            self.assertIn("unused", s.message)
            self.click(BUTTONS["move_red"])
            self.click(point(pad("A")))
            self.click(BUTTONS["move_black"])
            self.click(point(pad("-")))
            self.click(BUTTONS["freeze"])
            self.click(BUTTONS["move_red"])
            self.assertIsNone(s.moving)
            self.assertTrue(s.frozen)
            self.click(LOG_OR_NEXT)
            self.assertTrue(s.logged)

    def test_guide_resume_faults_and_best_score(self):
        """Exercise the guide and fault recovery while preserving the best saved rating."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            self.click_stop(1)
            self.click((845, 40))
            self.assertEqual(bay.screen, "guide")
            self.click(point(pad("+")))
            self.assertIsNone(bay.session.red)
            self.click(BACK_TO_BENCH.center)
            self.click(point(pad("-")))
            self.click(point(pad("+")))
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.indication[0], point(pad("-")))
            self.assertEqual(bay.rating, 3)
            self.ask_hint()
            self.assertIsNone(bay.indication)
            self.ask_hint()
            self.assertEqual(bay.rating, 2)
            self.click((64, 38))
            self.assertEqual(self.game.mode, "map")
            self.click_stop(1)
            self.assertEqual(bay.session.red, pad("-"))
            self.click(BUTTONS["swap"])
            self.click(LOG_OR_NEXT)
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.best, {1: 2})
            for use_hint in (False, True):
                self.click((640, 665))  # Start over
                self.assertEqual(self.game.entry.verb, "Restart")
                self.click(ENTER.center)
                if use_hint:
                    self.ask_hint()
                self.click(point(pad("+")))
                self.click(point(pad("-")))
                self.click(LOG_OR_NEXT)
                self.click(LOG_OR_NEXT)
                self.assertEqual(bay.best, {1: 3})
            self.assertEqual(self.open_bay(directory).best, {1: 3})

    def test_voltage_and_resistance_mark_the_unconnected_lead(self):
        """Point to the floating lead even when the other lead is on a wrong net."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.best = dict.fromkeys(range(1, 7), 3)
            floating = hole(0, 5, 4)
            for lab, mode, start, target, label in (
                (1, "V", "-", "+-", "5.00 V"),
                (7, "Ω", "A", "BC", "2.20 kΩ"),
            ):
                with self.subTest(mode=mode):
                    bay.choose(lab)
                    s = bay.session
                    if mode == "Ω":
                        self.click(BUTTONS["power"])
                        self.click(BUTTONS[mode])
                    self.click(point(pad(start)))
                    self.click(point(floating))
                    self.click(LOG_OR_NEXT)
                    self.assertIn("black tip", s.message)
                    self.assertEqual(bay.indication[0], point(floating))
                    self.assertFalse(s.logged)

                    self.click(BUTTONS["swap"])
                    self.click(LOG_OR_NEXT)
                    self.assertIn("red tip", s.message)
                    self.assertEqual(bay.indication[0], point(floating))
                    for color, name in zip(("red", "black"), target, strict=True):
                        if getattr(s, color) != pad(name):
                            self.click(BUTTONS[f"move_{color}"])
                            self.click(point(pad(name)))
                    self.click(LOG_OR_NEXT)
                    self.assertEqual(s.history, [label])
                    self.assertEqual(s.hints, 0)

    def test_ammeter_explains_the_actual_wiring_fault_before_power_on(self):
        """Diagnose the specific probe error before allowing current to flow."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.best = dict.fromkeys(range(1, 12), 3)
            bay.choose(12)
            s = bay.session
            for action in ("power", "link", "mA"):
                self.click(BUTTONS[action])
            for red, black, feedback in (
                (pad("+"), pad("B"), "Short"),  # B is wired to the negative rail.
                (pad("A"), pad("B"), "bypasses a resistor"),
                (pad("A"), hole(0, 6, 4), "same strip"),
                (hole(0, 5, 4), pad("A"), "red tip"),
                (pad("A"), hole(0, 5, 4), "black tip"),
                (pad("B"), hole(0, 5, 4), "black tip"),
            ):
                with self.subTest(fault=feedback):
                    self.click(point(red))
                    self.click(point(black))
                    warning = s.read().error
                    self.assertIn(feedback, warning)
                    self.click(BUTTONS["power"])
                    self.assertFalse(s.powered)
                    self.assertEqual(s.message, warning)
                    self.click(LOG_OR_NEXT)
                    self.assertFalse(s.logged)
                    self.assertEqual(s.message, warning)
                    if feedback in ("red tip", "black tip"):
                        self.assertEqual(bay.indication[0], point(red if feedback == "red tip" else black))
                    self.assertEqual(s.hints, 0)
            self.click(point(pad("+")))
            self.click(point(pad("A")))
            self.click(BUTTONS["power"])
            self.click(LOG_OR_NEXT)
            self.assertEqual(s.history, ["2.50 mA"])

    def test_campaign_returns_to_an_unfinished_lab_after_home_or_relaunch(self):
        """Keep the chosen lab in view and restore its probe when the player resumes."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            self.click_stop(1)
            self.click(point(pad("+")))
            self.assertIn(1, bay.drafts.entries)
            self.click((64, 38))
            self.click((1195, 34))
            self.assertEqual(self.app.view, "home")
            self.click((310, 584))
            self.assertEqual((self.game.mode, self.game.world, bay.focus), ("map", 3, 1))

            self.app = Workbench(self.surface, self.catalog, Path(directory))
            self.app.settings["entry_animation"] = False
            self.app.launch()
            self.game = self.app.campaign
            bay = self.game.bay
            self.assertEqual((self.app.view, self.game.mode, self.game.world, bay.focus), ("island", "map", 3, 1))
            self.click_stop(1)
            self.assertEqual((bay.session.red, bay.session.black), (pad("+"), None))

            self.game.begin(0)
            self.game.place_all()
            self.game.drafts.save(self.game)
            self.app = Workbench(self.surface, self.catalog, Path(directory))
            self.app.launch()
            self.assertEqual((self.app.campaign.world, self.app.campaign.focus), (0, 0))
            self.assertIn(1, self.app.campaign.bay.drafts.entries)

    def test_resume_two_labs_after_switching_and_reopening(self):
        """Restore each lab's independent probe setup across navigation and relaunch."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            self.click_stop(1)
            self.assertFalse(bay.drafts.path.exists())
            for pos in (point(pad("+")), point(pad("-")), LOG_OR_NEXT, LOG_OR_NEXT, (790, 618)):
                self.click(pos)
            for pos in (point(pad("A")), point(pad("B")), LOG_OR_NEXT, LOG_OR_NEXT):
                self.click(pos)
            self.ask_hint()
            self.click((64, 38))
            self.click_stop(1)
            self.click(point(pad("-")))
            self.click((64, 38))
            self.click_stop(2)
            self.assertEqual(bay.session.history, ["5.00 V"])
            bay = self.open_bay(directory)
            self.assertEqual(set(bay.drafts.entries), {1, 2})
            self.click_stop(2)
            s = bay.session
            self.assertEqual((s.number, s.index, s.red, s.black), (2, 1, pad("A"), pad("B")))
            self.assertTrue(s.tried_hint)
            self.ask_hint()
            self.assertEqual(bay.rating, 2)
            self.click(BUTTONS["swap"])
            self.click(LOG_OR_NEXT)
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.best, {1: 3, 2: 2})
            bay = self.open_bay(directory)
            self.assertEqual(set(bay.drafts.entries), {1})
            self.click((1113, 680))
            self.assertEqual((self.game.mode, bay.focus), ("map", 1))
            self.click_stop(1)
            self.assertEqual((bay.number, bay.session.red, bay.session.black), (1, pad("-"), None))

    def test_quit_saves_a_meter_bay_win_even_if_draft_cleanup_needs_another_retry(self):
        """Keep the lab open on a failed write and retry only what is still pending."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            self.click_stop(1)
            for pos in (point(pad("+")), point(pad("-")), LOG_OR_NEXT):
                self.click(pos)
            self.dismiss_dialogue()
            replace = Path.replace
            blocked = bay.path
            writes = []

            def deny_write(path, target):
                writes.append(target)
                if target == blocked:
                    raise PermissionError
                return replace(path, target)

            with patch.object(Path, "replace", deny_write):
                self.click(LOG_OR_NEXT)
                self.assertEqual((bay.screen, bay.best[1]), ("win", 3))
                self.assertFalse(bay.path.exists())
                self.app.event(pg.event.Event(pg.QUIT))
                self.assertTrue(self.app.running and self.app.quit_open)
                self.click((819, 434))
                self.assertTrue(self.app.running and self.app.quit_open)
                self.assertIn("Meter Bay", self.app.quit_error)

                blocked = bay.drafts.path
                self.click((819, 434))
                self.assertTrue(self.app.running and self.app.quit_open)
                self.assertEqual(json.loads(bay.path.read_text()), {"1": 3})

                blocked = None
                writes.clear()
                self.click((819, 434))
                self.assertFalse(self.app.running)
                self.assertEqual(writes, [bay.drafts.path])

            bay = self.open_bay(directory)
            self.assertEqual(bay.best, {1: 3})
            self.assertFalse(bay.drafts.entries)

    def test_failed_score_save_preserves_the_quiz_until_retry(self):
        """Keep the quiz draft until the winning score reaches disk."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 5), 3)))
            bay = self.open_bay(directory)
            self.click_stop(5)
            self.ask_hint()
            for steps, *_ in LAB_RUNS[4]:
                for token in steps.split():
                    self.click(point(pad(token)))
                self.click(LOG_OR_NEXT)
                self.click(LOG_OR_NEXT)
            history = bay.session.history
            saved = bay.drafts.path.read_bytes()
            replace = Path.replace

            def fail_score(path, target):
                """Deny the score file replacement while allowing draft writes."""
                if target == bay.path:
                    raise PermissionError
                return replace(path, target)

            with patch.object(Path, "replace", fail_score):
                self.click((336, 420))
                self.assertTrue(bay.save_error)
                self.click((45, 325))
                self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
                self.assertEqual(bay.drafts.path.read_bytes(), saved)
                bay = self.open_bay(directory)
                self.click_stop(5)
                self.assertEqual((bay.screen, bay.session.history, bay.rating), ("question", history, 2))
                self.click((336, 420))
            start = bay.win_started
            self.click((870, 717))
            self.assertFalse(bay.save_error)
            self.assertEqual((bay.screen, bay.win_started), ("win", start))
            bay = self.open_bay(directory)
            self.assertEqual(bay.best[5], 2)
            self.assertFalse(bay.drafts.entries)

    def test_later_readings_wait_for_their_prerequisites_after_a_score_write_failure(self):
        """Hide later drafts until their prerequisite scores have been saved."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            replace = Path.replace

            def fail_score(path, target):
                """Simulate unavailable score storage without blocking later draft saves."""
                if target == bay.path:
                    raise PermissionError
                return replace(path, target)

            self.click_stop(1)
            with patch.object(Path, "replace", fail_score):
                for n in (1, 2, 3):
                    if n == 3:
                        self.ask_hint()
                    for i, (steps, *_) in enumerate(LAB_RUNS[n - 1]):
                        if i:
                            self.click(LOG_OR_NEXT)
                        for token in steps.split():
                            self.click(BUTTONS[token] if token in BUTTONS else point(pad(token)))
                        self.click(LOG_OR_NEXT)
                    self.assertTrue(bay.session.logged)
                    if n < 3:
                        self.click(LOG_OR_NEXT)
                        self.click((790, 618))
            bay = self.open_bay(directory)
            self.assertEqual(set(bay.drafts.entries), {1})
            self.click_stop(3)
            self.assertEqual((bay.current, self.game.mode), (1, "map"))
            self.click_stop(1)
            self.click(LOG_OR_NEXT)
            self.assertEqual(set(bay.drafts.entries), {2})
            saved = json.loads(bay.drafts.path.read_text())
            self.assertEqual(set(saved), {"1", "2", "3"})
            self.assertTrue(saved["1"]["completed"])
            bay = self.open_bay(directory)
            self.click_stop(2)
            self.assertEqual(bay.session.history, ["5.00 V", "-5.00 V"])
            self.click(LOG_OR_NEXT)
            self.click((790, 618))
            self.assertEqual((bay.number, bay.session.history, bay.rating), (3, ["2.50 V"], 2))
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.best, {1: 3, 2: 3, 3: 2})
            self.assertFalse(self.open_bay(directory).drafts.entries)

    def test_retry_draft_cleanup_does_not_rewrite_the_saved_score(self):
        """Retry only the draft removal after the score has already been saved."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            self.click_stop(1)
            for pos in (point(pad("+")), point(pad("-")), LOG_OR_NEXT):
                self.click(pos)
            replace = Path.replace
            writes = []

            def fail_cleanup(path, target):
                """Track write order and fail the first draft cleanup attempt."""
                writes.append(target)
                if target == bay.drafts.path and len(writes) == 2:
                    raise PermissionError
                return replace(path, target)

            with patch.object(Path, "replace", fail_cleanup):
                self.click(LOG_OR_NEXT)
                self.assertTrue(bay.save_error)
                self.assertEqual(json.loads(bay.path.read_text()), {"1": 3})
                self.click((870, 717))
                self.assertFalse(bay.save_error)
                self.assertEqual(writes, [bay.path, bay.drafts.path, bay.drafts.path])
            self.assertFalse(self.open_bay(directory).drafts.entries)

    def test_filter_lab_freeze_question_and_hint_cost_survive_restart(self):
        """Resume a frozen filter measurement and quiz with the original hint cost."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 20), 3)))
            bay = self.open_bay(directory)
            self.click_stop(20)
            for steps, *_ in LAB_RUNS[19]:
                self.ask_hint()
                for token in steps.split():
                    self.click(BUTTONS[token] if token in BUTTONS else point(pad(token)))
                original = bay.session.settings()
                bay = self.open_bay(directory)
                self.click_stop(20)
                self.assertEqual(bay.session.settings(), original)
                self.assertTrue(bay.session.frozen)
                self.click(LOG_OR_NEXT)
                self.click(LOG_OR_NEXT)
            self.assertEqual(bay.screen, "question")
            history = bay.session.history
            bay = self.open_bay(directory)
            self.click_stop(20)
            self.assertEqual(bay.screen, "question")
            self.assertEqual(bay.session.history, history)
            self.assertEqual(bay.rating, 1)
            self.click((336, 420))
            self.assertTrue(bay.session.message)
            self.app.draw()
            self.assertEqual(self.game.hint_visit.lines, (bay.session.lab.question.clue,))
            self.click((812, 191))
            self.assertEqual(bay.screen, "bench")
            self.assertTrue(bay.session.logged)
            self.assertFalse(bay.session.message)
            self.assertEqual(bay.session.history, history)
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.screen, "question")
            self.click((944, 420))
            self.assertEqual(bay.best[20], 1)
            self.assertFalse(self.open_bay(directory).drafts.entries)

    def test_scope_explains_reversed_tips_and_preserves_hint_after_correction(self):
        """Retain hint costs after fixing the scope reference and logging the trace."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 16), 3)))
            bay = self.open_bay(directory)
            self.click_stop(16)
            s = bay.session
            self.app.draw()
            self.dismiss_dialogue()
            power_controls = [rect for rect, action in bay.c.targets if action == s.power]
            self.assertEqual(power_controls, [POWER_SWITCH])
            self.assertTrue(PANEL.contains(power_controls[0]))
            self.click(BUTTONS["scope"])
            self.click(point(pad("-")))
            self.click(point(pad("A")))
            self.click(LOG_OR_NEXT)
            self.assertIn("Swap tips", s.message)
            self.assertEqual(bay.indication[0], point(s.black))
            self.click(BUTTONS["freeze"])
            self.assertFalse(s.frozen)
            self.assertIn("Swap tips", s.message)
            self.click(BUTTONS["swap"])
            self.click(BUTTONS["power"])
            self.click(BUTTONS["freeze"])
            self.assertIn("power on", s.message)
            self.click(BUTTONS["power"])
            self.ask_hint()
            self.assertIn("Freeze", s.message)
            self.click(BUTTONS["freeze"])
            bay = self.open_bay(directory)
            self.click_stop(16)
            self.assertEqual(bay.rating, 2)
            self.assertTrue(bay.session.frozen)
            self.click(LOG_OR_NEXT)
            self.assertTrue(bay.session.logged)
            self.app.draw()
            self.dismiss_dialogue()
            for key in ("scope", "power", "scale", "freeze"):
                self.assertFalse(any(rect.collidepoint(BUTTONS[key]) for rect, _ in bay.c.targets))

    def test_inspect_a_wave_while_frozen_and_after_logging(self):
        """Explain a frozen trace that needs adjustment and preserve state when inspecting it."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.best = dict.fromkeys(range(1, 17), 3)
            bay.choose(17)
            s = bay.session
            for pos in (BUTTONS["scope"], point(pad("A")), point(pad("-")), BUTTONS["freeze"]):
                self.click(pos)
            self.assertTrue(s.frozen)
            self.assertFalse(s.message)
            with patch("battery_quest.meter_bay.meter_bay.wrap") as lines:
                self.app.draw()
            note = lines.call_args.args[1]
            self.assertIn("Resume", note)
            self.assertIn("ms/div", note)
            self.click(LOG_OR_NEXT)
            self.assertIn("Resume", s.message)
            self.assertIn("ms/div", s.message)
            for action in ("freeze", "scale", "freeze"):
                self.click(BUTTONS[action])
            with patch("battery_quest.meter_bay.meter_bay.wrap") as lines:
                self.app.draw()
            self.assertIn("Trace frozen. Log the reading", lines.call_args.args[1])
            self.ask_hint()
            self.assertEqual(s.hints, 0)
            self.assertIn("Log reading", s.message)
            for logged in (False, True):
                if logged:
                    self.click(LOG_OR_NEXT)
                    self.app.draw()
                    self.dismiss_dialogue()
                self.assertEqual(s.logged, logged)
                saved = s.settings()
                for i, value in enumerate((2.5, 4.5, 2.5, 0.5, 2.5)):
                    dx = i * GRID.width // 4
                    ms, volts = scope_sample(s.read(), s.scale, dx)
                    self.assertAlmostEqual(ms, i / 2)
                    self.assertAlmostEqual(volts, value)
                    pos = (GRID.left + dx, GRID.centery)
                    self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
                    self.app.draw()
                    self.assertEqual(s.settings(), saved)
                    self.assertEqual(self.surface.get_at(pos)[:3], pg.Color("#ffc572")[:3])

    def test_damaged_or_unsafe_entries_do_not_affect_other_labs_or_unlocks(self):
        """Isolate bad draft entries from valid attempts and earned progress."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 12), 3)))
            bay = self.open_bay(directory)
            self.click_stop(12)
            for token in ("power", "link", "mA"):
                self.click(BUTTONS[token])
            self.click(point(pad("+")))
            self.click(point(pad("-")))
            records = json.loads(bay.drafts.path.read_text())
            records["12"]["steps"][0]["powered"] = True
            self.click((64, 38))
            self.click_stop(1)
            self.click(point(pad("+")))
            first = json.loads(bay.drafts.path.read_text())["1"]
            records.update({"1": first, "2": {**first, "phase": "logged"}, "3": None, "13": first})
            bay.drafts.path.write_text(json.dumps(records))
            bay = self.open_bay(directory)
            self.assertEqual(set(bay.drafts.entries), {1})
            self.assertEqual(bay.current, 12)
            self.click_stop(12)
            self.assertEqual(bay.session.mode, "V")
            self.assertIsNone(bay.session.red)

    def test_meter_bay_first_finish_points_to_tutorial_and_keeps_lab_replay(self):
        """Keep lab replay available when the final destination is the tutorial."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 21), 1)))
            bay = self.open_bay(directory)
            self.click_stop(20)
            self.assertEqual((self.game.mode, bay.number, bay.screen), ("bay", 20, "bench"))
            self.click((64, 38))
            self.click((1100, 645))
            self.assertEqual((self.game.mode, self.game.world, self.game.focus), ("map", 0, 0))
            self.click_stop(0)
            self.assertEqual((self.game.mode, self.game.number), ("story", 0))
            self.assertFalse(self.game.sandbox_unlocked)

    def test_completed_lab_replays_with_saved_probes(self):
        """Repeat a measurement from the same setup immediately and after relaunch."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text('{"1":3}')
            bay = self.open_bay(directory)
            self.click_stop(2)
            for steps, *_ in LAB_RUNS[1]:
                for token in steps.split():
                    self.click(BUTTONS[token] if token in BUTTONS else point(pad(token)))
                self.click(LOG_OR_NEXT)
                self.click(LOG_OR_NEXT)
            self.assertEqual(bay.screen, "win")
            setup = bay.session.settings()
            for reopen in (False, True):
                if reopen:
                    bay = self.open_bay(directory)
                    self.click_stop(2)
                else:
                    self.click((576, 617))
                self.assertEqual((bay.screen, bay.session.logged), ("bench", False))
                self.assertEqual(bay.session.settings(), setup)
                self.assertEqual(bay.session.history, ["5.00 V"])
                self.assertAlmostEqual(bay.session.read().value, -5)
                self.click(LOG_OR_NEXT)
                self.click(LOG_OR_NEXT)
                self.assertEqual(bay.screen, "win")
                self.assertEqual(bay.best[2], 3)

    def test_all_labs_and_reload(self):
        """Complete all twenty labs through the UI and reload their three-star scores."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        bay = self.open_bay(temp.name)
        self.click_stop(20)
        self.assertEqual((self.game.mode, bay.current), ("map", 1))
        self.click_stop(1)
        total = 0
        for number, runs in enumerate(LAB_RUNS, 1):
            with self.subTest(lab=number):
                self.assertEqual((bay.number, bay.screen, bay.current), (number, "bench", number))
                session = bay.session
                for index, (steps, unit, value, *wave) in enumerate(runs):
                    self.assertEqual(session.index, index)
                    for token in steps.split():
                        self.click(BUTTONS[token] if token in BUTTONS else point(pad(token)))
                    reading = session.read()
                    self.assertIsNotNone(reading)
                    self.assertFalse(reading.error, reading.error)
                    self.assertEqual(reading.unit, unit)
                    self.assertAlmostEqual(reading.value, value)
                    if wave:
                        self.assertEqual(session.mode, "Scope")
                        self.assertAlmostEqual(reading.amplitude, wave[0])
                        self.assertEqual(reading.frequency, wave[1])
                    self.click(LOG_OR_NEXT)
                    self.assertTrue(session.logged, session.message)
                    self.assertEqual(len(session.history), index + 1)
                    resumed, phase = LabDrafts(bay.drafts.path, number).open(number)
                    self.assertEqual(phase, "bench")
                    self.assertEqual(resumed.settings(), session.settings())
                    self.assertEqual(resumed.history, session.history)
                    total += 1
                    self.click(LOG_OR_NEXT)
                if number in ANSWERS:
                    self.assertEqual(bay.screen, "question")
                    answer = ANSWERS[number]
                    self.click((336 + 304 * ((answer + 1) % 3), 420))
                    self.assertEqual(bay.screen, "question")
                    self.assertTrue(session.message)
                    self.assertNotIn(number, bay.best)
                    self.click((336 + 304 * answer, 420))
                self.assertEqual((bay.screen, bay.best.get(number)), ("win", 3))
                self.assertFalse(bay.save_error)
                self.click((790, 618))

        self.assertEqual(total, 31)
        self.assertEqual((self.game.mode, self.game.world), ("map", 3))
        self.assertFalse(self.game.path.exists())
        self.assertFalse(self.app.save_path.exists())
        restored = self.open_bay(temp.name)
        self.assertEqual(restored.best, dict.fromkeys(range(1, 21), 3))
        self.assertEqual(restored.current, 20)
