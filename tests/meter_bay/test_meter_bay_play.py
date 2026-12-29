"""Play Meter Bay through the same controls and breadboard contacts as a player."""

import json
import os
import tempfile
import unittest
from math import hypot, sin, tau
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import GOLD, MINT, SIZE, font
from battery_quest.island.island_art import FOAM, point_out
from battery_quest.common.wiring import hole
from battery_quest.island.island_board import RAIL_PADS, point
from battery_quest.island.island_entry import CANCEL, ENTER, START_OVER
from battery_quest.meter_bay import (
    bench_board, bench_instruments, bench_keys, bench_map, cargo_camera, display_voltage, dock_polarity, filter_tuning,
    pedal_resistors, power_audit, receiver_calibration, recorder_feed, sensor_cartridge, sensor_check, triple_t,
)
from battery_quest.meter_bay.bench_board import connected_pads, pad
from battery_quest.meter_bay.bench_compare import LILAC, REFERENCE, comparison
from battery_quest.meter_bay.bench_demo import HIGH, TRY
from battery_quest.meter_bay.bench_drafts import LabDrafts, restore, snapshot
from battery_quest.workbench.preferences import MAP_GEAR
from battery_quest.meter_bay.bench_instruments import (
    GRID, MODE_KEYS, PANEL, POWER_SWITCH, SCOPE_FREEZE, SCOPE_LESS, SCOPE_MORE, crowded_trace, scope_gap,
    compact_value, scope_marks, scope_point, scope_sample,
)
from battery_quest.meter_bay.bench_lessons import DMM_LESSONS, LABS, SCOPE_LESSON
from battery_quest.meter_bay.meter_bay import (
    BACK_TO_BENCH, CLEAR_TIPS, GENERATOR, LINK, LOG_READING, MARK_TIME, MOVE_TIP, PEAK_BUTTONS, SWAP_TIPS,
)
from battery_quest.planner.breadboard import load_catalog
from battery_quest.workbench.game import Workbench
from battery_quest.workbench.board_workspace import (
    BENCH_HELP, BENCH_HINT, BENCH_LENS, BENCH_LOG, BENCH_VALUE, BIG_BENCH, FIELD_GUIDE, INSTRUMENT, LARGE,
)
from battery_quest.workbench.lab_help import hint_rect
from battery_quest.workbench.preferences import MAP_BAR
from battery_quest.workbench.probe_lens import connection
from battery_quest.workbench.scene_transition import SceneTransition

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
    "less": SCOPE_LESS.center,
    "freeze": (1175, 463),
    "e16": point(hole(0, 15, 4)),  # A free hole in B's strip.
}
LOG_OR_NEXT = (1100, 738)
ANSWERS = {5: 0}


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
        ("generator less less less freeze", "V", 2.5, filter_peak(2000), 2000),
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

    def key(self, key, mod=0, repeat=False):
        """Drive the current lab with no simulated pointer move."""
        self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=mod, repeat=repeat))
        self.app.advance(.28)
        self.app.draw()
        self.dismiss_dialogue()

    def start_lab(self, number):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        bay = self.open_bay(temp.name)
        bay.best = dict.fromkeys(range(1, number), 3)
        bay.drafts.unlock_through(number)
        self.click_stop(number)
        self.app.draw()
        self.dismiss_dialogue()
        return bay

    def report_sensor_fault(self, *, finish=True):
        """Complete the field report using a tap reading on the visible board."""
        bay = self.game.bay
        self.assertEqual(bay.screen, "sensor_check")
        for name in ("B", "-"):
            self.click(point(pad(name)))
        self.click(sensor_check.LOG.center)
        value = round(bay.sensor.bench.read().value, 2)
        self.assertIn(value, (2.5, 3.75))
        self.click(sensor_check.TAGS[0 if value > 2.5 else 1].center)
        self.assertTrue(bay.sensor.tagged)
        if finish:
            self.click(sensor_check.LOG.center)

    def test_off_target_tips_leave_resistors_values_and_rail_contacts_clear(self):
        rig = LABS[7].rig
        surface = pg.Surface(SIZE, pg.SRCALPHA)
        protected = list(RAIL_PADS.values())
        protected.append(bench_board.READOUT_BAND)
        for part in bench_board._mounts(rig):
            protected.extend([part.body, part.name.inflate(8, 2)])
        for key in "+-" + rig.points:
            x, y = point(pad(key))
            protected.append(pg.Rect(x - 12, y - 12, 25, 25))
        for col, row in ((12, 3), (27, -2), (10, 9), (10, 0), (9, 4), (12, 5)):
            tip = hole(0, col, row)
            for dx in (-1, 1):
                with self.subTest(tip=tip, direction=dx):
                    surface.fill(0)
                    pose = bench_board.grip_pose(rig, tip, dx)
                    bench_board._probe(surface, tip, dx < 0, False, pose)
                    self.assertTrue(surface.get_bounding_rect().collidepoint(point(tip)))
                    for box in protected:
                        self.assertFalse(surface.subsurface(box).get_bounding_rect().w, box)

    def test_guided_tip_move_follows_the_useful_net_without_lifting_both_leads(self):
        for n, setup, red, black, move, target in (
            (1, (), "+", "A", "black", "-"),
            (1, (), "-", "B", "red", "+"),
            (6, (pg.K_p, pg.K_2), "B", "-", "black", "A"),
            (14, (pg.K_p, pg.K_l, pg.K_3), "+", "E", "black", "D"),
            (16, (pg.K_4,), "A", "+", "black", "-"),
        ):
            with self.subTest(lab=n, move=move):
                bay = self.start_lab(n)
                s = bay.session
                for key in setup:
                    self.key(key)
                for name in (red, black):
                    self.click(point(pad(name)))
                self.key(pg.K_RETURN)
                self.assertFalse(s.logged)
                self.assertEqual(bay.probe_recovery(), MOVE_TIP[move])
                self.assertTrue(self.highlighted(MOVE_TIP[move]))
                old = s.settings()
                self.key(pg.K_TAB)
                self.assertEqual((s.moving, s.settings()), (move, old))
                self.key(pg.K_ESCAPE)
                self.assertEqual((s.moving, s.settings()), (None, old))
                self.key(pg.K_TAB)
                self.click(point(pad(target)))
                if n == 14:
                    self.key(pg.K_p)
                elif n == 16:
                    self.key(pg.K_SPACE)
                self.key(pg.K_RETURN)
                self.assertTrue(s.logged)
                self.assertEqual(s.hints, 0)

    def test_failed_first_reading_keeps_the_value_and_contact_letters_visible(self):
        bay = self.start_lab(1)
        self.key(pg.K_PLUS)
        self.key(pg.K_a)
        self.key(pg.K_RETURN)
        s = bay.session
        self.assertEqual(bay.indication[0], point(pad("A")))
        surface = pg.Surface(SIZE, pg.SRCALPHA)
        with patch.object(bay.c, "screen", surface):
            for age in (.25, .8, 1.4, 5):
                surface.fill(0)
                point_out(bay.c, bay.indication[0], age, (-1, -1), gesture=triple_t.point_at,
                          clearance=bench_board.guide_clearance(s))
                self.assertTrue(surface.get_bounding_rect().w)
                for contact, area in bench_board._protected(s.rig):
                    if contact == s.black:
                        # The error ring surrounds A. The central letter must stay clear.
                        area = area.inflate(-10, -10)
                    self.assertFalse(surface.subsurface(area).get_bounding_rect().w, area)

    def test_voltage_subtraction_keeps_reversed_levels_until_the_actual_swap(self):
        bay = self.start_lab(4)
        s = bay.session

        def terms():
            return bench_board.voltage_terms(s, s.read())

        self.key(pg.K_b)
        self.assertEqual(terms(), ("Red tip", "Black tip", "DC volts"))
        self.key(pg.K_a)
        self.key(pg.K_RETURN)
        self.assertFalse(s.logged)
        self.assertEqual(terms(), ("Red 3.75", "Black 5.00", "−1.25 V"))
        self.key(pg.K_TAB)
        self.assertEqual(terms(), ("Red 3.75", "Black 5.00", "−1.25 V"))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_s)
        self.assertEqual(terms(), ("Red 5.00", "Black 3.75", "1.25 V"))
        self.key(pg.K_RETURN)
        self.assertEqual(terms(), ("Red 5.00", "Black 3.75", "1.25 V"))
        self.key(pg.K_RETURN)
        self.click(point(hole(0, 15, 4)))  # A different hole on B's strip.
        self.key(pg.K_c)
        self.assertEqual(terms(), ("Red 3.75", "Black 0.00", "3.75 V"))
        self.assertEqual((s.hints, s.history), (0, ["1.25 V"]))
        self.key(pg.K_p)
        self.assertIsNone(terms())

    def test_voltage_explanation_stays_clear_of_hover_labels_and_leaves_with_scope(self):
        bay = self.start_lab(18)
        s = bay.session
        self.key(pg.K_a)
        self.key(pg.K_MINUS)
        self.assertEqual(bench_board.voltage_terms(s, s.read()), ("Red 2.50", "Black 0.00", "2.50 V"))
        # The longest supply legend leaves the least space for the subtraction.
        baseline = self.surface.subsurface((38, 379, 665, 28)).copy()
        for name in ("+", "-", "A", "B"):
            self.game.pointer = point(pad(name))
            self.app.draw()
            picture = self.surface.subsurface((38, 379, 665, 28))
            self.assertEqual(pg.image.tobytes(picture, "RGB"), pg.image.tobytes(baseline, "RGB"))
        self.key(pg.K_RETURN)
        self.assertIn("Next reading", self.bench_note())
        self.key(pg.K_4)
        self.assertEqual(s.mode, "V")
        self.key(pg.K_RETURN)
        self.assertIn("Select Scope", self.bench_note())
        self.key(pg.K_4)
        self.assertEqual(s.mode, "Scope")
        self.assertIsNone(bench_board.voltage_terms(s, s.read()))
        self.key(pg.K_BACKSPACE)
        self.assertNotIn("Next reading", self.bench_note())

    def test_second_reading_shows_the_saved_value_and_original_tips_during_a_move(self):
        bay = self.start_lab(5)
        for key in (pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_TAB, pg.K_b, pg.K_TAB):
            self.key(key)
        s = bay.session
        before = s.settings()
        self.assertEqual((s.moving, s.red), ("red", pad("B")))
        with patch.object(bay.c, "text", wraps=bay.c.text) as text:
            self.app.draw()
        header = {call.args[0] for call in text.call_args_list if 78 <= call.args[2] <= 148}
        self.assertTrue({"Saved", "Red A", "Black −", "5.00 V"}.issubset(header))
        self.assertEqual(s.settings(), before)
        self.assertEqual((s.history, s.hints, s.moving), (["5.00 V"], 0, "red"))

    def test_meter_keys_protect_pending_tips_and_advance_once(self):
        bay = self.start_lab(1)
        s = bay.session
        self.key(pg.K_F1)
        self.key(pg.K_a)
        self.key(pg.K_p)
        self.key(pg.K_F1)
        self.key(pg.K_p, repeat=True)
        self.key(pg.K_p, mod=pg.KMOD_CTRL)
        self.key(pg.K_EQUALS, mod=pg.KMOD_ALT | pg.KMOD_SHIFT)
        self.key(pg.K_f)  # This board has only A and B.
        self.key(pg.K_4)  # No scope switch here.
        self.assertEqual(s.settings(), s.initial)
        self.key(pg.K_KP2)
        self.assertIn("off", s.message)
        self.assertEqual(s.mode, "V")
        self.key(pg.K_p)
        self.key(pg.K_2)
        self.key(pg.K_p)
        self.assertEqual((s.mode, s.powered), ("Ω", False))
        self.key(pg.K_KP1)
        self.key(pg.K_p)
        self.key(pg.K_KP_MINUS)
        self.key(pg.K_EQUALS, mod=pg.KMOD_SHIFT)
        self.key(pg.K_RETURN)
        self.assertIn("reversed", s.message)
        self.key(pg.K_s)
        self.assertEqual((s.red, s.black), (pad("+"), pad("-")))
        old = s.settings()
        self.key(pg.K_TAB)
        self.key(pg.K_MINUS)
        self.assertIn("holds black", s.message)
        for key in (pg.K_p, pg.K_s, pg.K_2, pg.K_BACKSPACE, pg.K_RETURN):
            self.key(key)
            self.assertEqual((s.moving, s.settings(), s.logged), ("red", old, False))
        self.key(pg.K_TAB)
        self.assertEqual(s.moving, "black")
        self.key(pg.K_a)
        self.assertEqual(s.black, pad("A"))
        self.key(pg.K_TAB)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(s.moving)
        self.key(pg.K_BACKSPACE)
        self.assertIsNone(s.red)
        self.key(pg.K_KP_PLUS)
        self.key(pg.K_MINUS)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(s.history, ["5.00 V"])
        self.key(pg.K_RETURN, repeat=True)
        self.assertEqual(bay.screen, "bench")
        self.key(pg.K_RETURN)
        self.assertEqual(bay.best[1], 3)
        self.key(pg.K_SPACE)
        self.key(pg.K_RETURN)
        self.assertEqual((bay.number, bay.screen), (2, "bench"))

    def test_current_keys_respect_power_and_gap_guards(self):
        bay = self.start_lab(12)
        s = bay.session
        self.key(pg.K_l)
        self.assertTrue(s.linked)
        for key in (pg.K_p, pg.K_l, pg.K_KP3, pg.K_a, pg.K_PLUS, pg.K_p):
            self.key(key)
        self.assertAlmostEqual(s.read().value, -2.5)
        before = s.settings()
        for key in (pg.K_TAB, pg.K_s, pg.K_1, pg.K_BACKSPACE, pg.K_b, pg.K_l):
            self.key(key)
            self.assertEqual(s.settings(), before)
            self.assertIsNone(s.moving)
        self.key(pg.K_RETURN)
        self.assertFalse(s.logged)
        for key in (pg.K_p, pg.K_s, pg.K_p, pg.K_RETURN):
            self.key(key)
        self.assertEqual(s.history, ["2.50 mA"])

    def test_review_compares_real_probes_without_replacing_either_record(self):
        bay = self.start_lab(5)
        s = bay.session
        for key in (pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_TAB, pg.K_b, pg.K_RETURN, pg.K_RETURN):
            self.key(key)
        self.assertEqual(bay.screen, "question")
        before = s.settings(), s.history.copy(), s.previous.copy(), bay.hints
        self.key(pg.K_2)
        self.assertEqual(bay.last_choice, 1)
        self.click((428, 270))
        self.assertEqual((bay.screen, bay.displayed.red, bay.displayed.read().value), ("bench", pad("A"), 5))
        self.key(pg.K_p)
        self.click(point(pad("C")))
        self.assertEqual(bay.displayed.settings(), s.previous[0])
        self.click((730, 638))
        self.assertIs(bay.displayed, s)
        self.assertEqual((s.red, s.read().value), (pad("B"), 1.25))
        self.key(pg.K_LEFT)
        saved, phase = LabDrafts(bay.drafts.path, 5).open(5)
        self.assertEqual(phase, "bench")
        self.assertEqual((saved.settings(), saved.history, saved.previous, saved.hints), before)
        self.key(pg.K_RETURN)
        self.assertEqual(bay.screen, "question")
        self.assertIs(bay.displayed, s)
        self.assertEqual((s.settings(), s.history, s.previous, bay.hints), before)
        self.key(pg.K_KP1)
        self.report_sensor_fault()
        self.assertEqual(bay.best[5], 3)

    def test_sensor_question_draws_its_answers_before_accepting_them(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.check_sensor_question_handoff(steady)

    def check_sensor_question_handoff(self, steady):
        bay = self.window_lab(5)
        s = bay.session
        self.app.settings["reduced_motion"] = bay.c.reduced_motion = steady
        for key in (pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_TAB, pg.K_b, pg.K_RETURN):
            self.key(key)
        self.assertEqual(s.history, ["5.00 V", "1.25 V"])
        self.app.present(.65)
        before = s.settings(), s.history.copy(), s.previous.copy(), bay.hints
        saved_steps = bay.drafts.entries[5]["steps"]

        for key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_2, pg.K_KP1):
            for kind in (pg.KEYDOWN, pg.KEYUP):
                self.app.event(pg.event.Event(kind, key=key, mod=0, repeat=False))
        self.assertEqual((bay.screen, bay.last_choice, bay.pending_dialogue), ("question", None, None))
        self.assertNotIn(5, bay.best)
        self.assertEqual(bay.drafts.entries[5], {"phase": "question", "steps": saved_steps})

        target = pg.Rect(211, 393, 250, 54)
        answer = []
        draw = self.app.draw

        def draw_question():
            draw()
            answer.append(bay.c.screen.subsurface(target).copy())

        with patch.object(self.app, "draw", side_effect=draw_question):
            self.app.present(.018)
        expected, = answer
        outgoing = self.app.transition.outgoing
        if steady:
            self.assertIsNone(outgoing)
        else:
            self.assertEqual(outgoing.get_alpha(), 64)
            expected.blit(outgoing, (0, 0), target)
        self.assertEqual(pg.image.tobytes(bay.c.screen.subsurface(target), "RGB"),
                         pg.image.tobytes(expected, "RGB"))

        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(kind, pos=(640, 420), button=1))
        self.assertEqual((bay.last_choice, bay.pending_dialogue[0]), (1, "Try again"))
        self.app.draw()
        self.assertEqual(self.game.hint_visit.lines, (s.lab.question.clue,))
        self.dismiss_dialogue()
        # A batch of old notebook answers and Enter must stay with the painted notebook.
        for key in (pg.K_KP1, pg.K_2, pg.K_3, pg.K_PLUS, pg.K_MINUS, pg.K_RETURN, pg.K_KP_ENTER):
            for kind in (pg.KEYDOWN, pg.KEYUP):
                self.app.event(pg.event.Event(kind, key=key, mod=0, repeat=False))
        self.assertEqual(bay.screen, "sensor_check")
        self.assertIsNone(bay.sensor.drawn)
        self.assertIsNone(bay.sensor.bench.red)
        self.assertEqual(bay.sensor.note, "")
        self.assertIsNone(bay.sensor.witness)
        self.assertNotIn(5, bay.best)
        self.report_sensor_fault()
        self.assertEqual((bay.screen, bay.best[5]), ("win", 3))
        self.assertEqual((s.settings(), s.history, s.previous, bay.hints), before)
        self.assertNotIn("last_choice", bay.drafts.completed[5])

    def test_sensor_fixtures_show_the_same_parts_before_probing(self):
        upper_fault = bench_board._mounts(sensor_check.rig("B"))
        lower_fault = bench_board._mounts(sensor_check.rig("E"))
        self.assertEqual(len(upper_fault), 4)
        unknown = pg.image.tobytes(font(15, True).render("?", True, GOLD), "RGBA")
        for a, b in zip(upper_fault, lower_fault, strict=True):
            self.assertEqual((a.a, a.b, a.left, a.right, a.rect, a.name),
                             (b.a, b.b, b.left, b.right, b.rect, b.name))
            self.assertEqual(pg.image.tobytes(a.image, "RGBA"), pg.image.tobytes(b.image, "RGBA"))
            self.assertEqual(pg.image.tobytes(a.label, "RGBA"), pg.image.tobytes(b.label, "RGBA"))
        masked = [(part.a, part.b) for part in upper_fault if pg.image.tobytes(part.label, "RGBA") == unknown]
        self.assertEqual(masked, [("B", "A"), ("E", "F")])

    def test_sensor_settings_preserve_the_lifted_probe_and_block_queued_input(self):
        bay = self.window_lab(5)
        for key in (pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_TAB, pg.K_b,
                    pg.K_RETURN, pg.K_RETURN, pg.K_1, pg.K_b, pg.K_MINUS, pg.K_r):
            self.key(key)
        app, field = self.app, bay.sensor
        self.assertEqual((bay.screen, field.bench.moving), ("sensor_check", "red"))

        def saved():
            return field.bench.settings(), field.bench.moving, field.witness, bay.drafts.path.read_bytes()

        before = saved()
        self.assertFalse(app.settings["reduced_motion"])
        self.key(pg.K_F10)
        self.assertTrue(app.settings_open)
        self.assertIsNotNone(app.settings_scene)
        self.key(pg.K_SPACE)
        self.assertTrue(app.settings["reduced_motion"])
        self.assertTrue(bay.c.reduced_motion)
        self.assertEqual(saved(), before)

        for key in (pg.K_ESCAPE, pg.K_e, pg.K_RETURN, pg.K_KP_ENTER):
            for kind in (pg.KEYDOWN, pg.KEYUP):
                app.event(pg.event.Event(kind, key=key, mod=0, repeat=False))
        self.assertFalse(app.settings_open)
        self.assertEqual(saved(), before)
        self.assertNotIn(5, bay.best)

        app.present(.018)
        self.key(pg.K_e)
        self.assertIsNone(field.bench.moving)
        self.key(pg.K_RETURN)
        self.assertEqual(field.witness, (pad("E"), pad("-")))
        self.assertNotIn(5, bay.best)

    def test_sensor_field_test_requires_diagnostic_evidence_and_separate_finish_after_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 5), 3)))
            bay = self.open_bay(directory)
            self.click_stop(5)
            self.app.draw()
            self.dismiss_dialogue()
            for key in (pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_TAB, pg.K_b, pg.K_RETURN,
                        pg.K_RETURN, pg.K_2):
                self.key(key)
            old_question = bay.drafts.entries[5]
            self.assertEqual((old_question["phase"], old_question["last_choice"]), ("question", 1))
            self.assertNotIn("field_test", old_question)
            bay = self.open_bay(directory)
            self.click_stop(5)
            self.assertEqual((bay.screen, bay.last_choice, bay.current), ("question", 1, 5))
            self.assertEqual(bay.drafts.entries[5], old_question)
            self.app.draw()

            with patch.object(sensor_check, "choice", return_value="E"):
                self.key(pg.K_1)
            field = bay.sensor
            for key in (pg.K_PLUS, pg.K_MINUS, pg.K_RETURN, pg.K_1, pg.K_2):
                self.key(key)
            self.assertEqual(field.bench.read().value, 5)
            self.assertIsNone(field.witness)
            self.assertNotIn(5, bay.best)

            self.key(pg.K_BACKSPACE)
            spare_e = hole(0, 15, 9)
            self.click(point(spare_e))
            self.click(point(pad("B")))
            self.assertEqual((field.bench.red, field.bench.black), (spare_e, pad("B")))
            self.assertAlmostEqual(field.bench.read().value, 1.25)
            self.click(sensor_check.SWAP.center)
            self.assertAlmostEqual(field.bench.read().value, -1.25)
            self.key(pg.K_RETURN)
            self.assertEqual(field.witness, (pad("B"), spare_e))
            self.key(pg.K_1)
            self.assertFalse(field.tagged)

            for key in (pg.K_2, pg.K_RETURN, pg.K_KP_ENTER):
                for kind in (pg.KEYDOWN, pg.KEYUP):
                    self.app.event(pg.event.Event(kind, key=key, mod=0, repeat=False))
            self.assertTrue(field.tagged)
            self.assertEqual(bay.screen, "sensor_check")
            self.assertNotIn(5, bay.best)
            self.click(sensor_check.MAP.center)
            bay = self.open_bay(directory)
            self.assertEqual((self.game.mode, bay.current), ("map", 5))
            self.assertIn("Finish", bay.resume_info(5).action)
            self.click_stop(5)
            self.assertEqual(bay.screen, "sensor_check")
            self.assertEqual(bay.sensor.witness, (pad("B"), spare_e))
            self.assertTrue(bay.sensor.tagged)
            self.assertEqual(bay.session.history, ["5.00 V", "1.25 V"])
            self.assertEqual(bay.drafts.entries[5]["steps"], old_question["steps"])
            self.click(sensor_check.LOG.center)
            self.assertEqual((bay.screen, bay.best[5], bay.current), ("win", 3, 6))
            self.assertEqual(json.loads(bay.path.read_text())["5"], 3)

    def test_scope_inspect_waits_for_the_bench_and_reveals_first_mark_controls(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                bay = self.window_lab(17)
                app, s = self.app, bay.session
                app.settings["reduced_motion"] = bay.c.reduced_motion = steady
                for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_RIGHT, pg.K_SPACE, pg.K_RETURN,
                            pg.K_RETURN, pg.K_2):
                    self.key(key)
                self.assertEqual((bay.screen, bay.camera.ratio), ("cargo_camera", 2))
                self.assertEqual(s.history, ["4.00 Vpp  ·  500 Hz"])
                before = s.settings(), s.history.copy(), s.previous.copy(), s.hints
                saved_steps = bay.drafts.entries[17]["steps"]
                app.present(.65)

                def key_pair(key):
                    for kind in (pg.KEYDOWN, pg.KEYUP):
                        app.event(pg.event.Event(kind, key=key, mod=0, repeat=False))

                def click_target(pos):
                    for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                        app.event(pg.event.Event(kind, pos=pos, button=1))

                click_target(cargo_camera.READINGS.center)
                saved = bay.drafts.path.read_bytes()
                for key in (pg.K_KP_ENTER, pg.K_UP, pg.K_m, pg.K_ESCAPE):
                    key_pair(key)
                    self.assertEqual((self.game.mode, bay.screen, bay.camera.ratio), ("bay", "bench", 2))
                    self.assertIsNone(bay.scope_anchor)
                    self.assertIsNone(bay.scope_cursor)
                    self.assertEqual(bay.drafts.path.read_bytes(), saved)

                target = PEAK_BUTTONS[0]
                unshaded = []
                draw = app.draw

                def draw_bench():
                    draw()
                    unshaded.append(bay.c.screen.subsurface(target).copy())

                with patch.object(app, "draw", side_effect=draw_bench):
                    app.present(.018)
                expected, = unshaded
                outgoing = app.transition.outgoing
                if steady:
                    self.assertIsNone(outgoing)
                else:
                    self.assertEqual(outgoing.get_alpha(), 64)
                    expected.blit(outgoing, (0, 0), target)
                self.assertEqual(pg.image.tobytes(bay.c.screen.subsurface(target), "RGB"),
                                 pg.image.tobytes(expected, "RGB"))
                click_target(app.workspace.project(target.center))
                high = scope_marks(bay.displayed.read(), bay.displayed.scale)[0]
                self.assertEqual(bay.scope_cursor, high.pos)
                self.key(pg.K_m)
                self.assertEqual(bay.scope_anchor, high)
                self.key(pg.K_RETURN)
                self.assertEqual((bay.screen, bay.camera.ratio), ("cargo_camera", 2))
                camera = bay.camera
                for slot in camera.plan.target[:2]:
                    self.click((camera.x(slot), cargo_camera.ROW_TARGET))
                self.click(cargo_camera.DIAL[camera.plan.interval - 1].center)
                self.click(cargo_camera.TEST.center)
                self.click(cargo_camera.FINISH.center)
                self.assertEqual((bay.screen, bay.best[17]), ("win", 3))
                self.assertEqual((s.settings(), s.history, s.previous, s.hints), before)
                self.assertEqual(bay.drafts.completed[17]["steps"], saved_steps)

    def test_a_missed_answer_and_clue_survive_inspect_and_resume_until_a_win(self):
        bay = self.start_lab(5)
        for key in (pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_TAB, pg.K_b, pg.K_RETURN,
                    pg.K_RETURN, pg.K_2):
            self.key(key)
        before = bay.session.settings(), bay.session.history.copy(), bay.hints
        clue = bay.session.lab.question.clue
        self.assertIn("Last try", bay.resume_info(5).action)
        self.assertIn("B to C", bay.resume_info(5).action)
        saved, screen = LabDrafts(bay.drafts.path, 5).open(5)
        self.assertEqual((screen, saved.last_choice, saved.message), ("question", 1, clue))
        self.click((400, 270))
        self.assertEqual(bay.displayed.index, 0)
        self.assertIn(clue, self.bench_note())
        self.assertFalse(bay.session.message)
        saved, screen = LabDrafts(bay.drafts.path, 5).open(5)
        self.assertEqual((screen, saved.last_choice, saved.message), ("bench", 1, ""))
        self.key(pg.K_RETURN)
        self.assertEqual((bay.last_choice, bay.session.message), (1, clue))
        self.assertEqual((bay.session.settings(), bay.session.history, bay.hints), before)
        self.key(pg.K_1)
        self.report_sensor_fault()
        self.assertEqual(bay.best[5], 3)
        self.assertIsNone(bay.last_choice)
        self.assertNotIn("last_choice", bay.drafts.completed[5])

    def test_only_a_real_wrong_answer_on_a_finished_notebook_is_restorable(self):
        bay = self.start_lab(5)
        for key in (pg.K_a, pg.K_MINUS, pg.K_RETURN):
            self.key(key)
        incomplete = {**bay.drafts.entries[5], "last_choice": 1}
        self.assertIsNone(restore(5, incomplete)[0].last_choice)
        for key in (pg.K_RETURN, pg.K_TAB, pg.K_b, pg.K_RETURN, pg.K_RETURN):
            self.key(key)
        for choice in (False, True, "2", [], -1, 3, 0):
            data = {**bay.drafts.entries[5], "last_choice": choice}
            saved, screen = restore(5, data)
            self.assertEqual((screen, saved.last_choice, saved.message), ("question", None, ""))
            self.assertEqual(saved.history, bay.session.history)

    def test_saved_average_clears_with_a_bad_reference_and_returns_after_reversal(self):
        bay = self.start_lab(18)
        s = bay.session
        for key in (pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_4):
            self.key(key)
        self.assertIn("DC average", self.bench_note())
        self.assertEqual(comparison(s, s.read()).labels(), ("Wave  4.00 Vpp", "DC  2.50 V"))
        self.assertEqual(comparison(s, s.read()).labels(.25), ("Wave  4.50 V", "DC  2.50 V"))
        self.key(pg.K_s)
        self.key(pg.K_RETURN)
        self.assertIsNone(comparison(s, s.read()))
        self.assertTrue(self.highlighted(SWAP_TIPS))
        self.assertIsNone(bay.indication)
        self.key(pg.K_s)
        self.key(pg.K_p)
        self.assertIsNone(comparison(s, s.read()))
        self.key(pg.K_p)
        self.key(pg.K_RETURN)
        self.assertEqual(s.history, ["2.50 V", "4.00 Vpp  ·  1000 Hz"])
        self.assertEqual(s.hints, 0)

    def test_scope_compares_input_and_tap_at_the_cursor_even_when_frozen(self):
        bay = self.start_lab(19)
        s = bay.session
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_RETURN):
            self.key(key)
        self.assertFalse(s.logged)
        self.assertIn("already recorded", self.bench_note())
        self.assertTrue(self.highlighted(MOVE_TIP["red"]))
        self.assertIsNone(comparison(s, s.read()))
        self.key(pg.K_TAB)
        self.key(pg.K_c)
        self.key(pg.K_RETURN)
        self.assertIn("Both tips are on ground", self.bench_note())
        self.key(pg.K_TAB)
        self.click(BUTTONS["e16"])
        self.key(pg.K_SPACE)
        self.key(pg.K_UP)
        pair = comparison(s, s.read())
        self.assertFalse(pair.limits)
        high, low = scope_marks(s.read(), s.scale)
        self.assertEqual(pair.labels(high.ms), ("Tap B  2.25 V", "Input A  4.50 V"))
        self.assertEqual(pair.labels(low.ms), ("Tap B  0.25 V", "Input A  0.50 V"))
        saved = s.settings(), s.history.copy(), s.hints

        def reference_pixels():
            return sum(self.surface.get_at((x, y)) == pg.Color(LILAC)
                       for x in range(GRID.left, GRID.right) for y in range(GRID.top, GRID.bottom))

        self.assertGreater(reference_pixels(), 170)
        self.key(pg.K_r)
        self.assertFalse(bay.show_reference)
        self.assertEqual(reference_pixels(), 0)
        self.assertEqual(bay.scope_cursor, high.pos)
        self.key(pg.K_r, repeat=True)
        self.assertFalse(bay.show_reference)
        self.click(REFERENCE.center)
        self.app.draw()
        self.assertTrue(bay.show_reference)
        self.assertGreater(reference_pixels(), 170)
        self.assertEqual((s.settings(), s.history, s.hints), saved)
        self.key(pg.K_RETURN)
        self.key(pg.K_LEFT)
        self.assertEqual(reference_pixels(), 0)
        self.key(pg.K_RIGHT)
        self.assertGreater(reference_pixels(), 170)
        self.assertEqual(s.history, ["4.00 Vpp  ·  1000 Hz", "2.00 Vpp  ·  1000 Hz"])

    def test_fast_filter_uses_logged_voltage_limits_instead_of_stretching_the_slow_trace(self):
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 20), 3)))
            bay = self.open_bay(directory)
            self.click_stop(20)
            for token in LAB_RUNS[19][0][0].split():
                self.click(BUTTONS[token] if token in BUTTONS else point(pad(token)))
            self.click(LOG_OR_NEXT)
            self.click(LOG_OR_NEXT)
            self.assertIsNone(comparison(bay.session, bay.session.read()))
            self.key(pg.K_g)
            self.key(pg.K_LEFT)
            self.key(pg.K_LEFT)
            self.key(pg.K_LEFT)
            self.key(pg.K_SPACE)
            bay = self.open_bay(directory)
            self.click_stop(20)
            self.app.draw()
            s = bay.session
            pair = comparison(s, s.read())
            self.assertTrue(pair.limits and s.frozen)
            self.assertAlmostEqual(pair.saved.amplitude, filter_peak(100))
            self.assertAlmostEqual(pair.live.amplitude, filter_peak(2000))
            self.assertEqual(pair.labels(), ("2 kHz  2.49 Vpp", "100 Hz  3.99 Vpp"))
            rows = [y for y in range(GRID.top, GRID.bottom)
                    if self.surface.get_at((GRID.left + 2, y)) == pg.Color(LILAC)]
            self.assertEqual(rows, [186, 187, 290, 291])
            self.key(pg.K_RETURN)
            self.key(pg.K_LEFT)
            self.assertIsNone(bay.displayed.saved_signal)
            self.assertEqual(s.history, ["3.99 Vpp  ·  100 Hz", "2.49 Vpp  ·  2000 Hz"])

    def test_marking_a_frozen_wave_compares_two_instants_without_moving_either_probe(self):
        bay = self.start_lab(16)
        s = bay.session
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_m):
            self.key(key)
        self.assertIsNone(bay.scope_anchor)
        self.key(pg.K_SPACE)
        high, low = scope_marks(s.read(), s.scale)
        before = s.settings(), s.history.copy(), s.hints
        self.click(high.pos)
        self.assertEqual(bay.scope_anchor, high)
        self.key(pg.K_DOWN)
        self.assertEqual(bay.scope_cursor, low.pos)
        self.assertIn("0.500 ms", scope_gap(high, low, s.read()))
        self.assertIn("4.00 V", scope_gap(high, low, s.read()))
        self.assertIn("Half a cycle", scope_gap(high, low, s.read()))
        self.key(pg.K_m, repeat=True)
        self.key(pg.K_m, mod=pg.KMOD_CTRL)
        self.key(pg.K_F1)
        self.key(pg.K_F1)
        self.assertEqual(bay.scope_anchor, high)
        self.key(pg.K_m)
        self.assertIsNone(bay.scope_anchor)
        self.click(GRID.midleft)
        self.assertEqual(bay.scope_anchor.ms, 0)
        end = scope_point(s.read(), s.scale, GRID.midright, ())
        self.assertIn("2 cycles", scope_gap(bay.scope_anchor, end, s.read()))
        self.click(GRID.midleft)
        self.assertIsNone(bay.scope_anchor)
        self.key(pg.K_UP)
        self.key(pg.K_m)
        self.assertEqual(bay.scope_anchor, high)
        self.assertEqual((s.settings(), s.history, s.hints), before)
        self.key(pg.K_SPACE)
        self.assertIsNone(bay.scope_anchor)

    def test_click_both_turning_points_and_read_the_gap_away_from_the_scope(self):
        bay = self.start_lab(16)
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_SPACE):
            self.key(key)
        s = bay.session
        high, low = scope_marks(s.read(), s.scale)
        before = s.settings(), s.history.copy(), bay.drafts.path.read_bytes()
        for rect in (PEAK_BUTTONS[0], MARK_TIME, PEAK_BUTTONS[1]):
            self.click(rect.center)
        self.assertEqual((bay.scope_anchor, bay.scope_cursor), (high, low.pos))
        self.click((835, 35))
        self.assertEqual(bay.screen, "guide")
        self.key(pg.K_F1)
        self.assertEqual((bay.scope_anchor, bay.scope_cursor), (high, low.pos))
        for pos in (GRID.midright, (611, 698)):
            self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        self.assertEqual(bay.scope_cursor, GRID.midright)
        self.assertEqual((s.settings(), s.history, bay.drafts.path.read_bytes()), before)
        self.click(MARK_TIME.center)
        self.assertIsNone(bay.scope_anchor)
        self.assertIsNone(bay.scope_cursor)
        self.click(PEAK_BUTTONS[1].center)
        self.key(pg.K_SPACE)
        self.assertIsNone(bay.scope_cursor)
        self.assertFalse(s.frozen)

    def test_resume_keeps_the_hidden_reference_and_only_the_accepted_readings(self):
        bay = self.start_lab(19)
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_TAB, pg.K_b, pg.K_SPACE,
                    pg.K_UP, pg.K_m, pg.K_DOWN):
            self.key(key)
        s = bay.session
        gap = bay.scope_anchor, bay.scope_cursor
        self.click(REFERENCE.center)
        self.assertEqual((bay.scope_anchor, bay.scope_cursor), gap)
        saved, _ = LabDrafts(bay.drafts.path, 19).open(19)
        self.assertFalse(saved.show_reference)
        self.assertEqual(saved.settings(), s.settings())
        self.assertEqual(saved.history, ["4.00 Vpp  ·  1000 Hz"])
        self.assertNotIn("scope_anchor", bay.drafts.entries[19])
        data = {**bay.drafts.entries[19], "hide_reference": 1}
        self.assertTrue(restore(19, data)[0].show_reference)
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.calibrate_receiver(bay)
        self.assertEqual(bay.best[19], 3)
        self.assertNotIn("hide_reference", bay.drafts.completed[19])

    def calibrate_receiver(self, bay):
        self.assertEqual(bay.screen, receiver_calibration.SCREEN)
        part = (1500, 680)[bay.receiver.job]
        self.click(receiver_calibration.LOG.center)
        self.click(receiver_calibration.PROBES[1].center)
        self.click(receiver_calibration.CHOICES[receiver_calibration.SPARES.index(part)].center)
        self.click(receiver_calibration.LOG.center)
        self.assertTrue(bay.receiver.ready)
        self.assertNotIn(19, bay.best)
        self.app.advance(.28)
        self.click(receiver_calibration.LOG.center)

    def finish_dock_checks(self, bay):
        level = dock_polarity
        self.assertEqual(bay.screen, level.SCREEN)
        trial = bay.dock_job
        for _ in level.SOCKETS:
            square = trial.socket.contacts.index(trial.socket.square)
            self.click(level.PADS[square].center)
            self.click(level.PADS[1 - square].center)
            self.click(level.PREDICTIONS[int(trial.reading < 0)].center)
            self.click(level.COMMIT.center)
            self.assertTrue(trial.correct)
            self.app.advance(.28)  # Let the Test press settle before using the same button again.
            self.click(level.COMMIT.center)
        self.assertEqual(bay.screen, "win")

    def test_dock_prediction_uses_the_measured_socket_and_survives_leaving(self):
        level = dock_polarity
        bay = self.start_lab(level.LEVEL)
        directory = bay.path.parent
        bay.path.write_text(json.dumps(bay.best), encoding="utf-8")
        for key in (pg.K_a, pg.K_b, pg.K_RETURN, pg.K_RETURN, pg.K_s, pg.K_RETURN):
            self.key(key)
        with patch.object(level, "randrange", return_value=3):
            self.key(pg.K_RETURN)
        self.assertEqual((bay.screen, bay.session.history), (level.SCREEN, ["5.00 V", "-5.00 V"]))
        trial = bay.dock_job
        for key in (pg.K_a, pg.K_b, pg.K_RETURN, pg.K_1, pg.K_f, pg.K_2, pg.K_f):
            self.key(key)
        self.assertEqual((trial.tested, trial.readings, trial.dock_voltage), (False, 0, None))
        self.assertNotIn(level.LEVEL, bay.best)

        self.key(pg.K_DOWN)
        self.assertEqual((trial.prediction, trial.dock_voltage), (-1, None))
        self.key(pg.K_RETURN)
        self.assertEqual((trial.tested, trial.correct, trial.dock_voltage), (True, False, 5))
        self.key(pg.K_m)
        bay = self.open_bay(directory)
        self.click_stop(level.LEVEL)
        self.app.advance(.28)
        self.app.draw()
        trial = bay.dock_job
        self.assertEqual((trial.tips, trial.tested, trial.prediction), (["A", "B"], True, -1))
        for key in (pg.K_RETURN, pg.K_UP, pg.K_RETURN, pg.K_RETURN, pg.K_c, pg.K_d):
            self.key(key)
        self.assertEqual((trial.tips, trial.reading, trial.readings), (["C", "D"], 5, 1))
        self.key(pg.K_ESCAPE)
        self.assertEqual((bay.screen, bay.session.history), ("bench", ["5.00 V", "-5.00 V"]))
        self.key(pg.K_RETURN)
        self.assertEqual((bay.screen, trial.tips), (level.SCREEN, ["C", "D"]))
        self.key(pg.K_UP)
        self.key(pg.K_RETURN)
        self.assertEqual((trial.dock_voltage, trial.correct, trial.readings), (-5, False, 1))
        self.key(pg.K_RETURN)
        self.key(pg.K_DOWN)
        self.key(pg.K_RETURN)
        self.assertTrue(trial.ready)
        self.assertNotIn(level.LEVEL, bay.best)
        self.key(pg.K_RETURN)
        self.assertEqual((bay.screen, bay.best[level.LEVEL], bay.session.hints), ("win", 3, 0))
        self.assertTrue(level.DockPolarity.from_record(bay.drafts.completed[level.LEVEL][level.SCREEN]).ready)
        with patch("battery_quest.meter_bay.meter_bay.draw_victory") as draw:
            bay.draw_win()
        self.assertEqual(draw.call_args.kwargs["readings"], 4)

    def test_dock_settings_covers_probes_in_both_motion_modes(self):
        level = dock_polarity
        for reduced in (False, True):
            with self.subTest(reduced_motion=reduced):
                bay = self.start_lab(level.LEVEL)
                self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = reduced
                for key in (pg.K_a, pg.K_b, pg.K_RETURN, pg.K_RETURN, pg.K_s, pg.K_RETURN, pg.K_RETURN):
                    self.key(key)
                self.assertEqual(bay.screen, level.SCREEN)
                self.assertFalse(level.MAP.colliderect(MAP_GEAR))
                self.click(MAP_GEAR.center)
                self.app.draw()
                self.assertTrue(self.app.settings_open)
                self.assertTrue(self.app.settings_covers)
                self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_a, mod=0))
                self.assertEqual(bay.dock_job.tips, [None, None])
                self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
                self.assertFalse(self.app.settings_open)
                self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_a, mod=0))
                self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=level.PADS[1].center, button=1))
                self.assertEqual(bay.dock_job.tips, [None, None])
                self.app.advance(.28)
                self.app.draw()
                self.key(pg.K_a)
                self.assertEqual(bay.dock_job.tips, ["A", None])

    def fit_display_voltage(self, bay, return_pad=3):
        check = bay.display_job
        self.assertEqual(bay.screen, display_voltage.SCREEN)
        if abs(display_voltage.read(check.order, "B", "-") - display_voltage.TARGETS[check.job]) > .001:
            self.click(display_voltage.SWAP.center)
        self.click(display_voltage.CLEAR.center)
        self.click(display_voltage.PADS[1].center)
        self.click(display_voltage.PADS[return_pad].center)
        self.click(display_voltage.LOG.center)
        self.assertTrue(check.ready)
        self.app.advance(.28)
        self.click(display_voltage.FINISH.center)

    def test_display_voltage_rejects_the_right_number_on_the_wrong_pair_and_resumes(self):
        for job, return_pad in ((0, 2), (1, 3)):
            with self.subTest(job=job):
                bay = self.start_lab(4)
                directory = bay.path.parent
                bay.path.write_text(json.dumps(bay.best), encoding="utf-8")
                for pair in ("AB", "BC"):
                    self.click(CLEAR_TIPS.center)
                    for contact in pair:
                        self.click(point(pad(contact)))
                    self.click(LOG_OR_NEXT)
                    self.assertTrue(bay.session.logged)
                    self.app.advance(.28)
                    with patch.object(display_voltage, "randrange", side_effect=(job, job)):
                        self.click(LOG_OR_NEXT)
                notebook = bay.session.history.copy()
                self.assertEqual(bay.screen, display_voltage.SCREEN)
                check = bay.display_job
                for rect in display_voltage.PADS[:2]:
                    self.click(rect.center)
                self.app.advance(.28)
                self.app.draw()
                self.assertAlmostEqual(display_voltage.read(check.order, *check.tips), display_voltage.TARGETS[job])
                self.key(pg.K_RETURN)
                self.assertIn("does not measure the display input", check.message)
                self.key(pg.K_f)
                self.assertFalse(check.ready)
                self.assertIsNone(check.recorded)
                self.assertNotIn(4, bay.best)
                for key in (pg.K_BACKSPACE, pg.K_c, pg.K_b, pg.K_RETURN):
                    self.key(key)
                self.assertIn("Swap the probes", check.message)
                for key in (pg.K_s, pg.K_RETURN):
                    self.key(key)
                self.assertIsNotNone(check.recorded)
                self.assertFalse(check.ready)
                self.key(pg.K_x)
                self.assertIsNone(check.recorded)
                self.key(pg.K_m)
                bay = self.open_bay(directory)
                self.click_stop(4)
                self.assertEqual((bay.screen, bay.session.history), (display_voltage.SCREEN, notebook))
                self.assertIsNone(bay.display_job.recorded)
                self.fit_display_voltage(bay, return_pad)
                self.assertEqual((bay.screen, bay.best[4]), ("win", 3))
                with patch("battery_quest.meter_bay.meter_bay.draw_victory") as draw:
                    bay.draw_win()
                self.assertEqual(draw.call_args.kwargs["readings"], 3)

    def test_pedal_resistors_keep_only_an_actual_isolated_reading_through_resume(self):
        level = pedal_resistors
        for job, contact in ((0, pg.K_a), (1, pg.K_d)):
            with self.subTest(job=job):
                bay = self.start_lab(level.LEVEL)
                directory = bay.path.parent
                bay.path.write_text(json.dumps(bay.best), encoding="utf-8")
                for key in (pg.K_p, pg.K_2, pg.K_e, pg.K_d, pg.K_RETURN):
                    self.key(key)
                self.assertEqual(bay.session.history, ["500.00 Ω"])
                with patch.object(level, "randrange", return_value=job):
                    self.key(pg.K_RETURN)
                check = bay.pedal_job
                self.assertEqual(bay.screen, level.SCREEN)
                self.key(pg.K_RETURN)
                self.assertIn("both resistors", check.message)
                for key in ((pg.K_1, pg.K_2)[job], pg.K_l, pg.K_b, pg.K_RETURN, pg.K_f):
                    self.key(key)
                self.assertEqual(level.ohms(level.read(check.links, *check.tips)), "1.00 kΩ")
                self.assertIn("other pedal", check.message)
                self.assertFalse(check.ready)
                self.assertNotIn(level.LEVEL, bay.best)
                self.key(pg.K_m)
                bay = self.open_bay(directory)
                self.click_stop(level.LEVEL)
                self.assertEqual(bay.screen, level.SCREEN)
                self.assertEqual(bay.pedal_job.tips, ["L", "B"])
                self.assertFalse(bay.pedal_job.ready)
                for key in (pg.K_BACKSPACE, pg.K_e, contact, pg.K_RETURN):
                    self.key(key)
                self.assertTrue(bay.pedal_job.ready)
                self.key(pg.K_ESCAPE)
                self.assertEqual(bay.session.history, ["500.00 Ω"])
                self.key(pg.K_RETURN)
                self.key(pg.K_m)
                bay = self.open_bay(directory)
                self.click_stop(level.LEVEL)
                self.assertTrue(bay.pedal_job.ready)
                self.app.advance(.28)
                self.app.draw()
                self.key(pg.K_f)
                self.assertEqual((bay.screen, bay.best[level.LEVEL]), ("win", 3))
                with patch("battery_quest.meter_bay.meter_bay.draw_victory") as draw:
                    bay.draw_win()
                self.assertEqual(draw.call_args.kwargs["readings"], 2)

    def test_receiver_requires_a_new_tap_measurement_after_reinstalling_a_tested_part(self):
        bay = self.start_lab(19)
        directory = bay.path.parent
        bay.path.write_text(json.dumps(bay.best), encoding="utf-8")
        with patch.object(receiver_calibration, "randrange", return_value=0):
            for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_TAB, pg.K_b,
                        pg.K_RETURN, pg.K_RETURN):
                self.key(key)
        notebook = bay.session.history.copy()
        self.assertEqual(bay.screen, receiver_calibration.SCREEN)
        for key in (pg.K_RETURN, pg.K_b, pg.K_RETURN):
            self.key(key)
        self.assertEqual(bay.receiver.tap_state, "Too high")
        self.assertNotIn(19, bay.best)
        self.key(pg.K_4)
        self.key(pg.K_RETURN)
        self.assertTrue(bay.receiver.ready)
        self.key(pg.K_3)
        self.key(pg.K_4)
        self.assertEqual(bay.receiver.tap_state, "Previous test")
        self.key(pg.K_m)
        bay = self.open_bay(directory)
        self.click_stop(19)
        self.assertEqual(bay.screen, receiver_calibration.SCREEN)
        self.assertEqual(bay.receiver.tap_state, "Previous test")
        self.assertEqual(bay.session.history, notebook)
        self.app.advance(.28)
        self.app.draw()
        self.key(pg.K_RETURN)
        self.assertTrue(bay.receiver.ready)
        self.assertNotIn(19, bay.best)
        self.key(pg.K_RETURN)
        self.assertEqual((bay.screen, bay.best[19]), ("win", 3))

    def test_scope_mark_uses_the_active_trace_and_clears_on_a_notebook_change(self):
        bay = self.start_lab(19)
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_TAB, pg.K_b, pg.K_SPACE):
            self.key(key)
        s = bay.session
        high, low = scope_marks(s.read(), s.scale)
        self.key(pg.K_UP)
        self.key(pg.K_m)
        self.assertAlmostEqual(bay.scope_anchor.volts, 2.25)
        self.key(pg.K_DOWN)
        self.key(pg.K_r)
        self.assertFalse(bay.show_reference)
        self.assertEqual((bay.scope_anchor, bay.scope_cursor), (high, low.pos))
        self.click(REFERENCE.center)
        self.assertEqual(bay.scope_anchor, high)
        self.key(pg.K_RETURN)
        self.assertTrue(s.logged)
        self.key(pg.K_LEFT)
        self.assertIsNone(bay.scope_anchor)
        self.key(pg.K_UP)
        self.key(pg.K_m)
        self.assertAlmostEqual(bay.scope_anchor.volts, 4.5)
        self.key(pg.K_RIGHT)
        self.assertIsNone(bay.scope_anchor)
        self.assertEqual(s.history, ["4.00 Vpp  ·  1000 Hz", "2.00 Vpp  ·  1000 Hz"])

    def test_partial_cycle_marks_are_temporary_and_resume_identifies_a_frozen_trace(self):
        bay = self.start_lab(17)
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_SPACE, pg.K_RETURN, pg.K_m):
            self.key(key)
        s = bay.session
        self.assertTrue(s.frozen)
        self.assertEqual(bay.scope_anchor.ms, 0)
        edge = scope_point(s.read(), s.scale, GRID.midright, ())
        self.assertIn("Half a cycle", scope_gap(bay.scope_anchor, edge, s.read()))
        self.assertIn("Resume", self.bench_note())
        self.key(pg.K_ESCAPE)
        data = bay.resume_info(17)
        self.assertIn("Frozen", data.tips)
        self.assertEqual(data.current, "Held   " + s.value_label(s.read()))
        self.assertIn("Space", data.action)
        self.assertNotIn("Press Resume", data.action)
        self.assertIsNone(bay.scope_anchor)
        self.click_stop(17)
        self.app.draw()
        self.assertTrue(bay.session.frozen)
        self.assertIsNone(bay.scope_anchor)
        for key in (pg.K_SPACE, pg.K_RIGHT, pg.K_SPACE, pg.K_RETURN):
            self.key(key)
        self.assertTrue(bay.session.logged)
        self.assertFalse(bay.hints)

    def test_scope_rings_track_phase_and_review_the_original_frequency(self):
        bay = self.start_lab(20)
        s = bay.session
        for key in (pg.K_KP4, pg.K_b, pg.K_MINUS, pg.K_RIGHT, pg.K_RIGHT, pg.K_SPACE):
            self.key(key)
        self.assertTrue(s.frozen)
        self.assertEqual(scope_marks(s.read(), .2), ())  # Just part of a cycle.
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.key(pg.K_g)
        self.assertEqual(scope_marks(s.read(), s.scale), ())  # Crowded with twenty cycles.
        for key in (pg.K_LEFT, pg.K_LEFT, pg.K_LEFT, pg.K_SPACE):
            self.key(key)
        before = s.settings()
        for key in (pg.K_4, pg.K_g, pg.K_p, pg.K_TAB, pg.K_RIGHT, pg.K_a):
            self.key(key)
            self.assertEqual(s.settings(), before)
        self.key(pg.K_SPACE)
        self.key(pg.K_SPACE)
        live = s.read()
        for i, key in enumerate((pg.K_UP, pg.K_DOWN)):
            mark = scope_marks(live, s.scale)[i]
            sign = 1 if not i else -1
            self.assertAlmostEqual(sin(tau * live.frequency * mark.ms / 1000 + live.phase), sign)
            self.assertAlmostEqual(mark.volts, live.value + sign * live.amplitude)
            self.key(key)
            self.assertEqual(bay.scope_cursor, mark.pos)
            self.assertIn("3.745 V minus low 1.255 V", self.bench_note())
        self.click(mark.pos)
        self.assertIsNone(bay.scope_cursor)
        self.assertIn("2.49 V peak to peak", self.bench_note())
        self.key(pg.K_RETURN)
        self.key(pg.K_LEFT)
        self.key(pg.K_UP)
        self.assertEqual(bay.displayed.frequency, 100)
        self.assertIn("4.496 V minus low 0.504 V", self.bench_note())
        self.assertEqual(s.settings(), before)
        self.key(pg.K_RETURN)
        self.assertEqual(bay.screen, "filter_tune")
        keys = ((pg.K_2, pg.K_8), (pg.K_3, pg.K_6))[bay.tuning.job]
        for key in (*keys, pg.K_RETURN):
            self.key(key)
        self.assertTrue(bay.tuning.ready)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(bay.best[20], 3)

    def test_hint_caption_tracks_ready_readings_repeats_and_stale_clicks(self):
        """The label must tell the player about a cost before any star is spent."""
        with tempfile.TemporaryDirectory() as directory:
            self.open_bay(directory)
            self.click_stop(1)
            self.click(point(pad("+")))
            self.click(point(pad("-")))
            bay = self.game.bay
            free = bay.hint_caption()
            self.assertIn("Free", free)
            self.ask_hint()
            self.assertEqual(bay.hints, 0)
            self.click(BUTTONS["swap"])
            self.assertIn("Costs 1 star", bay.hint_caption())
            bay.hint(free)
            self.assertIsNone(self.game.hint_visit)
            self.assertEqual(bay.hints, 0)
            self.ask_hint()
            self.assertIn("Repeat hint", bay.hint_caption())
            self.assertIn("Free", bay.hint_caption())
            self.ask_hint()
            self.assertEqual(bay.hints, 1)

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

    def window_lab(self, number):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        bay = self.open_bay(directory.name)
        self.app.attach_window()
        bay.best = dict.fromkeys(range(1, number), 3)
        bay.choose(number)
        self.app.draw()
        self.dismiss_dialogue()
        self.assertIs(self.app.workspace.active, bay)
        return bay

    def test_settings_return_waits_for_the_covered_meter_probe_aim(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                bay = self.window_lab(3)
                s, app = bay.session, self.app
                app.settings["reduced_motion"] = bay.c.reduced_motion = steady
                for key in (pg.K_b, pg.K_w, pg.K_TAB, pg.K_TAB):
                    self.key(key)
                self.assertEqual(bay.aim.target, pad("-"))
                self.assertTrue(MAP_BAR.collidepoint(app.workspace.project(point(bay.aim.target))))
                self.key(pg.K_F10)
                self.assertTrue(app.settings_open)
                saved = bay.drafts.path.read_bytes()

                for key in (pg.K_ESCAPE, pg.K_KP_ENTER):
                    for kind in (pg.KEYDOWN, pg.KEYUP):
                        app.event(pg.event.Event(kind, key=key, mod=0, repeat=False))
                self.assertFalse(app.settings_open)
                self.assertEqual((bay.aim.target, s.red, s.black, s.history), (pad("-"), pad("B"), None, []))
                self.assertEqual(bay.drafts.path.read_bytes(), saved)

                app.present(.018)
                self.key(pg.K_RETURN)
                self.assertEqual((bay.aim.target, s.red, s.black, s.read().value), (None, pad("B"), pad("-"), 2.5))
                self.assertEqual((s.history, s.hints), ([], 0))

    def test_probe_cursor_can_log_an_equivalent_hole_with_a_rail_or_a_pad(self):
        bay = self.window_lab(3)
        s = bay.session
        self.key(pg.K_F2)
        self.click(self.app.workspace.project(MOVE_TIP["red"].center))
        self.app.draw()
        self.assertEqual((bay.aim.target, bay.next_action()[0]), (pad("+"), "Place red"))
        for key in (pg.K_TAB, pg.K_TAB, pg.K_TAB, pg.K_DOWN, pg.K_DOWN, pg.K_DOWN):
            self.key(key)
        self.assertEqual(bay.motion.landing, ("red", hole(0, 15, 4)))
        self.assertIn("E16 connects to B", bay.bench_note[0])
        self.assertIsNone(s.red)
        self.key(pg.K_KP_ENTER)
        self.key(pg.K_RETURN, repeat=True)
        self.assertEqual((s.red, s.black, bay.next_action()[0]), (hole(0, 15, 4), None, "Place black"))
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertEqual(bay.aim.target, pad("C"))
        self.click(BENCH_LOG.center)
        self.app.draw()
        self.assertIsNone(bay.aim.target)
        self.assertEqual((s.black, s.read().value, s.history), (pad("C"), 2.5, []))
        self.key(pg.K_RETURN)
        self.assertEqual((s.logged, s.history, s.hints), (True, ["2.50 V"], 0))

    def test_probe_cursor_skips_insulation_lead_art_and_rail_gaps(self):
        bay = self.window_lab(3)
        self.key(pg.K_w)
        for _ in range(4):
            self.key(pg.K_RIGHT)
        self.assertEqual(bay.aim.target, hole(0, 6, -2))
        for key in (pg.K_DOWN, pg.K_DOWN, pg.K_LEFT, pg.K_UP, pg.K_UP):
            self.key(key)
        self.assertEqual(bay.aim.target, hole(0, 4, -2))
        for key in (pg.K_DOWN, pg.K_DOWN):
            self.key(key)
        self.assertEqual(bay.aim.target, hole(0, 5, 0))
        self.assertIn("unused", bay.bench_note[0])
        for key in (pg.K_TAB, pg.K_DOWN, pg.K_RIGHT):
            self.key(key)
        self.assertEqual(bay.aim.target, hole(0, 15, 2))
        self.key(pg.K_LEFT)
        self.assertEqual(bay.aim.target, hole(0, 6, 2))
        self.key(pg.K_ESCAPE)
        self.assertIsNone(bay.aim.target)
        self.assertEqual(bay.session.settings(), bay.session.initial)
        self.assertEqual(self.game.mode, "bay")

    def test_probe_cursor_keeps_live_pair_and_save_through_layout_changes_and_rejection(self):
        bay = self.window_lab(1)
        s = bay.session
        for key in (pg.K_PLUS, pg.K_MINUS):
            self.key(key)
        before = s.settings(), s.read(), bay.drafts.path.read_bytes()
        for steady in (False, True):
            self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = steady
            for key in (pg.K_w, pg.K_TAB, pg.K_F2, pg.K_F10, pg.K_F10, pg.K_F1, pg.K_F1):
                self.key(key)
            self.assertEqual((s.moving, bay.aim.target), ("red", pad("-")))
            self.key(pg.K_RETURN)
            self.assertIn("holds black", bay.bench_note[0])
            self.assertEqual((s.settings(), s.read(), bay.drafts.path.read_bytes()), before)
            self.key(pg.K_TAB)
            self.assertEqual(bay.motion.landing, ("red", pad("A")))
            self.key(pg.K_ESCAPE)
            self.assertIsNone(bay.aim.target)
            self.assertIsNone(s.moving)
            self.assertEqual((s.settings(), s.read(), bay.drafts.path.read_bytes()), before)

    def test_mouse_probe_preview_distinguishes_unused_and_occupied_without_a_false_alarm(self):
        bay = self.window_lab(3)
        s = bay.session

        def hover(h):
            self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=point(h), rel=(0, 0), buttons=(0, 0, 0)))
            self.app.draw()

        unused, spare = hole(0, 14, 4), hole(0, 15, 4)
        hover(unused)
        self.assertIn("no test point", bay.bench_note[0])
        self.assertEqual(bay.motion.landing, ("red", unused))
        hover(spare)
        self.assertEqual(bay.motion.landing, ("red", spare))
        self.assertIsNone(s.red)
        self.click(point(spare))
        self.app.draw()
        self.assertEqual(s.red, spare)
        self.assertIsNone(bay.motion.landing)
        self.assertNotIn("holds red", bay.bench_note[0])
        hover(unused)
        hover(spare)
        self.assertEqual(bay.motion.landing, ("black", spare))
        self.assertIn("holds red", bay.bench_note[0])
        self.key(pg.K_w)
        self.assertTrue(bay.aim.target)
        hover(pad("-"))
        self.assertIsNone(bay.aim.target)
        self.assertEqual(bay.motion.landing, ("black", pad("-")))
        self.click(point(pad("-")))
        self.assertEqual(s.read().value, 2.5)

    def test_probe_cursor_lift_and_cancel_keep_the_voltage_equation_still(self):
        bay = self.window_lab(3)
        self.click(BUTTONS["e16"])
        self.key(pg.K_MINUS)
        self.assertEqual(bay.session.read().value, 2.5)
        equation = self.surface.subsurface((278, 379, 338, 28))
        expected = pg.image.tobytes(equation, "RGB")
        for key in (pg.K_w, pg.K_LEFT, pg.K_ESCAPE):
            self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=0))
            for _ in range(16):
                self.app.advance(.017)
                self.app.draw()
                self.assertEqual(pg.image.tobytes(equation, "RGB"), expected)
        self.assertEqual(bay.session.read().value, 2.5)

    def test_probe_cursor_releases_scope_keys_after_placing_the_black_tip(self):
        bay = self.window_lab(16)
        s = bay.session
        for key in (pg.K_4, pg.K_F2, pg.K_w, pg.K_RETURN):
            self.key(key)
        self.assertEqual((s.red, bay.aim.target), (pad("A"), pad("-")))
        scale = s.scale
        for key in (pg.K_LEFT, pg.K_RIGHT):
            self.key(key)
            self.assertFalse(self.app.workspace.panels)
            self.assertEqual(s.scale, scale)
        self.key(pg.K_RETURN)
        self.assertIsNone(bay.aim.target)
        self.key(pg.K_RIGHT)
        self.assertTrue(self.app.workspace.panels)
        self.assertGreater(s.scale, scale)
        for key in (pg.K_LEFT, pg.K_SPACE, pg.K_w, pg.K_UP):
            self.key(key)
        self.assertIsNone(bay.aim.target)
        self.assertTrue(s.frozen)
        self.assertEqual(bay.scope_cursor, scope_marks(s.read(), s.scale)[0].pos)

    def test_probe_cursor_respects_live_ammeter_and_logged_reading_locks(self):
        bay = self.window_lab(11)
        s = bay.session
        for key in (pg.K_3, pg.K_w, pg.K_RETURN, pg.K_RETURN, pg.K_p):
            self.key(key)
        before = s.settings()
        self.assertEqual(s.read().value, 5)
        self.key(pg.K_w)
        self.assertIsNone(bay.aim.target)
        self.assertIn("power off", s.message)
        self.key(pg.K_RETURN)
        self.key(pg.K_w)
        self.assertIsNone(bay.aim.target)
        self.assertTrue(s.logged)
        self.assertEqual(s.settings(), before)

    def test_stationary_hover_tracks_the_board_through_f2_reversals(self):
        bay = self.window_lab(1)
        workspace = self.app.workspace
        pos = (512, 340)
        before = bay.session.settings()
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, buttons=(0, 0, 0), rel=(0, 0)))
        for dt in (.027, .019, .032, .081, .059):
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_F2, mod=0))
            self.app.advance(dt)
            self.app.draw()
            self.assertEqual(bay.game.pointer, workspace.locate(pos))
        self.app.advance(.3)
        self.app.draw()
        self.assertEqual(bay.game.pointer, workspace.locate(pos))
        self.assertEqual(bay.session.settings(), before)

    def test_full_width_probe_positions_and_notebook(self):
        bay = self.window_lab(1)
        board = self.app.workspace
        self.click(BIG_BENCH.center)
        self.app.advance(.3)
        self.app.draw()
        self.assertFalse(board.panels)
        self.assertIsNone(board.project(GRID.center))
        for name in "+-":
            contact = point(pad(name))
            pos = board.project(contact)
            self.assertTrue(LARGE.collidepoint(pos))
            self.assertEqual(board.locate(pos), contact)
            self.click(pos)
            self.app.draw()
        self.assertEqual(bay.session.read().value, 5)
        self.key(pg.K_TAB)
        self.assertEqual(bay.session.moving, "red")
        self.click(INSTRUMENT.center)
        self.app.advance(.3)
        self.app.draw()
        self.assertTrue(board.panels)
        self.assertEqual(bay.session.moving, "red")
        self.key(pg.K_ESCAPE)
        self.key(pg.K_F2)
        self.click(BENCH_LOG.center)
        self.app.draw()
        self.dismiss_dialogue()
        self.assertEqual(bay.session.history, ["5.00 V"])
        self.assertFalse(board.panels)
        self.click(BENCH_LOG.center)
        self.assertEqual(bay.best[1], 3)

    def test_return_from_guide_never_drops_a_tip_through_back_to_bench(self):
        for steady in (False, True):
            bay = self.window_lab(1)
            s, w = bay.session, self.app.workspace
            self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = steady
            for key in (pg.K_F2, pg.K_PLUS, pg.K_MINUS, pg.K_TAB):
                self.key(key)
            start = s.settings(), bay.drafts.path.read_bytes()
            # This exact rail socket is underneath Back to bench.
            exposed = w.project(point(hole(0, 25, pad("+")[3])))
            self.key(pg.K_F1)
            self.assertEqual((bay.screen, s.moving), ("guide", "red"))
            self.click(exposed)
            self.assertEqual(bay.screen, "bench")
            self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=exposed, button=1))
            self.click(exposed)
            self.assertEqual((s.settings(), bay.drafts.path.read_bytes()), start)
            self.assertEqual((s.moving, s.read().value, w.panels), ("red", 5, False))
            self.click(w.project(point(pad("A"))))
            self.assertEqual((s.moving, s.red, s.black), (None, pad("A"), pad("-")))

    def test_return_from_field_guide_ignores_motion_from_the_old_frame(self):
        bay = self.window_lab(16)
        s = bay.session
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_SPACE, pg.K_UP, pg.K_m, pg.K_DOWN, pg.K_F2):
            self.key(key)
        held = s.settings(), s.read(), bay.scope_anchor, bay.scope_cursor
        self.assertTrue(s.frozen and bay.scope_anchor and bay.scope_cursor)
        self.key(pg.K_F1)
        self.assertEqual(bay.screen, "guide")
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_F1, mod=0))
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=(1022, 241), rel=(0, 0), buttons=(0, 0, 0)))
        self.app.draw()
        self.assertEqual((s.settings(), s.read(), bay.scope_anchor, bay.scope_cursor), held)
        self.key(pg.K_F2)
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=GRID.midright, rel=(0, 0), buttons=(0, 0, 0)))
        self.assertEqual(bay.scope_cursor, GRID.midright)

    def test_return_from_field_guide_shows_the_frozen_scope_mark_on_the_first_frame(self):
        def press(pos):
            for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                self.app.event(pg.event.Event(event, pos=pos, button=1))

        for steady in (False, True):
            bay = self.window_lab(16)
            self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = steady
            s = bay.session
            for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_SPACE, pg.K_UP, pg.K_F1):
                self.key(key)
            high, _ = scope_marks(s.read(), s.scale)
            self.assertTrue(s.frozen)
            self.assertEqual((bay.screen, bay.scope_anchor, bay.scope_cursor), ("guide", None, high.pos))
            held = s.settings(), s.red, s.black, s.history.copy()
            wave = self.app.transition = SceneTransition()
            wave.draw(self.app, 0)
            press(BACK_TO_BENCH.center)
            self.assertEqual(bay.screen, "bench")
            wave.draw(self.app, .016)
            first = self.surface.copy()
            actual = pg.image.tobytes(first.subsurface(MARK_TIME), "RGB")

            self.app.draw()
            expected = self.surface.subsurface(MARK_TIME).copy()
            if steady:
                self.assertIsNone(wave.outgoing)
            else:
                self.assertEqual(wave.outgoing.get_alpha(), 64)
                tint = pg.Surface(MARK_TIME.size, depth=32)
                tint.fill("#102a40")
                tint.set_alpha(64)
                expected.blit(tint, (0, 0))
            self.assertEqual(actual, pg.image.tobytes(expected, "RGB"))
            self.surface.blit(first, (0, 0))
            press(MARK_TIME.center)
            self.assertEqual(bay.scope_anchor, high)
            self.assertEqual((s.settings(), s.red, s.black, s.history), held)

    def test_aimed_tip_survives_guide_return_before_pointer_coordinates_are_ready(self):
        bay = self.window_lab(3)
        s = bay.session
        for key in (pg.K_a, pg.K_c):
            self.key(key)
        # Move red from A and aim at the B terminal before consulting the guide.
        self.click(MOVE_TIP["red"].center)
        self.key(pg.K_w)
        self.key(pg.K_TAB)
        target = bay.aim.target
        self.assertEqual((s.moving, target), ("red", pad("B")))
        self.key(pg.K_F1)
        self.assertEqual(bay.screen, "guide")
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_F1, mod=0))
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=(550, 350), rel=(0, 0), buttons=(0, 0, 0)))
        self.app.draw()
        self.assertEqual(bay.aim.target, target)
        self.key(pg.K_RETURN)
        self.assertEqual((s.red, s.black, s.moving), (target, pad("C"), None))

    def test_closed_lab_help_covers_probe_sockets_until_the_board_redraws(self):
        bay = self.window_lab(2)
        s, w = bay.session, self.app.workspace
        self.key(pg.K_F2)
        self.click(w.project(point(pad("A"))))
        first = w.project(point(hole(0, 13, 7)))
        target = hole(0, 14, 10)
        second = w.project(point(target))
        before = s.settings(), s.history.copy(), s.hints
        self.assertEqual((s.red, s.black, s.next_tip), (pad("A"), None, "black"))
        self.key(pg.K_F4)
        self.assertEqual(w.drawer, "help")
        self.assertTrue(w.cover.collidepoint(first))
        self.assertTrue(hint_rect(w.cover).collidepoint(second))

        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        for pos in (first, second):
            for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                self.app.event(pg.event.Event(event, pos=pos, button=1))
        self.assertIsNone(w.drawer)
        self.assertEqual((s.settings(), s.history, s.hints), before)
        self.assertEqual(s.next_tip, "black")

        self.app.draw()
        self.assertIsNone(w.cover)
        for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(event, pos=second, button=1))
        self.assertEqual((s.red, s.black, s.hints), (pad("A"), target, before[2]))

    def test_free_and_paid_help_keep_the_probe_in_hand(self):
        for wide in (False, True):
            bay = self.window_lab(3)
            s, w = bay.session, self.app.workspace
            if wide:
                self.key(pg.K_F2)
            for key in (pg.K_b, pg.K_a, pg.K_TAB):
                self.key(key)

            def advice(caption, message):
                if wide:
                    self.click(BENCH_HELP.center)
                    self.app.advance(.25)
                    self.app.draw()
                self.assertIn(caption, bay.hint_caption())
                self.click(w.project(BENCH_HINT.center))
                self.app.draw()
                self.assertIn(message, self.game.hint_visit.lines[0])
                self.assertEqual(self.game.hint_visit.wide, wide)
                self.dismiss_dialogue()
                self.assertEqual((w.panels, s.hints, len(s.history)), (not wide, 1, 0))

            advice("Costs 1 star", "Tab for black")
            self.assertEqual(s.moving, "red")
            self.key(pg.K_TAB)
            advice("Repeat hint", "Touch black to")
            self.assertEqual((s.moving, s.red, s.black), ("black", pad("B"), pad("A")))
            self.key(pg.K_c)
            self.key(pg.K_TAB)
            advice("Reading help", "Esc to keep both tips")
            self.assertEqual((s.moving, s.read().value), ("red", 2.5))
            self.key(pg.K_ESCAPE)
            self.key(pg.K_RETURN)
            self.assertEqual(s.history, ["2.50 V"])

    def test_clicking_a_visible_contact_during_hint_exit_seats_the_moving_probe(self):
        for wide in (False, True):
            with self.subTest(wide=wide):
                bay = self.window_lab(3)
                s, w = bay.session, self.app.workspace
                if wide:
                    self.key(pg.K_F2)
                for key in (pg.K_b, pg.K_a, pg.K_TAB, pg.K_TAB):
                    self.key(key)
                self.assertEqual(s.moving, "black")
                landing = w.project(point(pad("C")))
                if wide:
                    self.click(BENCH_HELP.center)
                    self.app.advance(.25)
                    self.app.draw()
                self.click(w.project(BENCH_HINT.center))
                self.app.draw()
                self.app.advance(.83)
                self.app.draw()
                visit = self.game.hint_visit
                self.assertEqual(visit.wide, wide)
                self.click(visit.controls[2].center, dismiss_dialogue=False)
                self.app.advance(.03)
                self.app.draw()
                self.assertIs(self.game.hint_visit, visit)
                self.click(landing, dismiss_dialogue=False)
                self.assertIsNone(self.game.hint_visit)
                self.assertEqual((s.black, s.moving, s.read().value), (pad("C"), None, 2.5))
                self.assertEqual((s.hints, s.history, w.panels), (1, [], not wide))

    def test_confirming_twice_at_hint_exit_does_not_log_the_reading(self):
        bay = self.window_lab(3)
        s = bay.session
        for key in (pg.K_b, pg.K_c):
            self.key(key)
        target = self.app.workspace.project(BENCH_HINT.center)
        self.click(target)
        self.app.draw()
        self.app.advance(.83)
        self.app.draw()
        for key in (pg.K_KP_ENTER, pg.K_RETURN):
            self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=0))
        self.assertIsNone(self.game.hint_visit)
        self.assertEqual((s.history, s.logged, s.hints), ([], False, 0))
        self.assertEqual((s.red, s.black, s.read().value), (pad("B"), pad("C"), 2.5))
        self.app.draw()
        self.key(pg.K_RETURN)
        self.assertEqual(s.history, ["2.50 V"])

    def test_guide_keys_select_only_the_practice_instrument(self):
        bay = self.window_lab(16)
        s = bay.session
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_TAB, pg.K_TAB, pg.K_F1):
            self.key(key)
        before = s.settings(), bay.drafts.path.read_bytes()
        self.assertEqual(bay.guide_mode, "Scope")
        self.key(pg.K_LEFT)
        self.assertEqual(bay.guide_mode, "mA")
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertEqual(bay.guide_mode, "Ω")
        self.key(pg.K_RIGHT, repeat=True)
        self.key(pg.K_RIGHT, pg.KMOD_CTRL)
        self.key(pg.K_LEFT)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN, mod=0))
        self.app.draw()
        visit = self.game.hint_visit
        self.assertEqual(visit.illustration.mode, "V")
        self.app.advance(.7)
        for key in (pg.K_RIGHT, pg.K_RIGHT, pg.K_s):
            self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=0))
            self.app.advance(.24)
            self.app.draw()
        self.assertEqual(visit.illustration.example.read().value, 5)
        self.dismiss_dialogue()
        self.assertEqual((bay.screen, bay.guide_mode), ("guide", "V"))
        self.key(pg.K_ESCAPE)
        self.assertEqual((s.settings(), bay.drafts.path.read_bytes()), before)
        self.assertEqual((s.moving, bay.screen), ("black", "bench"))

    def test_field_guide_draws_its_choices_before_opening_a_lesson(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.check_field_guide_opening(steady)

    def check_field_guide_opening(self, steady):
        bay = self.window_lab(13)
        s, app = bay.session, self.app
        app.settings["reduced_motion"] = bay.c.reduced_motion = steady
        for key in (pg.K_a, pg.K_c, pg.K_RETURN, pg.K_RETURN, pg.K_p, pg.K_l, pg.K_3,
                    pg.K_MINUS, pg.K_c, pg.K_p, pg.K_RETURN):
            self.key(key)
        self.assertEqual((s.history, s.read().value), (["5.00 V"], -2.5))
        self.assertIn("Power down", s.message)
        app.present(.49)
        before = s.settings(), s.history.copy(), s.previous.copy(), s.message, bay.drafts.path.read_bytes()

        for key in (pg.K_F1, pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE, pg.K_LEFT):
            for kind in (pg.KEYDOWN, pg.KEYUP):
                app.event(pg.event.Event(kind, key=key, mod=0, repeat=False))
        self.assertEqual((bay.screen, bay.guide_mode, bay.pending_dialogue), ("guide", "Ω", None))
        app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RIGHT, mod=0, repeat=False))
        self.assertEqual(bay.guide_mode, "mA")

        target = bay.guide_tabs()["mA"][1]
        plate = []
        draw = app.draw

        def active_guide():
            draw()
            plate.append(bay.c.screen.subsurface(target).copy())

        with patch.object(app, "draw", side_effect=active_guide):
            app.present(.018)
        expected, = plate
        outgoing = app.transition.outgoing
        if steady:
            self.assertIsNone(outgoing)
        else:
            self.assertEqual(outgoing.get_alpha(), 64)
            expected.blit(outgoing, (0, 0), target)
        self.assertEqual(pg.image.tobytes(bay.c.screen.subsurface(target), "RGB"),
                         pg.image.tobytes(expected, "RGB"))
        app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_KP_ENTER, mod=0, repeat=False))
        self.assertEqual(bay.pending_dialogue[0], "DMM")
        app.draw()
        self.assertEqual(self.game.hint_visit.illustration.mode, "mA")
        self.dismiss_dialogue()
        self.key(pg.K_ESCAPE)
        self.assertEqual((s.settings(), s.history, s.previous, s.message, bay.drafts.path.read_bytes()), before)
        for key in (pg.K_p, pg.K_s, pg.K_p, pg.K_RETURN):
            self.key(key)
        self.assertEqual((s.history, s.hints), (["5.00 V", "2.50 mA"], 0))

    def test_pending_tip_uses_the_real_contact_for_hover_and_press(self):
        bay = self.window_lab(1)
        w, s = self.app.workspace, bay.session
        for key in (pg.K_PLUS, pg.K_MINUS, pg.K_TAB):
            self.key(key)
        start = s.settings()
        for wide in (False, True):
            if wide:
                self.key(pg.K_F2)
            for name, message in (("-", "holds black"), ("B", "Move red to B")):
                dest = w.project(point(pad(name)))
                self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=dest, rel=(0, 0), buttons=(0, 0, 0)))
                self.app.draw()
                self.assertEqual(bay.motion.landing, ("red", pad(name)))
                self.assertIn(message, bay.bench_note[0])
                self.assertEqual((s.settings(), s.read().value), (start, 5))
            self.click(w.project(point(pad("-"))))
            self.assertIn("holds black", s.message)
            for rect in (POWER_SWITCH, SWAP_TIPS, LOG_READING):
                self.click(w.project(rect.center))
                self.assertEqual((s.moving, s.settings(), s.logged), ("red", start, False))
        self.click(w.project(point(pad("B"))))
        self.app.draw()
        self.assertIsNone(bay.motion.landing)
        self.assertEqual((s.moving, s.red, s.black, s.read().value), (None, pad("B"), pad("-"), 0))

    def test_help_resumes_the_same_socket_and_never_drops_the_held_tip(self):
        bay = self.window_lab(3)
        w, s = self.app.workspace, bay.session
        self.key(pg.K_F2)
        bottom = hole(0, 18, 11)
        pos = w.project(point(bottom))
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        self.key(pg.K_w)
        self.assertEqual(bay.aim.target, bottom)
        self.click(BENCH_HELP.center)
        self.app.advance(.3)
        self.app.draw()
        self.assertEqual(w.drawer, "help")
        self.assertFalse(w.cover.inflate(40, 40).collidepoint(pos))
        before = s.settings(), s.read()
        for k in (pg.K_a, pg.K_p, pg.K_BACKSPACE, pg.K_2, pg.K_w, pg.K_s):
            self.key(k)
            self.assertEqual(w.drawer, "help")
        self.key(pg.K_RETURN)
        self.assertIsNone(w.drawer)
        self.assertEqual((bay.aim.target, s.settings(), s.read()), (bottom, *before))
        self.assertIsNone(s.red)
        self.key(pg.K_F4)
        self.key(pg.K_TAB)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(bay.screen, "guide")
        self.key(pg.K_ESCAPE)
        self.assertEqual((bay.aim.target, w.panels), (bottom, False))
        self.key(pg.K_RETURN)
        self.assertEqual((s.red, s.black), (bottom, None))

    def test_lab_help_needs_a_visible_hint_before_charging_in_both_views(self):
        for wide, steady in ((False, False), (True, False), (True, True), (False, True)):
            with self.subTest(wide=wide, steady=steady):
                bay = self.window_lab(3)
                w, s = self.app.workspace, bay.session
                self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = steady
                if wide:
                    self.key(pg.K_F2)
                for k in (pg.K_b, pg.K_a, pg.K_w, pg.K_TAB):
                    self.key(k)
                before = s.red, s.black, s.moving, bay.aim.target
                self.assertIn("Costs 1 star", bay.hint_caption())
                for k in (pg.K_F4, pg.K_END, pg.K_RETURN):
                    self.app.event(pg.event.Event(pg.KEYDOWN, key=k, mod=0))
                self.app.advance(.35)
                self.app.draw()
                self.assertEqual((w.drawer, w.lab_help.focus, s.hints), ("help", 2, 0))
                self.key(pg.K_RETURN, repeat=True)
                self.key(pg.K_RETURN, mod=pg.KMOD_CTRL)
                self.key(pg.K_F10)
                self.key(pg.K_ESCAPE)
                self.assertEqual((w.drawer, s.hints), ("help", 0))
                self.key(pg.K_HOME)
                self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
                self.key(pg.K_RETURN)
                self.assertEqual((w.drawer, s.hints, w.panels), (None, 1, not wide))
                self.assertEqual((s.red, s.black, s.moving, bay.aim.target), before)
                self.assertIn("Repeat hint", bay.hint_caption())
                for k in (pg.K_F4, pg.K_END, pg.K_RETURN):
                    self.key(k)
                self.assertEqual(s.hints, 1)
                self.assertEqual((s.red, s.black, s.moving, bay.aim.target), before)

    def test_fully_visible_field_guide_works_during_unfold_and_hint_waits_for_its_price(self):
        def press(pos):
            for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                self.app.event(pg.event.Event(event, pos=pos, button=1))

        for wide, steady in ((False, False), (True, False), (False, True), (True, True)):
            with self.subTest(wide=wide, steady=steady):
                bay = self.window_lab(3)
                w, s = self.app.workspace, bay.session
                self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = steady
                if wide:
                    self.key(pg.K_F2)
                self.key(pg.K_a)
                self.key(pg.K_b)
                original = s.settings(), s.history.copy(), bay.hints
                self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_F4, mod=0))
                self.app.advance(.11)
                self.app.draw()
                guide = next(r for r in w.raised if r.native.contains(FIELD_GUIDE))
                self.assertTrue(w.cover.contains(guide.window))
                self.assertEqual(w.last_drawer is not None, steady)
                hint = w.project(BENCH_HINT.center)
                press(w.project(FIELD_GUIDE.center))
                self.app.draw()
                self.assertEqual((bay.screen, w.drawer), ("guide", None))
                self.key(pg.K_ESCAPE)

                self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_F4, mod=0))
                if not steady:
                    self.app.advance(.11)
                    self.app.draw()
                    self.assertTrue(w.cover.collidepoint(hint))
                    self.app.advance(.11)
                self.assertIsNone(w.last_drawer)
                press(hint)
                self.app.draw()
                self.assertEqual((bay.screen, bay.hints, w.drawer), ("bench", 0, None))
                self.assertEqual((s.settings(), s.history, bay.hints), original)

    def test_wide_lab_overlays_do_not_cover_either_branch(self):
        for number in (8, 14, 15):
            bay = self.window_lab(number)
            w = self.app.workspace
            self.key(pg.K_F2)
            contact = hole(0, 14, 11)
            pos = w.project(point(contact))
            terminals = [w.project(point(pad(name))) for name in bay.session.rig.points]
            self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, buttons=(0, 0, 0), rel=(0, 0)))
            self.key(pg.K_w)
            self.assertEqual(bay.aim.target, contact)
            lens = w.lens.bounds
            self.key(pg.K_F4)
            for rect in (lens, w.cover):
                self.assertTrue(LARGE.contains(rect))
                for pin in (pos, *terminals):
                    self.assertFalse(rect.inflate(32, 32).collidepoint(pin))
            self.key(pg.K_ESCAPE)
            self.assertEqual(bay.aim.target, contact)

    def test_crowded_lower_bank_keeps_the_compact_help_actions_clickable(self):
        bay = self.window_lab(3)
        w, s = self.app.workspace, bay.session
        self.key(pg.K_F2)
        for col in (5, 14):
            self.click(w.project(point(hole(0, col, 7))))
            self.app.draw()
        self.key(pg.K_w)
        for _ in range(18):
            self.key(pg.K_RIGHT)
        before = s.settings(), s.moving, bay.aim.target
        contacts = (s.red, s.black, bay.aim.target, *map(pad, s.rig.points))
        shown = [w.project(point(h)) for h in contacts]
        self.key(pg.K_F4)
        self.assertGreater(w.cover.w, 500)
        for pos in shown:
            self.assertFalse(w.cover.inflate(32, 32).collidepoint(pos))
        for button in (FIELD_GUIDE, BENCH_HINT):
            pos = w.project(button.center)
            self.assertTrue(w.cover.collidepoint(pos))
            self.assertEqual(w.locate(pos), button.center)
        self.click(w.lab_help.resume.center)
        self.app.draw()
        self.assertIsNone(w.drawer)
        self.assertEqual((s.settings(), s.moving, bay.aim.target), before)
        self.assertEqual(s.hints, 0)

    def test_first_wave_header_invites_logging_only_when_the_trace_is_held(self):
        bay = self.window_lab(16)
        s = bay.session

        def wide_heading():
            with patch("battery_quest.workbench.board_workspace.wrap") as draw:
                self.app.draw()
            return next(call.args[1] for call in draw.call_args_list if call.args[2] == (338, 10, 564, 48))

        self.key(pg.K_F2)
        self.assertEqual(wide_heading(), s.task.goal)
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_SPACE, pg.K_UP, pg.K_m, pg.K_DOWN, pg.K_F2):
            self.key(key)
        self.assertTrue(s.frozen and bay.scope_anchor)
        self.assertFalse(s.guidance())
        self.assertEqual(wide_heading(), "Trace held. Choose Log reading to save it.")
        self.click(BENCH_LOG.center)
        self.app.draw()
        self.dismiss_dialogue()
        self.assertEqual((s.history, s.hints), (["4.00 Vpp  ·  1000 Hz"], 0))
        self.assertEqual(wide_heading(), "Recorded   ·   4.00 Vpp  ·  1000 Hz")

    def test_scope_help_preserves_the_marked_interval_and_scale(self):
        bay = self.window_lab(16)
        s = bay.session
        for k in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_SPACE, pg.K_UP, pg.K_m, pg.K_DOWN):
            self.key(k)
        self.assertTrue(s.frozen and bay.scope_anchor and bay.scope_cursor)
        before = s.settings(), bay.scope_anchor, bay.scope_cursor, s.read()
        self.key(pg.K_F2)
        marks = scope_marks(s.read(), s.scale)
        gap = scope_gap(bay.scope_anchor, marks[1], s.read())
        self.assertIn(gap, bay.compact_bench_note[0])
        for _ in range(2):
            for key in (pg.K_F4, pg.K_RIGHT, pg.K_LEFT, pg.K_DOWN, pg.K_UP, pg.K_m, pg.K_r, pg.K_ESCAPE):
                self.key(key)
            self.assertIsNone(self.app.workspace.drawer)
            self.assertEqual((s.settings(), bay.scope_anchor, bay.scope_cursor, s.read()), before)
            self.key(pg.K_F2)
        self.assertIn(gap, bay.compact_bench_note[0])
        self.key(pg.K_m)
        self.assertIsNone(bay.scope_anchor)
        self.key(pg.K_F2)
        self.assertFalse(self.app.workspace.panels)
        self.assertNotIn(gap, bay.compact_bench_note[0])

    def test_wide_scope_names_the_arrow_and_instrument_control_to_adjust_scale(self):
        bay = self.window_lab(17)
        w, s = self.app.workspace, bay.session
        for code in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_F2):
            self.key(code)
        self.assertFalse(w.panels)
        self.assertIsNone(w.project(SCOPE_MORE.center))
        self.assertIn("Right arrow or click > on Scope", bay.compact_bench_note[0])
        self.key(pg.K_RIGHT)
        self.assertTrue(w.panels)
        self.assertEqual(s.scale, 0.2)
        self.click(w.project(SCOPE_MORE.center))
        self.click(w.project(SCOPE_FREEZE.center))
        self.key(pg.K_F2)
        self.assertIsNone(w.project(SCOPE_LESS.center))
        self.assertTrue(s.frozen)
        self.assertIn("open Scope [F2] and choose Resume", bay.compact_bench_note[0])
        self.assertIn("Left arrow or click < on Scope", bay.compact_bench_note[0])
        self.key(pg.K_SPACE)
        self.click(w.project(SCOPE_LESS.center))
        self.assertFalse(s.frozen)
        self.assertEqual(s.scale, 0.2)
        self.assertTrue(s.matches("A-"))

    def test_meter_lens_shows_real_strip_and_cannot_drop_a_tip_through_the_inset(self):
        bay = self.window_lab(3)
        w, s = self.app.workspace, bay.session
        self.key(pg.K_F2)
        for k in (pg.K_w, pg.K_TAB, pg.K_TAB, pg.K_TAB, pg.K_DOWN, pg.K_DOWN, pg.K_DOWN):
            self.key(k)
        spare = hole(0, 15, 4)
        self.assertEqual(bay.aim.target, spare)
        self.assertEqual(connection(s, spare)[:2], ("Connected to", "B"))
        self.assertTrue(LARGE.contains(w.lens.bounds))
        self.click(w.lens.bounds.center)
        self.app.draw()
        self.assertIsNone(w.lens.bounds)
        self.assertEqual((bay.aim.target, s.red, s.black), (spare, None, None))
        self.key(pg.K_z)
        self.assertIsNotNone(w.lens.bounds)
        self.key(pg.K_LEFT)
        self.assertEqual(connection(s, bay.aim.target)[0], "Unused strip")
        self.key(pg.K_RIGHT)
        self.key(pg.K_RETURN)
        self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
        self.assertEqual((s.red, bay.aim.target), (spare, pad("C")))
        self.click(BENCH_LENS.center)
        self.app.draw()
        self.assertIsNone(w.lens.bounds)
        self.key(pg.K_RETURN)
        self.assertEqual(compact_value(s), ("Live", "2.50 V"))
        before = s.settings(), s.read(), bay.drafts.path.read_bytes()
        for k in (pg.K_w, pg.K_z, pg.K_TAB):
            self.key(k)
        self.assertIsNotNone(w.lens.bounds)
        self.click(BENCH_VALUE.center)
        self.app.advance(.35)
        self.app.draw()
        self.assertTrue(w.panels)
        self.assertIsNone(w.lens.bounds)
        self.key(pg.K_F2)
        self.assertIsNotNone(w.lens.bounds)
        self.key(pg.K_ESCAPE)
        self.assertEqual((s.settings(), s.read(), bay.drafts.path.read_bytes()), before)

    def test_compact_meter_keeps_the_unit_sign_and_saved_value_during_review(self):
        bay = self.window_lab(2)
        w, s = self.app.workspace, bay.session
        self.key(pg.K_F2)
        self.assertEqual(compact_value(s), ("V", "Place red"))
        self.key(pg.K_a)
        self.assertEqual(compact_value(s), ("V", "Place black"))
        self.key(pg.K_b)
        self.assertEqual(compact_value(s), ("Live", "5.00 V"))
        for k in (pg.K_w, pg.K_TAB):
            self.key(k)
        self.assertEqual(connection(s, bay.aim.target)[:2], ("Occupied", "Black tip"))
        self.assertEqual(compact_value(s), ("Live", "5.00 V"))
        for k in (pg.K_ESCAPE, pg.K_RETURN, pg.K_RETURN, pg.K_s):
            self.key(k)
        self.assertEqual(compact_value(s), ("Live", "-5.00 V"))
        self.key(pg.K_RETURN)
        self.assertEqual(compact_value(s), ("Saved", "-5.00 V"))
        self.key(pg.K_F4)
        self.key(pg.K_END)
        self.assertIsNone(w.project(BENCH_HINT.center))
        self.assertEqual(w.lab_help.focus, 1)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_LEFT)
        self.assertEqual(compact_value(bay.displayed), ("Saved", "5.00 V"))
        self.assertEqual(s.history, ["5.00 V", "-5.00 V"])

    def test_wide_ammeter_reports_the_gap_as_the_player_corrects_the_tips(self):
        bay = self.window_lab(14)
        w, s = self.app.workspace, bay.session
        for code in (pg.K_p, pg.K_l, pg.K_3, pg.K_F2):
            self.key(code)
        self.assertFalse(w.panels)
        self.assertEqual(compact_value(s), ("mA", "Supply off"))
        for code in (pg.K_a, pg.K_b, pg.K_p):
            self.key(code)
        self.assertFalse(s.powered)
        self.assertEqual(compact_value(s), ("mA", "Check tips"))
        for code in (pg.K_BACKSPACE, pg.K_d, pg.K_a):
            self.key(code)
        self.assertEqual(compact_value(s), ("mA", "Reversed"))
        self.click(w.project(SWAP_TIPS.center))
        self.assertTrue(s.matches("AD"))
        self.assertEqual(compact_value(s), ("mA", "Gap ready"))
        self.click(w.project(POWER_SWITCH.center))
        self.assertEqual(compact_value(s), ("Live", "2.50 mA"))
        self.key(pg.K_RETURN)
        self.assertEqual(s.history, ["2.50 mA"])

    def test_power_audit_names_and_recovers_an_open_current_path(self):
        bay = self.window_lab(15)
        w, s = self.app.workspace, bay.session
        for shortcut in (pg.K_p, pg.K_2, pg.K_e, pg.K_d, pg.K_RETURN, pg.K_RETURN, pg.K_l, pg.K_3):
            self.key(shortcut)
        self.assertEqual(s.history, ["666.67 Ω"])
        self.assertEqual((s.linked, s.powered, s.mode), (False, False, "mA"))

        def probe(contact):
            self.click(w.project(point(contact)))
            self.app.draw()

        red = hole(0, 21, pad("+")[3])
        unused = hole(0, pad("D")[2] + 1, 9)
        probe(red)
        probe(unused)
        self.assertEqual((s.red, s.black, s.read().fault_tip), (red, unused, "black"))
        self.assertIn("Choose Move black", bay.bench_note[0])
        self.assertEqual(compact_value(s), ("mA", "Open loop"))
        with patch.object(bench_instruments, "center", wraps=bench_instruments.center) as drawn:
            self.app.draw()
        self.assertIn("OPEN LOOP", [call.args[1] for call in drawn.call_args_list])

        self.key(pg.K_F2)
        self.assertFalse(w.panels)
        self.assertIn("Open loop", bay.compact_bench_note[0])
        for _ in range(2):
            self.click(w.project(POWER_SWITCH.center))
            with patch.object(bay.motion, "recover", wraps=bay.motion.recover) as recovery:
                self.app.draw()
            self.assertIn(MOVE_TIP["black"], [call.args[1] for call in recovery.call_args_list])
        self.assertFalse(s.powered)
        self.assertEqual((s.red, s.black, s.history), (red, unused, ["666.67 Ω"]))

        self.click(w.project(MOVE_TIP["black"].center))
        d_strip = hole(0, pad("D")[2], 9)
        probe(d_strip)
        self.assertEqual((s.red, s.black, compact_value(s)), (red, d_strip, ("mA", "Gap ready")))
        self.click(w.project(POWER_SWITCH.center))
        self.assertEqual(s.read().branch_ma, (5, 2.5))
        self.assertEqual(compact_value(s), ("Live", "7.50 mA"))

    def test_docked_lab_help_replaces_the_old_hint_art_until_closed(self):
        bay = self.window_lab(3)
        w, s = self.app.workspace, bay.session

        def pixels():
            return pg.image.tobytes(self.surface.subsurface(BENCH_HINT), "RGB")

        closed = pixels()
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_F4, mod=0))
        self.app.advance(.025)
        self.app.draw()
        self.assertFalse(w.cover.inflate(8, 8).colliderect(BENCH_HINT))
        background = pg.Surface(BENCH_HINT.size)
        background.fill(self.surface.get_at((BENCH_HINT.left - 4, BENCH_HINT.centery)))
        self.assertEqual(pixels(), pg.image.tobytes(background, "RGB"))
        self.assertNotEqual(pixels(), closed)
        self.assertEqual((w.drawer, s.hints), ("help", 0))
        self.key(pg.K_ESCAPE)
        self.assertEqual(pixels(), closed)

        self.key(pg.K_F4)
        choice = BENCH_HINT.copy()
        choice.center = w.project(choice.center)
        self.assertEqual(pg.image.tobytes(self.surface.subsurface(choice), "RGB"), closed)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        self.app.advance(.040)
        self.app.draw()
        shown = choice.clip(w.cover)
        self.assertTrue(shown.collidepoint(choice.center))
        plain = pg.Surface(shown.size)
        plain.fill(self.surface.get_at((choice.left - 7, choice.centery)))
        self.assertEqual(pg.image.tobytes(self.surface.subsurface(shown), "RGB"),
                         pg.image.tobytes(plain, "RGB"))
        self.assertEqual(pixels(), closed)
        self.click(choice.center)
        self.app.draw()
        self.assertEqual(s.hints, 0)
        self.key(pg.K_F4)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        self.app.advance(.040)
        self.app.draw()
        self.click(BENCH_HINT.center)
        self.app.draw()
        self.assertEqual((w.drawer, s.hints), (None, 1))
        self.assertTrue(self.game.hint_visit)

    def test_full_width_lab_help_shows_price_and_never_probes_through_the_menu(self):
        bay = self.window_lab(3)
        workspace = self.app.workspace
        self.key(pg.K_F2)
        pad_pos = workspace.project(point(pad("A")))
        original = bay.session.settings()
        self.click(BENCH_HELP.center)
        self.app.draw()
        self.assertEqual(workspace.drawer, "help")
        self.assertIsNone(workspace.project(point(pad("A"))))
        self.click(workspace.project(BENCH_HINT.center))
        self.app.advance(.3)
        self.app.draw()
        self.assertEqual(bay.hints, 0)
        self.assertIsNone(self.game.hint_visit)

        def open_help():
            self.click(BENCH_HELP.center)
            self.app.advance(.3)
            self.app.draw()
            self.assertEqual(workspace.drawer, "help")

        open_help()
        self.click(pad_pos)
        self.assertIsNone(workspace.drawer)
        self.assertEqual(bay.session.settings(), original)
        open_help()
        self.key(pg.K_ESCAPE)
        self.assertIsNone(workspace.drawer)
        self.assertIs(workspace.active, bay)
        open_help()
        self.click(workspace.project(FIELD_GUIDE.center))
        self.app.draw()
        self.assertEqual(bay.screen, "guide")
        self.key(pg.K_F1)
        self.assertFalse(workspace.panels)
        for attempt in range(2):
            open_help()
            self.assertIn("Free" if attempt else "Costs 1 star", bay.hint_caption())
            with patch.object(board_buttons, "draw", wraps=board_buttons.draw) as paint:
                self.click(workspace.project(BENCH_HINT.center))
                self.app.draw()
            self.assertIn("< Map", [call.args[2] for call in paint.call_args_list])
            self.assertIsNone(workspace.active)
            self.assertTrue(self.game.hint_visit.wide)
            self.assertEqual(bay.hints, 1)
            self.dismiss_dialogue()
            self.assertFalse(workspace.panels)
        self.assertEqual(bay.session.settings(), {**original, "tried_hint": True})

    def test_wide_bench_names_the_visible_recovery_for_a_rejected_held_wave(self):
        bay = self.window_lab(20)
        workspace, s = self.app.workspace, bay.session
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_RIGHT, pg.K_RIGHT, pg.K_SPACE, pg.K_F2):
            self.key(key)
        self.assertTrue(s.frozen)
        self.assertFalse(workspace.panels)
        self.assertIsNone(workspace.project(SCOPE_FREEZE.center))
        self.click(BENCH_LOG.center)
        self.app.draw()
        reason = "A shows the input before the resistor. Keep black on ground. Choose Move red and touch B for the output."
        self.assertEqual(bay.compact_bench_note[0], "Press Space or open Scope [F2] and choose Resume. " + reason)
        self.assertEqual(bay.bench_note[0], "Press Resume first. " + reason)
        self.assertEqual((s.history, s.hints), ([], 0))
        self.click(workspace.controls["guide"].center)
        self.app.advance(.25)
        self.app.draw()
        self.assertTrue(workspace.panels)
        self.assertTrue(s.frozen)
        self.assertEqual(workspace.project(SCOPE_FREEZE.center), SCOPE_FREEZE.center)
        self.click(SCOPE_FREEZE.center)
        self.app.draw()
        self.assertFalse(s.frozen)
        self.assertEqual((s.black, s.history, s.hints), (pad("-"), [], 0))
        self.assertIn("Move red", bay.bench_note[0])

    def test_reading_help_and_logging_leave_the_board_and_probes_in_place(self):
        bay = self.window_lab(1)
        workspace = self.app.workspace
        self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = True
        self.key(pg.K_F2)
        for name in "+-":
            self.click(workspace.project(point(pad(name))))
            self.app.draw()
        before = bay.session.settings()
        self.click(BENCH_HELP.center)
        self.app.draw()
        self.assertIn("Free", bay.hint_caption())
        self.click(workspace.project(BENCH_HINT.center))
        self.app.draw()
        visit = self.game.hint_visit
        self.assertTrue(visit.wide)
        self.assertTrue(visit.paused)
        self.assertGreater(visit.bubble.top, LARGE.bottom)
        close = visit.controls[2].center
        self.click(close, dismiss_dialogue=False)
        self.app.draw()
        self.click(close)
        self.app.draw()
        self.assertEqual(bay.session.history, [])
        self.app.advance(.4)
        self.click(BENCH_LOG.center)
        self.app.draw()
        self.assertTrue(self.game.hint_visit.wide)
        self.assertEqual(self.game.hint_visit.title, "Reading logged")
        self.assertEqual(bay.session.history, ["5.00 V"])
        self.dismiss_dialogue()
        self.assertFalse(workspace.panels)
        self.assertEqual(workspace.board_frame(), LARGE)
        self.assertEqual(bay.session.settings(), before)
        self.assertEqual(bay.hints, 0)
        self.click(BENCH_HELP.center)
        self.app.draw()
        self.assertIsNone(workspace.project(BENCH_HINT.center))

    def test_reading_help_keeps_queued_enter_aliases_until_the_bench_is_drawn(self):
        for closing_key in (pg.K_RETURN, pg.K_ESCAPE):
            with self.subTest(closing_key=closing_key):
                bay = self.window_lab(4)
                s = bay.session
                for key in (pg.K_a, pg.K_b, pg.K_RETURN, pg.K_RETURN, pg.K_BACKSPACE, pg.K_b, pg.K_c):
                    self.key(key)
                self.assertEqual((s.index, s.history, s.read().value), (1, ["1.25 V"], 3.75))
                workspace = self.app.workspace
                self.key(pg.K_F2)
                self.click(BENCH_HELP.center)
                self.app.advance(.42)
                self.app.draw()
                self.assertIn("Reading help", bay.hint_caption())
                self.click(workspace.project(BENCH_HINT.center))
                self.app.draw()
                self.app.advance(.84)
                self.app.draw()
                self.assertEqual((self.game.hint_visit.title, s.hints), ("Hint", 0))

                before = s.settings(), s.previous.copy(), s.hints, bay.drafts.path.read_bytes()
                keys = ((pg.K_RETURN, pg.K_KP_ENTER, pg.K_RETURN) if closing_key == pg.K_RETURN
                        else (pg.K_ESCAPE, pg.K_RETURN))
                for key in keys:
                    for kind in (pg.KEYDOWN, pg.KEYUP):
                        self.app.event(pg.event.Event(kind, key=key, mod=0, repeat=False))
                if closing_key == pg.K_RETURN:
                    self.assertIsNone(self.game.hint_visit)
                    self.assertEqual(s.history, ["1.25 V"])
                    self.assertEqual(before, (s.settings(), s.previous, s.hints, bay.drafts.path.read_bytes()))
                    self.app.draw()
                    self.key(pg.K_RETURN)
                self.assertEqual((s.history, s.previous, s.hints), (["1.25 V", "3.75 V"], before[1], 0))

    def test_save_retry_preserves_a_lifted_probe_and_a_live_reading(self):
        bay = self.window_lab(1)
        workspace = self.app.workspace
        self.key(pg.K_F2)
        with patch("battery_quest.meter_bay.bench_drafts.write_progress", return_value=False):
            for name in "+-":
                self.click(workspace.project(point(pad(name))))
                self.app.draw()
            self.key(pg.K_TAB)
            self.assertTrue(bay.drafts.error)
            self.assertEqual((bay.session.read().value, bay.session.moving), (5, "red"))
            before = bay.session.settings()
            self.app.event(pg.event.Event(pg.QUIT))
            self.app.draw()
            self.key(pg.K_END)
            self.key(pg.K_KP_ENTER)
            self.assertEqual(self.app.quit_prompt.failed, ("Meter Bay",))
            self.key(pg.K_ESCAPE)
        self.click(workspace.save_status.rect.center)
        self.app.draw()
        self.assertFalse(workspace.panels or bay.drafts.error or self.app.pending_quit_saves())
        self.assertEqual(bay.session.settings(), before)
        self.assertEqual((bay.session.read().value, bay.session.moving), (5, "red"))

    def test_map_acknowledges_a_returned_probe_only_after_saving(self):
        bay = self.start_lab(1)
        with patch("battery_quest.meter_bay.bench_drafts.write_progress", return_value=False):
            for name in "+-":
                self.click(point(pad(name)))
            self.click(BUTTONS["move_black"])
            self.assertEqual(bay.session.moving, "black")
            before = bay.session.settings()
            self.click((58, 36))
            self.assertEqual(self.game.mode, "map")
            self.assertTrue(bay.drafts.error)
        self.assertIsNone(bay.session.moving)
        with (patch.object(board_text, "show", wraps=board_text.show) as show,
              patch.object(self.app.canvas, "text", wraps=self.app.canvas.text) as labels):
            self.app.draw()
        self.assertIn("Save pending · Black probe returned", [call.args[2] for call in show.call_args_list])
        self.assertIn("Level draft", [call.args[0] for call in labels.call_args_list])

        self.click((153, 34))
        self.assertFalse(bay.drafts.error)
        self.assertTrue(bay.drafts.path.is_file())
        with patch.object(board_text, "show", wraps=board_text.show) as show:
            self.app.draw()
        self.assertIn("Saved · Black probe returned", [call.args[2] for call in show.call_args_list])
        self.click_stop(1)
        self.assertEqual((bay.session.settings(), bay.session.read().value), (before, 5))

    def test_resume_confirm_cannot_log_a_reading_before_the_bench_draws(self):
        for arrival in ("steady", "wipe", "ferry"):
            with self.subTest(arrival=arrival):
                bay = self.window_lab(4)
                w, s = self.app.workspace, bay.session
                self.app.settings["entry_animation"] = True
                self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = arrival == "steady"
                for key in (pg.K_a, pg.K_b, pg.K_RETURN, pg.K_RETURN, pg.K_b, pg.K_c, pg.K_F2):
                    self.key(key)
                self.assertEqual(s.history, ["1.25 V"])
                original = s.settings(), s.read(), s.history.copy()

                def send(*keys):
                    for key in keys:
                        self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=0))

                if arrival == "ferry":
                    # Return through the Star Book without redrawing any intervening scene.
                    send(pg.K_ESCAPE, pg.K_TAB, pg.K_s, pg.K_LEFT, pg.K_RETURN)
                else:
                    self.click(w.project(MOVE_TIP["black"].center))
                    self.assertEqual(s.moving, "black")
                    self.click((58, 36))
                    self.key(pg.K_RETURN)
                self.assertEqual(self.game.entry.verb, "Resume")
                send(pg.K_KP_ENTER)
                if arrival == "ferry":
                    self.assertIsNotNone(self.game.travel)
                    send(pg.K_SPACE)
                elif arrival == "wipe":
                    self.app.advance(.47)
                    self.app.draw()
                    self.assertIsNotNone(self.game.entry)
                    self.assertEqual(self.game.mode, "bay")
                    send(pg.K_RETURN)
                send(pg.K_RETURN, pg.K_KP_ENTER)
                self.assertIsNone(self.game.entry)
                self.assertIsNone(self.game.travel)
                self.assertEqual(self.game.mode, "bay")
                self.assertIsNone(s.moving)
                self.assertEqual((s.settings(), s.read(), s.history), original)
                self.app.draw()
                self.key(pg.K_KP_ENTER)
                self.assertEqual(s.history, ["1.25 V", "3.75 V"])

    def test_scope_resume_keeps_the_saved_setup_until_the_bench_is_visible(self):
        for arrival in ("steady", "shutter", "skip"):
            with self.subTest(arrival=arrival):
                self.check_scope_resume_handoff(arrival)

    def check_scope_resume_handoff(self, arrival):
        bay = self.window_lab(18)
        app, s = self.app, bay.session
        app.settings["entry_animation"] = True
        steady = arrival == "steady"
        app.settings["reduced_motion"] = bay.c.reduced_motion = steady
        for key in (pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_4, pg.K_s, pg.K_RETURN):
            self.key(key)
        self.assertEqual(s.history, ["2.50 V"])
        self.assertTrue(s.scope_reversed)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_RETURN)
        self.assertEqual(self.game.entry.verb, "Resume")
        self.assertIn("Swap tips", self.game.entry.goal)
        app.present(.49)
        before = s.settings(), s.history.copy(), s.previous.copy(), bay.drafts.path.read_bytes()

        def tap(key):
            for kind in (pg.KEYDOWN, pg.KEYUP):
                app.event(pg.event.Event(kind, key=key, mod=0, repeat=False))

        tap(pg.K_RETURN)
        if not steady:
            if arrival == "shutter":
                app.advance(.47)
                app.present(0)
            self.assertIsNotNone(self.game.entry)
            tap(pg.K_KP_ENTER)
        self.assertIsNone(self.game.entry)
        for key in (pg.K_s, pg.K_p, pg.K_4, pg.K_TAB, pg.K_SPACE, pg.K_BACKSPACE, pg.K_a):
            tap(key)
        covered = app.workspace.project(point(pad("A")))
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            app.event(pg.event.Event(kind, pos=covered, button=3))
        self.assertEqual((s.settings(), s.history, s.previous, bay.drafts.path.read_bytes()), before)
        self.assertTrue(s.scope_reversed)
        self.assertIsNone(s.moving)
        app.present(.018)
        if arrival == "skip":
            self.assertEqual(app.transition.outgoing.get_alpha(), 64)
        self.key(pg.K_s)
        self.assertEqual((s.red, s.black), (pad("A"), pad("-")))
        self.key(pg.K_RETURN)
        self.assertEqual((s.history, s.hints), (["2.50 V", "4.00 Vpp  ·  1000 Hz"], 0))

    def test_probe_rejections_and_reduced_motion(self):
        bay = self.window_lab(6)
        self.key(pg.K_F2)
        workspace = self.app.workspace
        edge = workspace.project((406, 306))
        scaled = tuple(round(round(k * .75) / .75) for k in edge)
        self.click(scaled)
        self.assertEqual(bay.session.red, hole(0, 15, 2))
        self.click(workspace.project((377, 306)))
        self.app.draw()
        self.assertIn("insulated", bay.session.message)
        self.assertIsNone(bay.session.black)
        self.assertLess(bay.motion.progress("miss"), 1)
        self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = True
        self.key(pg.K_p)
        self.key(pg.K_2)
        self.assertFalse(bay.motion.times)
        self.assertEqual(bay.motion.knob, 0)
        self.assertEqual(bay.session.mode, "Ω")

    def test_dial_reverses_from_its_visible_position(self):
        bay = self.window_lab(11)
        self.click(MODE_KEYS["mA"].center)
        self.app.draw()
        self.app.advance(.05)
        self.app.draw()
        position = bay.motion.knob
        self.assertTrue(-1 < position < 1)
        self.assertEqual(bay.session.mode, "mA")
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_1, mod=0))
        self.app.draw()
        self.assertAlmostEqual(bay.motion.knob, position)
        self.assertEqual(bay.session.mode, "V")
        self.app.advance(.26)
        self.app.draw()
        self.assertEqual(bay.motion.knob, -1)

    def test_both_scope_keys_reveal_the_wave_only_when_the_switch_is_allowed(self):
        bay = self.window_lab(16)
        s, w = bay.session, self.app.workspace
        for k in (pg.K_a, pg.K_MINUS, pg.K_TAB, pg.K_F2):
            self.key(k)
        original = s.settings(), s.read(), bay.drafts.path.read_bytes()
        for k in (pg.K_4, pg.K_KP4, pg.K_2, pg.K_p, pg.K_RETURN):
            self.key(k)
            self.assertFalse(w.panels)
            self.assertEqual(s.moving, "red")
            self.assertTrue(s.blocked_edit)
            self.assertIn("Esc", bay.bench_note[0])
            self.assertEqual((s.settings(), s.read(), bay.drafts.path.read_bytes()), original)
        self.key(pg.K_ESCAPE)
        self.assertFalse(s.blocked_edit)
        for k, mode in ((pg.K_KP4, "Scope"), (pg.K_4, "V")):
            self.key(k)
            self.assertTrue(w.panels)
            self.assertEqual(s.mode, mode)
            self.assertEqual((s.red, s.black), (pad("A"), pad("-")))
            self.key(pg.K_F2)

    def test_refused_settings_show_the_control_that_restores_editing(self):
        bay = self.window_lab(20)
        s = bay.session
        for k in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_TAB):
            self.key(k)
        old = s.settings()
        for rect in (POWER_SWITCH, GENERATOR, SWAP_TIPS, SCOPE_MORE, SCOPE_FREEZE, LOG_READING):
            self.click(rect.center)
            self.app.draw()
            self.assertEqual((s.settings(), s.moving, s.hints), (old, "red", 0))
            self.assertTrue(s.blocked_edit)
            self.assertTrue(self.highlighted(MOVE_TIP["red"]))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_SPACE)
        self.key(pg.K_m)
        before = s.settings(), bay.scope_anchor, s.history.copy(), s.hints
        for rect in (POWER_SWITCH, GENERATOR, CLEAR_TIPS, SWAP_TIPS, SCOPE_LESS, SCOPE_MORE):
            self.click(rect.center)
            self.app.draw()
            self.assertEqual((s.settings(), bay.scope_anchor, s.history, s.hints), before)
            self.assertIn("Resume", bay.bench_note[0])
            self.assertTrue(self.highlighted(SCOPE_FREEZE))
        self.click(SCOPE_FREEZE.center)
        self.app.draw()
        self.assertFalse(s.frozen or s.blocked_edit)
        self.assertEqual(s.settings(), old)

    def test_mark_and_peak_keys_depress_the_actual_keycaps(self):
        bay = self.window_lab(16)
        for k in (pg.K_4, pg.K_a, pg.K_MINUS):
            self.key(k)
        for k in (pg.K_m, pg.K_UP, pg.K_DOWN):
            self.key(k)
            self.assertIn("Freeze", bay.bench_note[0])
            self.assertTrue(self.highlighted(SCOPE_FREEZE))
            self.assertIsNone(bay.scope_anchor)
            self.assertFalse(bay.session.frozen)
        self.key(pg.K_SPACE)
        old = bay.session.settings()
        for k, rect in ((pg.K_UP, PEAK_BUTTONS[0]), (pg.K_m, MARK_TIME), (pg.K_DOWN, PEAK_BUTTONS[1])):
            self.app.event(pg.event.Event(pg.KEYDOWN, key=k, mod=0))
            self.app.advance(.035)
            self.app.draw()
            self.assertEqual(bay.c.press_point, rect.center)
            self.assertEqual(bay.session.settings(), old)
        self.assertEqual(bay.scope_anchor.name, "High")
        low = scope_marks(bay.session.read(), old["scale"])[1]
        self.assertEqual(bay.scope_cursor, low.pos)
        self.assertIn("Half a cycle", scope_gap(bay.scope_anchor, low, bay.session.read()))

    def test_partial_wave_explains_missing_peaks_and_marks_without_a_hidden_button(self):
        bay = self.window_lab(20)
        for k in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_SPACE, pg.K_DOWN):
            self.key(k)
        self.assertIn("Press M", bay.bench_note[0])
        self.assertIsNone(bay.scope_cursor)
        self.assertIsNone(bay.scope_anchor)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_m, mod=0))
        self.app.draw()
        self.assertEqual(bay.c.press_point, MARK_TIME.move(PEAK_BUTTONS[0].x - MARK_TIME.x, 0).center)
        self.assertEqual(bay.scope_anchor.ms, 0)
        self.assertFalse(bay.session.message)

    def test_scale_selector_reverses_mid_step_without_delaying_the_reading(self):
        bay = self.window_lab(16)
        for k in (pg.K_4, pg.K_a, pg.K_MINUS):
            self.key(k)
        s = bay.session
        reading = s.read()
        self.assertEqual((s.scale, bay.motion.scale_position), (.2, 1))
        self.click(SCOPE_MORE.center)
        self.app.draw()
        self.app.advance(.055)
        self.app.draw()
        position = bay.motion.scale_position
        self.assertTrue(1 < position < 2)
        self.assertEqual((s.scale, s.read()), (.5, reading))
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_LEFT, mod=0))
        self.app.draw()
        self.assertEqual(bay.motion.scale_position, position)
        self.assertEqual((s.scale, s.read()), (.2, reading))
        self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = True
        steps = ((pg.K_LEFT, .1, 0), (pg.K_LEFT, .1, 0), (pg.K_RIGHT, .2, 1),
                 (pg.K_RIGHT, .5, 2), (pg.K_RIGHT, 1, 3), (pg.K_RIGHT, 2, 4),
                 (pg.K_RIGHT, 5, 5), (pg.K_RIGHT, 5, 5), (pg.K_LEFT, 2, 4))
        for key, scale, notch in steps:
            self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=0))
            self.app.draw()
            self.assertEqual((s.scale, bay.motion.scale_position), (scale, notch))
            self.assertFalse(bay.motion.times)
            self.assertEqual(s.read(), reading)

    def test_held_wave_remains_marked_when_hidden_shortcuts_cannot_edit(self):
        bay = self.window_lab(16)
        for k in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_SPACE, pg.K_UP, pg.K_m, pg.K_DOWN, pg.K_F2):
            self.key(k)
        s = bay.session
        old = bay.scope_anchor, bay.scope_cursor, s.settings(), s.hints
        for k in (pg.K_4, pg.K_KP4, pg.K_p, pg.K_LEFT, pg.K_RIGHT, pg.K_TAB, pg.K_s, pg.K_BACKSPACE):
            self.key(k)
            self.assertFalse(self.app.workspace.panels)
            self.assertEqual((bay.scope_anchor, bay.scope_cursor, s.settings(), s.hints), old)
            self.assertIn("Space", bay.bench_note[0])
        self.key(pg.K_UP)
        self.assertTrue(self.app.workspace.panels)
        self.assertEqual((bay.scope_anchor, bay.scope_cursor), (old[0], old[0].pos))
        self.assertFalse(s.message)
        self.key(pg.K_DOWN)
        self.assertEqual((bay.scope_anchor, bay.scope_cursor, s.settings(), s.hints), old)
        self.key(pg.K_SPACE)
        self.assertIsNone(bay.scope_anchor)
        self.assertFalse(s.frozen)

    def test_keyboard_aim_revives_after_a_blocked_switch_without_losing_the_landing(self):
        bay = self.window_lab(16)
        for k in (pg.K_a, pg.K_MINUS, pg.K_F2, pg.K_w, pg.K_TAB):
            self.key(k)
        s, w = bay.session, self.app.workspace
        old = s.settings(), bay.aim.target
        self.key(pg.K_4)
        self.assertFalse(w.panels)
        self.assertIn("Esc", bay.bench_note[0])
        self.assertEqual((s.settings(), bay.aim.target), old)
        self.assertEqual(bay.next_action()[0], "Place red")
        self.assertFalse(bay.log_paused)
        self.key(pg.K_TAB)
        self.assertFalse(s.blocked_edit)
        self.assertNotEqual(bay.aim.target, old[1])
        self.key(pg.K_ESCAPE)
        self.assertEqual(s.settings(), old[0])
        self.assertFalse(s.moving or bay.aim.target)

    def test_scale_presses_never_flash_over_the_measurement_panel(self):
        bay = self.window_lab(16)
        for k in (pg.K_4, pg.K_a, pg.K_MINUS):
            self.key(k)
        numbers = self.surface.subsurface((960, 348, 280, 82))
        before = pg.image.tobytes(numbers, "RGB")
        old = bay.session.read()
        for reduced in (False, True):
            bay.c.reduced_motion = self.app.settings["reduced_motion"] = reduced
            for action in (pg.K_RIGHT, (SCOPE_LESS.centerx, SCOPE_LESS.y + 1)):
                if isinstance(action, int):
                    self.app.event(pg.event.Event(pg.KEYDOWN, key=action, mod=0))
                    rect = SCOPE_MORE
                else:
                    self.click(action)
                    rect = SCOPE_LESS
                strip = self.surface.subsurface((rect.x, rect.top, rect.width, 4))
                frames = set()
                for _ in range(13):
                    self.app.advance(.02)
                    self.app.draw()
                    self.assertEqual(bay.session.read(), old)
                    self.assertTrue(pg.image.tobytes(numbers, "RGB") == before)
                    frames.add(pg.image.tobytes(strip, "RGB"))
                if reduced:
                    self.assertEqual(len(frames), 1)
                else:
                    self.assertGreaterEqual(len(frames), 5)
            self.assertEqual(bay.session.scale, .2)

    def test_scope_controls_reveal_the_meter_without_disturbing_a_pair(self):
        bay = self.window_lab(16)
        workspace = self.app.workspace
        self.click(BIG_BENCH.center)
        self.assertFalse(workspace.panels)
        self.assertIsNone(workspace.project(BUTTONS["scope"]))
        self.assertIn("Open Meter [F2] and choose Scope, or press 4.", bay.compact_bench_note[0])
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_F2):
            self.key(key)
        self.assertFalse(workspace.panels)
        self.assertIsNone(workspace.project(SCOPE_FREEZE.center))
        self.assertIn("Open Scope [F2] to see the trace, then choose Freeze. Or press Space.",
                      bay.compact_bench_note[0])
        pair = bay.session.red, bay.session.black
        self.key(pg.K_SPACE)
        self.assertTrue(self.app.workspace.panels and bay.session.frozen)
        self.assertEqual((bay.session.red, bay.session.black), pair)
        self.key(pg.K_UP)
        self.key(pg.K_m)
        anchor = bay.scope_anchor
        self.assertIsNotNone(anchor)
        self.key(pg.K_F2)
        self.key(pg.K_DOWN)
        self.assertEqual(bay.scope_anchor, anchor)
        self.assertTrue(self.app.workspace.panels)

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
            for i, mode in enumerate(("V", "Ω", "mA")):
                with self.subTest(mode=mode):
                    self.click((533 + i * 215, 242))
                    self.app.draw()
                    self.assertEqual(self.game.hint_visit.lines, DMM_LESSONS[mode])
                    self.dismiss_dialogue()
                    self.assertEqual(bay.screen, "guide")
            self.click((999, 119))
            self.assertEqual(bay.screen, "bench")
            self.assertEqual(bay.session.settings(), settings)
            self.assertEqual(bay.session.hints, 0)

    def test_live_examples_work_with_keys_and_clicks_without_changing_the_real_lab(self):
        bay = self.start_lab(16)
        self.app.settings["reduced_motion"] = bay.c.reduced_motion = True
        self.key(pg.K_b)
        self.key(pg.K_F1)
        saved = bay.session.settings()

        def press(key, **kwargs):
            self.app.event(pg.event.Event(pg.KEYDOWN, key=key, **kwargs))
            self.app.advance(.18)
            self.app.draw()

        def click(pos):
            self.click(pos, dismiss_dialogue=False)
            self.app.advance(.18)
            self.app.draw()

        for i, mode in enumerate(("V", "Ω", "mA", "Scope")):
            with self.subTest(mode=mode):
                click((497 + i * 161, 242))
                visit = self.game.hint_visit
                demo = visit.illustration
                self.assertEqual(demo.mode, mode)
                self.assertIsNot(demo.example, bay.session)
                for page in range(len(visit.lines)):
                    if page:
                        press(pg.K_RIGHT)
                    self.assertEqual(demo.page, page)
                    self.assertTrue(all(rect.top > 604 for rect, _ in bay.c.targets))
                example = demo.example
                if mode == "V":
                    self.assertEqual(example.read().value, -5)
                    press(pg.K_s, repeat=True)
                    press(pg.K_s, mod=pg.KMOD_CTRL)
                    self.assertEqual(example.read().value, -5)
                    click(TRY.center)
                    self.assertEqual(example.read().value, 5)
                    press(pg.K_LEFT)
                    press(pg.K_RIGHT)
                    self.assertEqual(demo.example.read().value, -5)
                elif mode == "Ω":
                    self.assertIn("OL", example.read().error)
                    click(point(pad("B")))
                    self.assertEqual(example.read().value, 1000)
                    press(pg.K_b)
                    self.assertIn("OL", example.read().error)
                elif mode == "mA":
                    press(pg.K_s)
                    self.assertAlmostEqual(example.read().value, -5)
                    click(POWER_SWITCH.center)
                    self.assertFalse(example.powered)
                    click(TRY.center)
                    self.assertEqual(example.current_step(), "power")
                    press(pg.K_p)
                    self.assertAlmostEqual(example.read().value, 5)
                    press(pg.K_r)
                    self.assertAlmostEqual(demo.example.read().value, -5)
                else:
                    high, low = scope_marks(example.read(), example.scale)
                    click(HIGH.center)
                    self.assertEqual(demo.cursor, high.pos)
                    click(low.pos)
                    self.assertEqual(demo.cursor, low.pos)
                press(pg.K_ESCAPE)
                self.assertIsNone(self.game.hint_visit)
                self.assertEqual(bay.screen, "guide")
                self.assertEqual(bay.session.settings(), saved)
                self.assertEqual(bay.session.history, [])
                self.assertEqual(bay.hints, 0)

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
            self.click((990, 240))
            self.app.draw()
            self.assertEqual(self.game.hint_visit.lines, SCOPE_LESSON)
            self.dismiss_dialogue()
            self.click((999, 119))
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

    def bench_note(self):
        """Read the coaching panel and let the control highlight render."""
        self.app.advance(0.25)
        with patch("battery_quest.meter_bay.meter_bay.wrap") as lines:
            self.app.draw()
        return lines.call_args.args[1]

    def highlighted(self, rect):
        """Sample the gold outline above the control's normal hit area."""
        return self.surface.get_at((rect.centerx, rect.top - 3)) == pg.Color(GOLD)

    def test_scope_notes_follow_wrong_contacts_pending_move_and_cancel(self):
        """Never point to Freeze while the player is trying to place a probe."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.best.update(dict.fromkeys(range(1, 16), 3))
            self.click_stop(16)
            self.click(BUTTONS["scope"])
            self.click(point(pad("-")))
            self.assertIn("Clear tips", self.bench_note())
            self.assertTrue(self.highlighted(CLEAR_TIPS))
            self.click(CLEAR_TIPS.center)
            self.click(point(pad("B")))
            self.click(point(pad("-")))
            self.click(BUTTONS["freeze"])
            self.assertTrue(bay.session.frozen)
            self.assertIn("Resume", self.bench_note())
            self.assertTrue(self.highlighted(SCOPE_FREEZE))
            self.click(BUTTONS["freeze"])
            self.click(point(pad("-")))
            self.click(point(pad("A")))
            self.assertIn("Swap tips", self.bench_note())
            self.assertTrue(self.highlighted(SWAP_TIPS))
            self.click(BUTTONS["swap"])
            self.assertIn("Freeze", self.bench_note())
            self.assertTrue(self.highlighted(SCOPE_FREEZE))
            self.click(BUTTONS["move_black"])
            self.assertIn("Move black", self.bench_note())
            self.assertFalse(self.highlighted(SCOPE_FREEZE))
            self.click(point(pad("A")))
            self.assertIn("holds red", self.bench_note())
            self.assertFalse(self.highlighted(SCOPE_FREEZE))
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
            self.assertIn("Freeze", self.bench_note())
            self.assertTrue(self.highlighted(SCOPE_FREEZE))
            self.click(BUTTONS["freeze"])
            self.click(LOG_OR_NEXT)
            self.assertTrue(bay.session.logged)
            self.assertEqual(bay.session.hints, 0)

    def test_probe_corrections_follow_polarity_power_and_guidance(self):
        """Direct players to a safe swap only when the requested direction matters."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.best.update(dict.fromkeys(range(1, 12), 3))
            self.click_stop(1)
            self.click(point(pad("B")))
            self.click(point(pad("+")))
            note = self.bench_note()
            self.assertIn("-5.00 V", note)
            self.assertIn("Swap tips", note)
            self.assertTrue(self.highlighted(SWAP_TIPS))
            self.click(BUTTONS["swap"])
            self.assertIn("Log reading", self.bench_note())
            self.assertFalse(self.highlighted(SWAP_TIPS))
            bay.choose(3, restart=True)
            self.click(point(pad("-")))
            self.click(point(pad("B")))
            self.assertIsNone(bay.probe_recovery())
            self.ask_hint()
            self.assertEqual(bay.probe_recovery(), SWAP_TIPS)
            bay.choose(6, restart=True)
            self.click(BUTTONS["power"])
            self.click(BUTTONS["Ω"])
            self.click(point(pad("B")))
            self.click(point(pad("A")))
            self.assertTrue(bay.session.matches("AB"))
            self.assertIsNone(bay.probe_recovery())
            bay.choose(11, restart=True)
            self.click(BUTTONS["mA"])
            self.click(point(pad("A")))
            self.click(point(pad("+")))
            self.assertIn("Swap tips", self.bench_note())
            self.assertTrue(self.highlighted(SWAP_TIPS))
            self.click(BUTTONS["power"])
            self.assertIn("Power down", self.bench_note())
            self.assertTrue(self.highlighted(POWER_SWITCH))
            self.assertFalse(self.highlighted(SWAP_TIPS))
            self.click(BUTTONS["power"])
            self.click(BUTTONS["swap"])
            self.click(BUTTONS["power"])
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.session.history, ["5.00 mA"])

    def test_last_log_and_rejected_pair_survive_a_relaunch_without_spending_a_hint(self):
        with tempfile.TemporaryDirectory() as folder:
            bay = self.open_bay(folder)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 5), 3)))
            bay = self.open_bay(folder)
            self.click_stop(5)
            self.click(point(pad("A")))
            self.click((58, 36))
            self.click_stop(4)
            self.app.draw()
            self.dismiss_dialogue()
            for key in (pg.K_a, pg.K_b, pg.K_RETURN, pg.K_RETURN, pg.K_c, pg.K_b):
                self.key(key)
            self.assertEqual(bay.session.history, ["1.25 V"])
            self.assertTrue(bay.session.matches("CB"))
            self.assertIsNone(bay.probe_recovery())
            self.key(pg.K_RETURN)
            self.assertIsNone(bay.indication)
            self.assertTrue(self.highlighted(SWAP_TIPS))
            self.click(BUTTONS["move_black"])
            self.click((58, 36))
            self.click_stop(5)
            self.click((58, 36))
            bay = self.open_bay(folder)
            self.assertEqual(bay.focus, 4)
            self.key(pg.K_RETURN)
            card = self.game.entry
            self.assertIn("1/2 logged", card.progress)
            self.assertIn("1.25 V", card.held)
            self.assertIn("Live   -3.75 V", card.held)
            self.assertIn("Red C", card.held)
            self.assertIn("Black B", card.held)
            self.assertIn("Swap tips", card.goal)
            self.key(pg.K_RETURN)
            s = bay.session
            self.assertEqual(s.history, ["1.25 V"])
            self.assertIsNone(s.moving)
            self.assertTrue(s.checked_pair and self.highlighted(SWAP_TIPS))
            self.key(pg.K_s)
            self.assertFalse(s.checked_pair)
            self.assertNotIn("checked_pair", bay.drafts.entries[4])
            self.click((58, 36))
            self.assertIn("Log reading", bay.resume_info(4).action)
            self.click_stop(4)
            self.app.draw()
            self.key(pg.K_RETURN)
            self.assertEqual(s.history, ["1.25 V", "3.75 V"])
            self.assertEqual(s.hints, 0)

    def test_wrong_voltage_marks_the_contact_to_move_only_after_log(self):
        bay = self.start_lab(3)
        for key in (pg.K_a, pg.K_c, pg.K_RETURN):
            self.key(key)
        self.assertIn("Keep black. Choose Move red.", self.bench_note())
        self.assertTrue(self.highlighted(MOVE_TIP["red"]))
        self.assertEqual(bay.indication[0], point(pad("A")))
        self.click((58, 36))
        self.assertIn("Move red", bay.resume_info(3).action)
        self.click_stop(3)
        self.app.draw()
        for key in (pg.K_TAB, pg.K_b, pg.K_a, pg.K_b):
            self.key(key)
        self.assertIsNone(bay.probe_recovery())
        self.assertAlmostEqual(bay.session.read().value, 2.5)
        self.key(pg.K_RETURN)
        self.assertIn("Both halves drop 2.50 V", self.bench_note())
        self.assertIn("Swap tips to put red on B", self.bench_note())
        self.assertTrue(self.highlighted(SWAP_TIPS))
        self.assertIsNone(bay.indication)
        red, black = bay.session.red, bay.session.black
        self.key(pg.K_s)
        self.assertEqual((bay.session.red, bay.session.black), (black, red))
        self.assertIn("Choose Move black and find ground", self.bench_note())
        self.click(MOVE_TIP["black"].center)
        self.key(pg.K_c)
        self.assertEqual(bay.session.red, black)
        self.assertTrue(bay.session.matches("B-"))
        self.key(pg.K_RETURN)
        self.assertEqual(bay.session.history, ["2.50 V"])
        self.assertEqual(bay.hints, 0)

    def test_same_resistance_on_the_wrong_part_keeps_the_usable_probe(self):
        bay = self.start_lab(9)
        s = bay.session
        for key in (pg.K_p, pg.K_2, pg.K_b, pg.K_a):
            self.key(key)
        self.assertAlmostEqual(s.read().value, 1000)
        self.assertIsNone(bay.probe_recovery())
        self.key(pg.K_RETURN)
        self.assertFalse(s.logged)
        self.assertIn("first resistor", self.bench_note())
        self.assertTrue(self.highlighted(MOVE_TIP["black"]))
        self.assertEqual(bay.indication[0], point(pad("A")))
        self.key(pg.K_TAB)
        self.assertEqual(s.moving, "black")
        self.assertIsNone(s.next_pad())
        self.key(pg.K_ESCAPE)
        self.assertIn("first resistor", self.bench_note())
        self.assertTrue(self.highlighted(MOVE_TIP["black"]))
        self.key(pg.K_TAB)
        self.assertEqual(s.moving, "black")
        self.key(pg.K_f)
        self.assertTrue(s.matches("BC"))
        self.assertIsNone(bay.probe_recovery())
        self.assertIn("Both branches", self.bench_note())
        self.key(pg.K_RETURN)
        self.assertEqual(s.history, ["1.00 kΩ"])
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.assertIn("Include the first resistor", self.bench_note())
        self.assertTrue(self.highlighted(MOVE_TIP["red"]))
        self.key(pg.K_TAB)
        self.key(pg.K_a)
        self.key(pg.K_RETURN)
        self.assertEqual(s.history, ["1.00 kΩ", "2.00 kΩ"])
        self.assertEqual(s.hints, 0)

    def test_ohms_zero_distinguishes_one_useful_tip_from_none(self):
        bay = self.start_lab(7)
        for key in (pg.K_p, pg.K_2, pg.K_PLUS, pg.K_a, pg.K_RETURN):
            self.key(key)
        self.assertIn("Clear tips", self.bench_note())
        self.assertTrue(self.highlighted(CLEAR_TIPS))
        self.assertIsNone(bay.indication)
        self.key(pg.K_BACKSPACE)
        self.click(point(pad("B")))
        self.click(BUTTONS["e16"])
        self.key(pg.K_RETURN)
        self.assertIn("Keep red", self.bench_note())
        self.assertTrue(self.highlighted(MOVE_TIP["black"]))
        self.key(pg.K_TAB)
        self.key(pg.K_c)
        self.key(pg.K_RETURN)
        self.assertEqual(bay.session.history, ["2.20 kΩ"])
        self.assertEqual(bay.hints, 0)

    def test_probes_skip_insulation_and_cancel_a_move_as_in_pier_labs(self):
        """Tap the actual lead, the case over a hidden hole, then a supply label."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            self.click_stop(1)
            self.click((323, 306))  # Exposed left lead, just before the 1 kΩ case.
            s = bay.session
            self.assertEqual(s.net(s.red), s.net("A"))
            self.click((377, 306))
            self.assertIn("insulated", self.bench_note())
            self.assertIsNone(s.black)
            self.click(RAIL_PADS[pad("-")[3]].center)
            self.assertEqual(s.read().value, 5)
            saved = s.settings()
            self.click(BUTTONS["move_black"])
            self.click((370, 271))  # Value tag.
            self.assertIn("insulated", s.message)
            self.assertEqual(s.moving, "black")
            self.assertEqual(s.settings(), saved)
            cancel = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(370, 271), button=3)
            self.app.event(cancel)
            self.assertIsNone(s.moving)
            self.assertEqual(s.settings(), saved)
            self.assertFalse(s.message)
            self.app.event(cancel)
            self.assertIsNone(s.red)
            self.assertIsNone(s.black)
            for name in "+-":
                self.click(RAIL_PADS[pad(name)[3]].center)
            self.click(LOG_OR_NEXT)
            self.assertEqual(s.history, ["5.00 V"])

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
        coach = self.bench_note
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

    def test_return_trip_declined_log_explains_the_requested_direction(self):
        bay = self.start_lab(13)
        directory = bay.path.parent
        bay.path.write_text(json.dumps(bay.best), encoding="utf-8")
        for name in "AC":
            self.click(point(pad(name)))
        self.click(LOG_OR_NEXT)
        self.click(LOG_OR_NEXT)
        for key in (pg.K_p, pg.K_3, pg.K_l):
            self.key(key)
        ground = hole(0, pad("-")[2] - 1, pad("-")[3])
        self.click(point(ground))
        self.click(point(pad("C")))
        self.key(pg.K_p)
        s = bay.session
        self.assertEqual(s.history, ["5.00 V"])
        self.assertFalse(s.read().error)
        self.assertEqual(s.read().value, -2.5)
        before = s.settings(), s.history[:], s.hints
        cue = "This log needs current entering red."
        self.assertIn("Current enters black", self.bench_note())
        self.assertNotIn(cue, self.bench_note())
        self.key(pg.K_RETURN)
        self.assertIn(cue, self.bench_note())
        self.assertEqual((s.settings(), s.history, s.hints), before)
        self.assertFalse(s.logged)

        bay = self.open_bay(directory)
        self.click_stop(13)
        s = bay.session
        self.assertEqual((s.settings(), s.history, s.hints), before)
        self.assertEqual(s.read().value, -2.5)
        self.assertNotIn(cue, self.bench_note())
        self.click(LOG_OR_NEXT)
        self.assertIn(cue, self.bench_note())
        self.assertIn("Power down", s.message)
        self.assertEqual((s.settings(), s.history, s.hints), before)
        for key in (pg.K_p, pg.K_s, pg.K_p):
            self.key(key)
        self.click(LOG_OR_NEXT)
        self.assertEqual((s.red, s.black), (pad("C"), ground))
        self.assertEqual(s.history, ["5.00 V", "2.50 mA"])
        self.assertEqual(s.hints, 0)

    def test_wide_resistance_setup_points_to_meter_after_the_supply_is_off(self):
        bay = self.window_lab(10)
        app, s = self.app, bay.session
        self.key(pg.K_F2)
        self.assertFalse(app.workspace.panels)
        self.assertIn("Switch off the supply", bay.compact_bench_note[0])
        self.assertFalse(self.highlighted(INSTRUMENT))

        self.key(pg.K_2)
        self.assertIn("Turn power off first", bay.compact_bench_note[0])
        self.assertEqual((s.mode, s.powered), ("V", True))
        self.assertFalse(self.highlighted(INSTRUMENT))
        self.key(pg.K_p)
        self.assertIn("Open Meter [F2] and choose Ω, or press 2", bay.compact_bench_note[0])
        self.assertIsNone(app.workspace.project(MODE_KEYS["Ω"].center))
        self.assertTrue(self.highlighted(INSTRUMENT))

        self.key(pg.K_F2)
        self.assertTrue(app.workspace.panels)
        self.assertIn("Select resistance (Ω) on the instrument", bay.bench_note[0])
        self.assertEqual(bay.probe_recovery(), MODE_KEYS["Ω"])
        rect = MODE_KEYS["Ω"].copy()
        rect.center = app.workspace.project(rect.center)
        self.assertTrue(self.highlighted(rect))
        self.key(pg.K_F2)
        self.key(pg.K_2)
        self.assertFalse(app.workspace.panels)
        self.assertEqual((s.mode, s.powered, s.history, s.hints), ("Ω", False, [], 0))
        self.assertFalse(self.highlighted(INSTRUMENT))

    def test_wide_current_setup_names_the_meter_and_mode_shortcut(self):
        bay = self.window_lab(13)
        app, s = self.app, bay.session
        for key in (pg.K_a, pg.K_c, pg.K_RETURN, pg.K_RETURN, pg.K_F2):
            self.key(key)
        self.assertEqual(s.history, ["5.00 V"])
        self.assertEqual(s.index, 1)
        self.assertFalse(app.workspace.panels)
        self.assertIn("Switch off the supply", bay.compact_bench_note[0])
        self.assertNotIn("choose mA", bay.compact_bench_note[0])
        self.assertFalse(self.highlighted(INSTRUMENT))

        self.key(pg.K_p)
        self.assertIn("open the link", bay.compact_bench_note[0])
        self.assertNotIn("choose mA", bay.compact_bench_note[0])
        self.assertFalse(self.highlighted(INSTRUMENT))
        self.key(pg.K_l)
        note = bay.compact_bench_note[0]
        self.assertIn("Open Meter [F2] and choose mA", note)
        self.assertIn("press 3", note)
        self.assertIn("Last reading 5.00 V", note)
        self.assertIsNone(app.workspace.project(MODE_KEYS["mA"].center))
        self.assertTrue(self.highlighted(INSTRUMENT))

        self.key(pg.K_F2)
        self.assertTrue(app.workspace.panels)
        self.assertIn("Select mA", bay.bench_note[0])
        self.assertNotIn("Meter [F2]", bay.bench_note[0])
        self.assertEqual(bay.probe_recovery(), MODE_KEYS["mA"])
        rect = MODE_KEYS["mA"].copy()
        rect.center = app.workspace.project(rect.center)
        self.assertTrue(self.highlighted(rect))
        self.key(pg.K_F2)
        self.key(pg.K_3)
        self.assertFalse(app.workspace.panels)
        self.assertEqual((s.mode, s.powered, s.linked), ("mA", False, False))
        self.assertEqual((s.history, s.hints), (["5.00 V"], 0))
        self.assertFalse(self.highlighted(INSTRUMENT))

    def test_reversed_live_meter_recovers_after_reopening_without_a_hint(self):
        """A signed reading should explain the needed order of power, swap and log."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 12), 3)))
            bay = self.open_bay(directory)
            self.click_stop(12)
            for rect in (POWER_SWITCH, LINK, MODE_KEYS["mA"]):
                self.bench_note()
                self.assertTrue(self.highlighted(rect))
                self.click(rect.center)
            for name in "A+":
                self.click(point(pad(name)))
            self.click(POWER_SWITCH.center)
            self.click(LOG_OR_NEXT)
            self.assertFalse(bay.session.logged)
            self.assertIsNone(bay.indication)
            self.click((64, 38))

            bay = self.open_bay(directory)
            self.click_stop(12)
            for rect, text in (
                (POWER_SWITCH, "-2.50 mA"), (SWAP_TIPS, "Swap tips"),
                (POWER_SWITCH, "Turn power on"), (LOG_READING, "Log reading"),
            ):
                self.assertIn(text, self.bench_note())
                self.assertTrue(self.highlighted(rect))
                self.click(rect.center)
            self.assertEqual(bay.session.history, ["2.50 mA"])
            self.assertEqual(bay.hints, 0)

    def test_current_fault_keeps_a_valid_contact_and_follows_the_actual_move(self):
        """Retain a contact on an equivalent strip, even when the black tip shorts the rails."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.best = dict.fromkeys(range(1, 14), 3)
            bay.choose(14)
            for pos in (POWER_SWITCH.center, LINK.center, MODE_KEYS["mA"].center, point(pad("+")), point(pad("E"))):
                self.click(pos)
            self.click(POWER_SWITCH.center)
            self.assertFalse(bay.session.powered)
            self.assertIn("Move black", self.bench_note())
            self.assertTrue(self.highlighted(MOVE_TIP["black"]))
            self.click(MOVE_TIP["black"].center)
            self.assertIn("keeping red", self.bench_note())
            self.assertFalse(self.highlighted(MOVE_TIP["black"]))
            self.click(point(pad("D")))
            self.assertIn("Turn power on", self.bench_note())
            self.assertTrue(self.highlighted(POWER_SWITCH))
            self.assertEqual(bay.session.red, pad("+"))
            self.click(POWER_SWITCH.center)
            self.ask_hint()
            self.assertEqual(bay.hints, 0)
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.session.history, ["2.50 mA"])

    def test_jacks_show_polarity_and_stop_moving_with_reduced_motion(self):
        """Capture the instrument, including the area between the two current sockets."""
        def sample():
            self.app.advance(.4)
            self.app.draw()
            return pg.image.tobytes(self.surface.subsurface((1027, 490, 52, 33)), "RGB")

        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.best = dict.fromkeys(range(1, 11), 3)
            bay.choose(11)
            for pos in (MODE_KEYS["mA"].center, point(pad("+")), point(pad("A"))):
                self.click(pos)
            idle = sample()
            self.click(POWER_SWITCH.center)
            self.assertNotEqual(sample(), sample())
            self.app.settings["reduced_motion"] = bay.c.reduced_motion = True
            forward = sample()
            self.assertEqual(forward, sample())
            self.click(POWER_SWITCH.center)
            self.click(SWAP_TIPS.center)
            self.assertEqual(idle, sample())
            self.click(POWER_SWITCH.center)
            backward = sample()
            self.assertEqual(backward, sample())
            self.assertEqual(len({idle, forward, backward}), 3)

    def test_link_and_probe_locks_explain_how_to_edit_a_live_ammeter(self):
        bay = self.start_lab(14)
        s = bay.session
        self.key(pg.K_p)
        self.key(pg.K_l)
        self.key(pg.K_3)
        self.assertIn("dashed gap", self.bench_note())
        self.key(pg.K_a)
        self.key(pg.K_d)
        self.assertIn("Turn power on", self.bench_note())
        self.key(pg.K_p)
        self.assertIn("lower branch", self.bench_note())
        live = s.settings()
        for button in (CLEAR_TIPS, SWAP_TIPS, LINK):
            self.click(button.center)
            self.assertIn("off", self.bench_note())
            self.assertEqual(s.settings(), live)
        self.key(pg.K_p)
        self.click(SWAP_TIPS.center)
        self.assertTrue(s.matches("DA"))
        self.assertIn("Swap tips", self.bench_note())
        self.click(CLEAR_TIPS.center)
        self.assertIsNone(s.red)
        self.click(LINK.center)
        self.assertTrue(s.linked)
        self.assertEqual(s.hints, 0)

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

    def test_start_over_from_lab_preview_keeps_live_probes_until_confirmed(self):
        """A map restart must protect probes even with result confirmations turned off."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            self.click_stop(1)
            self.ask_hint()
            self.click(point(pad("+")))
            self.click((64, 38))
            for choice in (CANCEL, ENTER):
                self.click(self.game.map_view.point(1))
                self.assertEqual(self.game.entry.verb, "Resume")
                self.assertIn("hint cost", self.game.entry.goal)
                self.click(START_OVER.center)
                self.assertEqual(self.game.entry.verb, "Restart")
                self.assertEqual(bay.session.red, pad("+"))
                self.assertIn(1, bay.drafts.entries)
                self.click(choice.center)
            self.assertEqual(self.game.mode, "bay")
            self.assertIsNone(bay.session.red)
            self.assertEqual(bay.hints, 0)
            self.assertNotIn(1, self.open_bay(directory).drafts.entries)

    def test_guide_resume_faults_and_best_score(self):
        """Exercise the guide and fault recovery while preserving the best saved rating."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            self.click_stop(1)
            self.click((845, 40))
            self.assertEqual(bay.screen, "guide")
            self.click(point(pad("+")))
            self.assertIsNone(bay.session.red)
            self.click((999, 119))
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
        """Identify the floating lead on the saved card, then point to it on the bench."""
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
                    self.assertFalse(s.checked_pair)
                    error = s.read().error
                    self.key(pg.K_ESCAPE)
                    preview = bay.resume_info(lab)
                    self.assertEqual(preview.action, error)
                    self.assertFalse(preview.current)
                    self.click_stop(lab)
                    s = bay.session
                    self.assertFalse(s.checked_pair)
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

    def test_locked_lab_hint_matches_find_current_and_keeps_a_saved_lab(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "meter-bay.json").write_text('{"1":3}', encoding="utf-8")
            bay = self.open_bay(directory)
            self.click_stop(2)
            self.click(point(pad("A")))
            self.click((64, 38))
            saved = bay.path.read_bytes(), bay.drafts.path.read_bytes()
            self.assertEqual((bay.current, bay.best), (2, {1: 3}))

            for stop, caption in ((12, "Follow the trail to unlock it."),
                                  (3, "Finish level 2 to unlock this one.")):
                with self.subTest(stop=stop):
                    self.click_stop(stop)
                    with patch.object(bench_map, "center", wraps=bench_map.center) as labels:
                        self.app.draw()
                    self.assertIn((caption, (1113, 616)), [call.args[1:3] for call in labels.call_args_list])
                    self.assertEqual(self.game.map_selection()[0], "Find current level")
                    if stop == 12:
                        self.key(pg.K_RETURN)
                    else:
                        self.click((1113, 685))
                    self.assertEqual((self.game.mode, bay.focus, bay.current), ("map", 2, 2))
                    self.assertEqual((bay.path.read_bytes(), bay.drafts.path.read_bytes()), saved)

            self.click_stop(2)
            self.assertEqual((bay.session.red, bay.session.black), (pad("A"), None))
            self.assertEqual(bay.best, {1: 3})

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
            self.finish_dock_checks(bay)
            self.assertEqual(bay.best, {1: 3, 2: 2})
            bay = self.open_bay(directory)
            self.assertEqual(set(bay.drafts.entries), {1})
            # The tab opens the saved reading. The return link goes both ways.
            self.assertEqual((self.game.mode, bay.focus), ("map", 1))
            self.click((1113, 680))
            self.assertEqual((self.game.mode, bay.focus), ("map", 3))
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

    def test_victory_keyboard_replays_a_reading_or_starts_fresh(self):
        """Leave the probe pair alone until the player confirms starting over."""
        bay = self.start_lab(1)
        self.app.settings["confirm_entry"] = True
        self.ask_hint()
        for probe in ("+", "-"):
            self.click(point(pad(probe)))
        self.click(LOG_OR_NEXT)
        self.click(LOG_OR_NEXT)
        self.assertEqual((bay.screen, bay.rating), ("win", 2))
        session = bay.session
        self.key(pg.K_RETURN)
        self.assertIsNone(self.game.entry)
        start = bay.win_started
        self.app.advance(5)
        self.key(pg.K_SPACE)
        self.assertEqual(bay.win_started, start)
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.key(pg.K_DOWN)
        self.key(pg.K_RETURN)
        self.assertEqual(self.game.entry.verb, "Restart")
        self.key(pg.K_ESCAPE)
        self.assertIs(bay.session, session)
        self.key(pg.K_UP)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(self.game.entry.verb, "Replay")
        self.key(pg.K_ESCAPE)
        self.key(pg.K_DOWN)
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.assertIsNot(bay.session, session)
        self.assertEqual((bay.screen, bay.hints, bay.session.history, bay.best[1]), ("bench", 0, [], 2))

    def test_victory_keyboard_can_retry_a_failed_save_and_move_on(self):
        """Keep the retry key available until the save succeeds, then focus Next."""
        bay = self.start_lab(1)
        for probe in ("+", "-"):
            self.click(point(pad(probe)))
        self.click(LOG_OR_NEXT)
        with patch("battery_quest.island.island_progress.write_progress", return_value=False):
            self.click(LOG_OR_NEXT)
            self.assertTrue(bay.save_error)
            self.key(pg.K_UP)
            self.key(pg.K_RETURN)
            self.assertTrue(bay.save_error)
            self.assertEqual(bay.victory.buttons()[bay.victory.focus].label, "Retry save")
        self.key(pg.K_RETURN)
        self.assertFalse(bay.save_error)
        self.assertEqual(bay.victory.buttons()[bay.victory.focus].label, "Level 2")
        self.assertEqual(json.loads(bay.path.read_text()), {"1": 3})
        self.key(pg.K_RETURN)
        self.assertEqual((bay.screen, bay.number), ("bench", 2))

    def test_failed_score_save_preserves_the_sensor_report_until_retry(self):
        """Keep the notebook and field report until the winning score reaches disk."""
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
            self.click((336, 420))
            self.report_sensor_fault(finish=False)
            saved = bay.drafts.path.read_bytes()
            replace = Path.replace

            def fail_score(path, target):
                """Deny the score file replacement while allowing draft writes."""
                if target == bay.path:
                    raise PermissionError
                return replace(path, target)

            with patch.object(Path, "replace", fail_score):
                self.click(sensor_check.LOG.center)
                self.assertTrue(bay.save_error)
                self.click((45, 325))
                self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
                self.assertEqual(bay.drafts.path.read_bytes(), saved)
                bay = self.open_bay(directory)
                self.click_stop(5)
                self.assertEqual((bay.screen, bay.session.history, bay.rating), ("sensor_check", history, 2))
                self.assertTrue(bay.sensor.tagged)
                self.click(sensor_check.LOG.center)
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
                        if n == dock_polarity.LEVEL:
                            self.finish_dock_checks(bay)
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
            self.assertTrue(bay.dock_job.ready)
            self.click(dock_polarity.COMMIT.center)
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


    def test_cartridge_does_not_accept_the_full_span_and_resumes_indirect_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 10), 3)), encoding="utf-8")
            bay = self.open_bay(directory)
            self.click_stop(10)
            for target in (BUTTONS["power"], BUTTONS["Ω"], point(pad("A")), point(pad("C")),
                           LOG_OR_NEXT, LOG_OR_NEXT, BUTTONS["move_red"], point(pad("B")), LOG_OR_NEXT):
                self.click(target)
            notebook = bay.session.history.copy()
            self.assertEqual(notebook, ["5.70 kΩ", "4.70 kΩ"])
            legacy = snapshot(bay.session, "question")
            legacy["last_choice"] = 0
            bay.drafts.path.write_text(json.dumps({"10": legacy}), encoding="utf-8")
            with patch.object(sensor_cartridge, "randrange", return_value=0):
                bay = self.open_bay(directory)
                self.click_stop(10)
            self.assertEqual((bay.screen, bay.session.history, bay.last_choice), ("sensor_cartridge", notebook, None))
            self.app.draw()
            check = bay.cartridge
            for key in (pg.K_1, pg.K_2, pg.K_3, pg.K_i, pg.K_f):
                self.key(key)
            self.assertNotIn(10, bay.best)
            for key in (pg.K_1, pg.K_a, pg.K_c, pg.K_p, pg.K_RETURN):
                self.key(key)
            self.assertEqual(check.spans[0], set())
            for key in (pg.K_p, pg.K_KP_ENTER, pg.K_i):
                self.key(key)
            self.assertEqual(check.recorded(0, "AC"), 4700)
            self.assertIsNone(check.inferred(0))
            self.assertFalse(check.ready)
            for key in (pg.K_k, pg.K_b, pg.K_RETURN, pg.K_i):
                self.key(key)
            self.assertEqual(check.inferred(0), 3300)
            self.assertIsNone(check.installed)
            for key in (pg.K_2, pg.K_k, pg.K_c, pg.K_RETURN, pg.K_i):
                self.key(key)
            self.assertTrue(check.ready)
            self.assertIsNone(check.recorded(1, "BC"))
            self.assertEqual(check.accepted_readings, 2)
            self.assertNotIn(10, bay.best)
            self.key(pg.K_1)
            self.assertEqual((check.slot, check.installed), (0, 1))
            self.assertTrue(check.ready)
            self.key(pg.K_p)
            self.assertFalse(check.ready)
            self.key(pg.K_p)
            self.assertTrue(check.ready)
            saved = check.capture()
            self.click(sensor_cartridge.MAP.center)

            bay = self.open_bay(directory)
            self.click_stop(10)
            self.assertEqual(bay.cartridge.capture(), saved)
            self.assertIn("Finish", bay.cartridge.next_step())
            self.click(sensor_cartridge.READINGS.center)
            self.assertEqual((bay.screen, bay.session.history), ("bench", notebook))
            self.click(LOG_OR_NEXT)
            self.app.advance(.28)
            self.app.draw()
            self.key(pg.K_f)
            self.assertEqual((bay.screen, bay.best[10], bay.current), ("win", 3, 11))
            with patch("battery_quest.meter_bay.meter_bay.draw_victory") as draw:
                bay.draw_win()
            self.assertEqual(draw.call_args.kwargs["readings"], 4)

    def test_camera_preserves_migration_and_rejects_stale_test_or_two_periods(self):
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 17), 3)), encoding="utf-8")
            bay = self.open_bay(directory)
            self.click_stop(17)
            for target in (BUTTONS["scope"], point(pad("A")), point(pad("-")), BUTTONS["scale"],
                           BUTTONS["freeze"], LOG_OR_NEXT):
                self.click(target)
            notebook = bay.session.history.copy()
            self.assertEqual((notebook, bay.session.scale), (["4.00 Vpp  ·  500 Hz"], .2))
            legacy = snapshot(bay.session, "question")
            legacy["last_choice"] = 2
            bay.drafts.path.write_text(json.dumps({"17": legacy}), encoding="utf-8")
            with patch.object(cargo_camera, "randrange", return_value=0):
                bay = self.open_bay(directory)
                self.click_stop(17)
            self.assertEqual((bay.screen, bay.session.history, bay.last_choice), ("cargo_camera", notebook, None))
            camera = bay.camera

            self.app.draw()
            for key in (pg.K_1, pg.K_2, pg.K_3, pg.K_RETURN, pg.K_f):
                self.key(key)
            self.assertEqual(camera.last_capture, camera.plan.target)
            self.assertFalse(camera.ready)
            self.assertNotIn(17, bay.best)
            for slot in (1, 7):
                self.click((camera.x(slot), cargo_camera.ROW_TARGET))
            self.assertFalse(camera.measured)

            for key in (pg.K_r, pg.K_LEFT, pg.K_LEFT, pg.K_LEFT, pg.K_SPACE,
                        pg.K_LEFT, pg.K_LEFT, pg.K_LEFT, pg.K_SPACE):
                self.key(key)
            self.assertEqual(camera.marks, (4, 1))
            self.assertTrue(camera.ready)

            self.key(pg.K_4)
            self.assertFalse(camera.ready)
            self.assertEqual(camera.last_test, 3)
            self.key(pg.K_f)
            self.assertNotIn(17, bay.best)
            saved = camera.capture()
            self.click(cargo_camera.MAP.center)

            bay = self.open_bay(directory)
            self.click_stop(17)
            self.assertEqual(bay.camera.capture(), saved)
            self.click(cargo_camera.READINGS.center)
            self.assertEqual((bay.screen, bay.session.history), ("bench", notebook))
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.camera.capture(), saved)
            self.app.advance(.28)
            self.app.draw()
            self.key(pg.K_KP3)
            self.key(pg.K_KP_ENTER)
            self.assertTrue(bay.camera.ready)
            self.key(pg.K_f)
            self.assertEqual((bay.screen, bay.best[17], bay.current), ("win", 3, 18))
            with patch("battery_quest.meter_bay.meter_bay.draw_victory") as draw:
                bay.draw_win()
            self.assertEqual(draw.call_args.kwargs["readings"], 2)

    def test_recorder_requires_a_real_out_of_range_sample_and_preserves_it_on_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 18), 3)), encoding="utf-8")
            bay = self.open_bay(directory)
            self.click_stop(18)
            for rect in (point(pad("A")), point(pad("-")), LOG_OR_NEXT, LOG_OR_NEXT, BUTTONS["scope"], LOG_OR_NEXT):
                self.click(rect)
            notebook = bay.session.history.copy()
            self.assertEqual(notebook, ["2.50 V", "4.00 Vpp  ·  1000 Hz"])
            legacy = snapshot(bay.session, "question")
            legacy["last_choice"] = 0
            bay.drafts.path.write_text(json.dumps({"18": legacy}), encoding="utf-8")
            with patch.object(recorder_feed, "randrange", return_value=0):
                bay = self.open_bay(directory)
                self.click_stop(18)
            self.assertEqual((bay.screen, bay.session.history, bay.last_choice), ("recorder_feed", notebook, None))

            check = bay.recorder
            for key in (pg.K_1, pg.K_2, pg.K_RETURN, pg.K_c, pg.K_f):
                self.key(key)
            self.assertEqual((check.logs, check.connected), ({}, None))
            for key in (pg.K_4, pg.K_KP_ENTER, pg.K_b, pg.K_RETURN, pg.K_c, pg.K_f):
                self.key(key)
            self.assertEqual(check.logs, {0: (.5, 4.5), 1: (1.75, 3.25)})
            self.assertTrue(check.running)
            self.assertFalse(check.ready)
            self.assertIn("other feed", check.next_step())
            self.assertNotIn(18, bay.best)
            self.key(pg.K_a)
            self.click((recorder_feed.GRAPH.left, recorder_feed.GRAPH.centery))
            self.key(pg.K_RETURN)
            self.assertIsNone(check.witness)
            for _ in range(5):
                self.key(pg.K_RIGHT)
            self.key(pg.K_RETURN)
            self.assertEqual(check.witness, (0, 5))
            self.assertTrue(check.ready)
            saved = check.capture()
            self.click(recorder_feed.MAP.center)

            bay = self.open_bay(directory)
            self.click_stop(18)
            self.assertEqual(bay.recorder.capture(), saved)
            self.assertEqual(bay.session.history, notebook)
            self.assertIn("Finish level", bay.recorder.next_step())
            self.assertNotIn(18, bay.best)
            self.app.advance(.28)
            self.app.draw()
            self.key(pg.K_f)
            self.assertEqual((bay.screen, bay.best[18], bay.current), ("win", 3, 19))
            with patch("battery_quest.meter_bay.meter_bay.draw_victory") as draw:
                bay.draw_win()
            self.assertEqual(draw.call_args.kwargs["readings"], 4)

    def test_power_audit_logs_distinct_gaps_and_preserves_partial_results_on_resume(self):
        """Upgrade the old quiz draft, reject an idle tray and resume before signing off."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 15), 3)), encoding="utf-8")
            bay = self.open_bay(directory)
            self.click_stop(15)
            self.log_power_audit_readings()
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.screen, "power_audit")
            history = bay.session.history.copy()
            self.assertEqual(history, ["666.67 Ω", "7.50 mA"])

            legacy = json.loads(bay.drafts.path.read_text(encoding="utf-8"))
            legacy["15"].pop("power_audit")
            legacy["15"]["last_choice"] = 1
            bay.drafts.path.write_text(json.dumps(legacy), encoding="utf-8")
            bay = self.open_bay(directory)
            self.click_stop(15)
            self.assertEqual((bay.screen, bay.session.history, bay.rating), ("power_audit", history, 3))
            self.assertIsNone(bay.last_choice)
            audit = bay.audit
            self.app.draw()
            for key in (pg.K_1, pg.K_RETURN, pg.K_2, pg.K_RETURN, pg.K_3, pg.K_RETURN):
                self.key(key)
            self.assertEqual(set(audit.receipts), {"feed", "A", "B"})
            self.assertGreater(audit.receipts["feed"], power_audit.JOBS[audit.job].limit)
            self.assertFalse(audit.ready)
            self.assertNotIn(15, bay.best)

            job = power_audit.JOBS[audit.job]
            self.click(power_audit.SWITCHES[job.adjustable].center)
            self.assertEqual(audit.receipts, {})
            for gap in ("feed", "A", "B"):
                self.click(power_audit.GAPS[gap].center)
                self.click(power_audit.TEST.center)
            self.assertLess(audit.receipts["feed"], job.limit)
            self.assertAlmostEqual(audit.receipts[job.adjustable], 0)
            self.assertFalse(audit.ready)

            self.click(power_audit.SWITCHES[job.adjustable].center)
            self.click(power_audit.LOADS[power_audit.LOAD_VALUES.index(1800)].center)
            self.click(power_audit.GAPS["A"].center)
            self.app.draw()
            self.key(pg.K_KP_ENTER)
            self.assertEqual(set(audit.receipts), {"A"})
            progression = json.loads(json.dumps(audit.capture()))
            self.click(power_audit.MAP.center)

            bay = self.open_bay(directory)
            self.click_stop(15)
            self.assertEqual((bay.screen, bay.session.history), ("power_audit", history))
            audit = bay.audit
            self.assertEqual(json.loads(json.dumps(audit.capture())), progression)
            self.assertEqual(set(audit.receipts), {"A"})
            self.assertFalse(audit.ready)
            self.click(power_audit.READINGS.center)
            self.assertEqual(bay.screen, "bench")
            self.assertEqual(bay.session.history, history)
            self.click(LOG_OR_NEXT)
            self.assertIs(bay.audit, audit)
            self.assertEqual(set(audit.receipts), {"A"})

            self.click(power_audit.GAPS["feed"].center)
            self.app.draw()
            self.key(pg.K_KP_ENTER)
            self.click(power_audit.GAPS["B"].center)
            self.app.advance(.28)
            self.app.draw()
            for key in (pg.K_RETURN, pg.K_KP_ENTER):
                self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=0, repeat=False))
            self.assertTrue(audit.ready)
            self.assertNotIn(15, bay.best)
            self.assertEqual(bay.current, 15)

            self.app.advance(.28)
            self.click(power_audit.TEST.center)
            self.assertEqual((bay.screen, bay.best[15], bay.current), ("win", 3, 16))
            with patch("battery_quest.meter_bay.meter_bay.draw_victory") as draw:
                bay.draw_win()
            self.assertEqual(draw.call_args.kwargs["readings"], 5)

    def test_power_audit_legacy_win_preserves_its_grade_and_replays_the_last_setup(self):
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            scores = {**dict.fromkeys(range(1, 15), 3), 15: 2}
            bay.path.write_text(json.dumps(scores), encoding="utf-8")
            bay = self.open_bay(directory)
            self.click_stop(15)
            self.log_power_audit_readings()
            last_reading = bay.session.settings()
            legacy = {**snapshot(bay.session, "bench"), "completed": True}
            bay.drafts.path.write_text(json.dumps({"15": legacy}), encoding="utf-8")

            bay = self.open_bay(directory)
            self.click_stop(15)
            self.assertEqual((bay.screen, bay.best, bay.current), ("bench", scores, 16))
            self.assertEqual(bay.session.history, ["666.67 Ω"])
            self.assertEqual(bay.session.settings(), last_reading)
            self.assertAlmostEqual(bay.session.read().value, 7.5)
            self.click(LOG_OR_NEXT)
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.screen, "power_audit")
            self.assertEqual(bay.best, scores)
            self.assertEqual(bay.audit.receipts, {})

    def log_power_audit_readings(self):
        """Fill the original notebook on the regular Level 15 bench."""
        readings = LAB_RUNS[14]
        for i, (steps, *_values) in enumerate(readings):
            for token in steps.split():
                self.click(BUTTONS[token] if token in BUTTONS else point(pad(token)))
            self.click(LOG_OR_NEXT)
            if i + 1 < len(readings):
                self.click(LOG_OR_NEXT)

    def test_filter_measurements_and_tuning_receipt_survive_restart(self):
        """Migrate a pre-tuning quiz and keep the readings, parts and separate Finish."""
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
            self.assertEqual(bay.screen, "filter_tune")
            history = bay.session.history.copy()
            for key in (pg.K_1, pg.K_2, pg.K_3, pg.K_RETURN, pg.K_KP_ENTER):
                self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=0, repeat=False))
            self.assertIsNone(bay.tuning.tested)
            self.assertNotIn(20, bay.best)

            old = json.loads(bay.drafts.path.read_text())
            old["20"].pop("filter_tuning")
            old["20"]["last_choice"] = 1
            bay.drafts.path.write_text(json.dumps(old))
            with patch.object(filter_tuning, "randrange", return_value=1):
                bay = self.open_bay(directory)
                self.click_stop(20)
            self.assertEqual((bay.screen, bay.session.history, bay.rating), ("filter_tune", history, 1))
            tuning = bay.tuning
            self.assertEqual(tuning.job, 1)
            self.app.draw()
            for key in (pg.K_1, pg.K_2, pg.K_3):
                self.key(key)
            self.assertIsNone(tuning.tested)
            self.assertNotIn(20, bay.best)

            self.key(pg.K_KP_ENTER)
            self.assertTrue(tuning.ready)
            self.assertNotIn(20, bay.best)
            receipt = tuning.result
            self.click(filter_tuning.PARTS[0][1].center)
            self.assertEqual(tuning.tested, (2, 1))
            self.assertEqual(tuning.result, receipt)
            self.assertFalse(tuning.ready)
            self.click(filter_tuning.MAP.center)
            bay = self.open_bay(directory)
            self.click_stop(20)
            tuning = bay.tuning
            self.assertEqual((tuning.job, tuning.parts, tuning.tested), (1, (1, 1), (2, 1)))
            self.assertEqual(tuning.result, receipt)
            self.assertFalse(tuning.ready)
            self.app.draw()
            self.key(pg.K_RETURN)
            self.assertTrue(tuning.result.pass_signal)
            self.assertFalse(tuning.result.pass_noise)
            self.assertNotIn(20, bay.best)

            self.click(filter_tuning.READINGS.center)
            self.assertEqual(bay.screen, "bench")
            self.assertTrue(bay.session.logged)
            self.assertEqual(bay.session.history, history)
            self.click(LOG_OR_NEXT)
            self.assertEqual(bay.screen, "filter_tune")
            self.assertIs(bay.tuning, tuning)
            self.app.draw()
            self.key(pg.K_KP7)
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN, mod=0, repeat=False))
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_KP_ENTER, mod=0, repeat=False))
            self.assertTrue(tuning.ready)
            self.assertNotIn(20, bay.best)
            self.click(filter_tuning.MAP.center)
            bay = self.open_bay(directory)
            self.click_stop(20)
            self.assertEqual((bay.screen, bay.session.history, bay.rating), ("filter_tune", history, 1))
            self.assertTrue(bay.tuning.ready)
            self.assertNotIn(20, bay.best)
            self.click(filter_tuning.TEST.center)
            self.assertEqual((bay.screen, bay.best[20]), ("win", 1))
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

    def test_scope_reversal_keeps_swap_as_the_recovery_after_lab_help(self):
        bay = self.window_lab(19)
        s = bay.session
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_s, pg.K_RETURN):
            self.key(key)
        self.assertTrue(s.matches("-A"))
        self.assertEqual(s.history, ["4.00 Vpp  ·  1000 Hz"])
        before = s.settings(), s.read(), s.history.copy(), s.hints
        self.key(pg.K_F4)
        self.assertEqual(self.app.workspace.drawer, "help")
        self.key(pg.K_ESCAPE)
        self.assertEqual((s.settings(), s.read(), s.history, s.hints), before)
        self.assertIn("Choose Swap tips", bay.bench_note[0])
        self.assertTrue(self.highlighted(SWAP_TIPS))
        self.assertFalse(self.highlighted(CLEAR_TIPS))
        self.assertIsNone(bay.indication)
        self.click(SWAP_TIPS.center, dismiss_dialogue=False)
        self.app.draw()
        self.assertTrue(s.matches("A-"))
        self.assertIn("Move red", bay.bench_note[0])
        self.assertTrue(self.highlighted(MOVE_TIP["red"]))

    def test_scope_repairs_the_ground_connection_before_asking_for_the_output(self):
        """Keep the signal in place and point Tab to the probe that prevents a trace."""
        for black in (pad("B"), hole(0, 25, 1)):
            with self.subTest(black=black):
                bay = self.window_lab(20)
                s = bay.session
                self.key(pg.K_4)
                self.key(pg.K_a)
                self.click(point(black))
                self.key(pg.K_RETURN)
                self.assertFalse(s.logged)
                self.assertTrue(self.highlighted(MOVE_TIP["black"]))
                self.assertFalse(self.highlighted(CLEAR_TIPS))
                self.assertIn("Choose Move black", bay.bench_note[0])
                self.assertEqual(bay.indication[0], point(black))
                self.key(pg.K_TAB)
                self.assertEqual((s.moving, s.red), ("black", pad("A")))
                self.key(pg.K_c)
                self.assertEqual((s.red, s.black), (pad("A"), pad("C")))
                self.assertAlmostEqual(s.read().amplitude, 2)
                self.assertFalse(s.matches(s.task.pair))
                self.assertEqual(bay.probe_recovery(), MOVE_TIP["red"])
                self.assertIn("Move red", bay.bench_note[0])
                self.click(MOVE_TIP["red"].center)
                self.key(pg.K_b)
                self.assertEqual(s.black, pad("C"))
                self.assertTrue(s.matches("B-"))

    def test_scope_ruler_tracks_cycles_and_ignores_flat_or_missing_signals(self):
        """Fit half a cycle, a full period and two full periods with a partial tail."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.best = dict.fromkeys(range(1, 17), 3)
            bay.choose(17)
            y = GRID.bottom - 2

            def ruler(dx):
                return self.surface.get_at((GRID.left + dx, y))

            self.click(BUTTONS["scope"])
            self.click(point(pad("B")))
            self.click(point(pad("-")))
            self.app.draw()
            self.assertFalse(bay.session.read().amplitude)
            self.assertNotIn(ruler(10), (pg.Color(MINT), pg.Color(GOLD)))
            self.click(BUTTONS["move_red"])
            self.click(point(pad("A")))
            self.assertIn("2 ms", self.bench_note())
            self.assertTrue(self.highlighted(SCOPE_MORE))
            self.assertEqual(ruler(10), pg.Color(GOLD))
            self.assertNotEqual(ruler(15), pg.Color(GOLD))
            self.click(SCOPE_MORE.center)
            self.assertIn("Freeze", self.bench_note())
            self.assertTrue(self.highlighted(SCOPE_FREEZE))
            self.assertEqual(ruler(130), pg.Color(MINT))
            self.click(SCOPE_MORE.center)
            self.assertIn("decrease", self.bench_note())
            self.assertTrue(self.highlighted(SCOPE_LESS))
            self.assertEqual(ruler(52), pg.Color(MINT))
            self.assertEqual(ruler(156), pg.Color(FOAM))
            self.assertEqual(ruler(218), pg.Color(GOLD))
            self.click(BUTTONS["move_red"])
            self.assertIn("parked", self.bench_note())
            self.assertFalse(self.highlighted(SCOPE_LESS))
            self.click(CLEAR_TIPS.center)
            self.app.draw()
            self.assertNotIn(ruler(10), (pg.Color(MINT), pg.Color(GOLD)))

    def test_crowded_first_wave_reports_the_peaks_and_can_zoom_back_to_rings(self):
        bay = self.start_lab(16)
        s = bay.session
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_RIGHT, pg.K_RIGHT):
            self.key(key)
        self.assertTrue(crowded_trace(s.read(), s.scale))
        self.assertIn("five cycles", self.bench_note())
        self.assertTrue(self.highlighted(SCOPE_LESS))
        self.key(pg.K_SPACE)
        before = s.settings()
        with patch("battery_quest.meter_bay.bench_instruments.center") as draw:
            self.app.draw()
        labels = [call.args[1] for call in draw.call_args_list]
        self.assertIn("High 4.50 V", labels)
        self.assertIn("Low 0.50 V", labels)
        self.assertIn("Resume", self.bench_note())
        self.assertEqual(s.settings(), before)
        self.assertEqual(s.guidance(), "")
        for key in (pg.K_SPACE, pg.K_LEFT, pg.K_SPACE, pg.K_UP):
            self.key(key)
        self.assertFalse(crowded_trace(s.read(), s.scale))
        self.assertEqual(bay.scope_cursor, scope_marks(s.read(), s.scale)[0].pos)
        self.key(pg.K_RETURN)
        self.assertEqual(s.history, ["4.00 Vpp  ·  1000 Hz"])
        self.assertEqual(s.hints, 0)

    def test_scope_scale_stops_at_both_ends_without_a_press_flash(self):
        bay = self.start_lab(16)
        s = bay.session
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_LEFT):
            self.key(key)
        reading = s.read()

        def stopped(key, rect, scale):
            self.assertEqual(s.scale, scale)
            self.key(pg.K_UP)
            feedback = s.message
            self.assertIn("Freeze", feedback)
            last_key = bay.note_keys.key, bay.note_keys.since
            with patch.object(bay.c, "press") as press:
                self.key(key)
                self.click(rect.center)
                self.click(bench_keys.SCALE[key].center)
            press.assert_not_called()
            self.assertEqual((bay.note_keys.key, bay.note_keys.since), last_key)
            self.assertEqual((s.scale, s.read()), (scale, reading))
            self.assertEqual(s.message, feedback)

        stopped(pg.K_LEFT, SCOPE_LESS, .1)
        for scale in (.2, .5, 1, 2, 5):
            self.key(pg.K_RIGHT)
            self.assertEqual(s.scale, scale)
        stopped(pg.K_RIGHT, SCOPE_MORE, 5)
        self.click(SCOPE_LESS.center)
        self.assertEqual((s.scale, s.read()), (2, reading))

    def test_filter_input_explains_the_wrong_side_and_preserves_the_ground_contact(self):
        bay = self.start_lab(20)
        s = bay.session
        # The positive rail and C are on the same nets as A and ground.
        for key in (pg.K_4, pg.K_KP_PLUS, pg.K_c, pg.K_RIGHT, pg.K_RIGHT, pg.K_SPACE, pg.K_RETURN):
            self.key(key)
        self.assertTrue(s.frozen and s.filter_input)
        self.assertFalse(s.logged)
        self.assertIn("input before", self.bench_note())
        self.assertTrue(self.highlighted(SCOPE_FREEZE))
        self.key(pg.K_SPACE)
        self.assertIn("Move red", self.bench_note())
        self.assertTrue(self.highlighted(MOVE_TIP["red"]))
        self.key(pg.K_TAB)
        self.assertEqual(s.moving, "red")
        self.key(pg.K_ESCAPE)
        self.assertTrue(s.filter_input)
        for key in (pg.K_TAB, pg.K_b, pg.K_SPACE, pg.K_RETURN):
            self.key(key)
        self.assertFalse(s.filter_input)
        self.assertEqual((s.black, s.logged, s.hints), (pad("C"), True, 0))
        self.assertEqual(s.history, ["3.99 Vpp  ·  100 Hz"])

    def test_filter_scale_follows_generator_and_resumed_frozen_wave(self):
        """Keep the generator, Resume and zoom controls in the right order after a restart."""
        with tempfile.TemporaryDirectory() as directory:
            bay = self.open_bay(directory)
            bay.path.write_text(json.dumps(dict.fromkeys(range(1, 20), 3)))
            bay = self.open_bay(directory)
            self.click_stop(20)
            for token in LAB_RUNS[19][0][0].split():
                self.click(BUTTONS[token] if token in BUTTONS else point(pad(token)))
            self.click(LOG_OR_NEXT)
            self.click(LOG_OR_NEXT)
            self.assertIn("2,000 Hz", self.bench_note())
            self.assertTrue(self.highlighted(GENERATOR))
            self.click(GENERATOR.center)
            for _ in range(2):
                self.click(SCOPE_MORE.center)
            self.assertEqual(bay.session.scale, 5)
            self.app.draw()
            # At 100 cycles across the screen the trace must still have gaps.
            midline = [self.surface.get_at((x, GRID.centery)) for x in range(GRID.left, GRID.right)]
            self.assertLess(midline.count(pg.Color(MINT)), GRID.width // 2)
            self.assertGreater(len({tuple(pixel) for pixel in midline}), 2)
            self.click(SCOPE_FREEZE.center)
            self.click(LOG_OR_NEXT)
            self.assertFalse(bay.session.logged)
            bay = self.open_bay(directory)
            self.click_stop(20)
            self.assertIn("Resume", self.bench_note())
            self.assertTrue(self.highlighted(SCOPE_FREEZE))
            self.assertFalse(self.highlighted(SCOPE_LESS))
            self.click(SCOPE_FREEZE.center)
            for scale in (5, 2, 1, 0.5, 0.2):
                self.assertEqual(bay.session.scale, scale)
                note = self.bench_note()
                self.assertIn("0.5 ms", note)
                self.assertIn("Two take 1 ms", note)
                self.assertIn(f"grid shows {10 * scale:g} ms", note)
                self.assertTrue(self.highlighted(SCOPE_LESS))
                self.click(SCOPE_LESS.center)
            self.assertIn("Freeze", self.bench_note())
            self.assertTrue(self.highlighted(SCOPE_FREEZE))
            self.click(SCOPE_FREEZE.center)
            self.bench_note()
            self.assertTrue(self.highlighted(LOG_READING))
            self.click(LOG_OR_NEXT)
            self.assertTrue(bay.session.logged)
            self.assertEqual(bay.hints, 0)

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
            self.assertIn("I can log it right here", lines.call_args.args[1])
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
            self.finish_dock_checks(bay)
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
                self.finish_dock_checks(bay)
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
                    if number == sensor_check.LEVEL:
                        self.report_sensor_fault()
                if number == power_audit.LEVEL:
                    self.assertEqual(bay.screen, "power_audit")
                    self.click(power_audit.LOADS[power_audit.LOAD_VALUES.index(1800)].center)
                    for gap in ("B", "A", "feed"):
                        self.click(power_audit.GAPS[gap].center)
                        self.click(power_audit.TEST.center)
                    self.assertTrue(bay.audit.ready)
                    self.assertNotIn(number, bay.best)
                    self.app.advance(.28)
                    self.click(power_audit.TEST.center)
                if number == recorder_feed.LEVEL:
                    self.assertEqual(bay.screen, "recorder_feed")
                    self.click(recorder_feed.SCOPE.center)
                    for rect in recorder_feed.SIGNALS:
                        self.click(rect.center)
                        self.click(recorder_feed.LOG.center)
                    check = bay.recorder
                    bad, = (index for index in check.logs if not check.in_range(index))
                    self.click(recorder_feed.SIGNALS[bad].center)
                    sample = next(n for n in range(recorder_feed.STEPS + 1) if check.unsafe_sample(bad, n))
                    graph = recorder_feed.GRAPH
                    self.click((graph.left + round(sample * (graph.w - 1) / recorder_feed.STEPS), graph.centery))
                    self.click(recorder_feed.LOG.center)
                    self.click(recorder_feed.SIGNALS[1 - bad].center)
                    self.click(recorder_feed.POWER.center)
                    self.click(recorder_feed.FINISH.center)
                if number == cargo_camera.LEVEL:
                    self.assertEqual(bay.screen, "cargo_camera")
                    camera = bay.camera
                    for slot in camera.plan.target[:2]:
                        self.click((camera.x(slot), cargo_camera.ROW_TARGET))
                    self.click(cargo_camera.DIAL[camera.plan.interval - 1].center)
                    self.click(cargo_camera.TEST.center)
                    self.assertTrue(camera.ready)
                    self.click(cargo_camera.FINISH.center)
                if number == sensor_cartridge.LEVEL:
                    self.assertEqual(bay.screen, "sensor_cartridge")
                    check = bay.cartridge
                    right = check.plan.cartridges.index(check.plan.target)
                    for rect in (sensor_cartridge.SLOTS[right], sensor_cartridge.POINTS[2],
                                 sensor_cartridge.POINTS[1], sensor_cartridge.LOG, sensor_cartridge.INSTALL):
                        self.click(rect.center)
                    self.assertTrue(check.ready)
                    self.click(sensor_cartridge.FINISH.center)
                if number == dock_polarity.LEVEL:
                    self.finish_dock_checks(bay)
                if number == display_voltage.LEVEL:
                    self.fit_display_voltage(bay)
                if number == pedal_resistors.LEVEL:
                    level = pedal_resistors
                    self.assertEqual(bay.screen, level.SCREEN)
                    self.click(level.LINKS[1 - bay.pedal_job.job].center)
                    self.click(level.PADS["L"].center)
                    self.click(level.LOG.center)
                    self.assertTrue(bay.pedal_job.ready)
                    self.click(level.FINISH.center)
                if number == receiver_calibration.LEVEL:
                    self.calibrate_receiver(bay)
                if number == filter_tuning.LEVEL:
                    self.assertEqual(bay.screen, "filter_tune")
                    r, c = ((1, 3), (2, 1))[bay.tuning.job]
                    for rect in (filter_tuning.PARTS[0][r], filter_tuning.PARTS[1][c], filter_tuning.TEST):
                        self.click(rect.center)
                    self.assertTrue(bay.tuning.ready)
                    self.assertNotIn(number, bay.best)
                    self.click(filter_tuning.TEST.center)
                    self.assertNotIn(number, bay.best)
                    self.app.advance(.28)
                    self.click(filter_tuning.TEST.center)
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
