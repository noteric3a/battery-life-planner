"""Try Half tide and Tide sensor measurements through the campaign board."""

import unittest

import pygame as pg

from battery_quest.island import island_board as board, short_hint, tide_hint
from battery_quest.island.island_editor import MOVE_TIP
from battery_quest.island.island_gauges import measurement
from battery_quest.island.island_hint import HELP_BUTTON, REVIEW
from battery_quest.island.island_meter import tip_to_ground
from battery_quest.island.island_pulse import along, arc_lengths
from tests.island import test_campaign as play


class TideHintPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.app, self.game = self.player.app, self.player.g

    def frame(self, seconds=.25):
        self.app.advance(seconds)
        self.app.draw()

    def key(self, key, *, mod=0, repeat=False):
        for kind in (pg.KEYDOWN, pg.KEYUP):
            self.app.event(pg.event.Event(kind, key=key, mod=mod, repeat=repeat))

    def queued_click(self, pos):
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(kind, pos=pos, button=1))

    def start_level(self, plan, *, steady=False, spare=False):
        g = self.game
        self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        g.begin(5)
        self.player.click((1171, 44))
        self.assertFalse(g.installing)
        self.connect(plan, spare=spare)

    def connect(self, plan, *, spare=False):
        g = self.game
        for wire in play.build(g.pins, plan, alternate=spare):
            for contact in wire:
                self.player.click(board.point(contact))
            self.assertIn(wire, g.wires)

    def board_state(self):
        g = self.game
        return (g.snapshot(), g.view.crop.copy(), g.view.zoom, g.past.copy(), g.future.copy(),
                g.start, g.tips, g.hints, g.best.copy())

    def open_visit(self, expected):
        g = self.game
        self.player.check_circuit()
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.circuit.fault_hole, g.pins["M"])
        self.assertIn(f"reads {expected} V", g.message)
        self.assertEqual(tip_to_ground(g.circuit, g.pins["M"])[0], expected)
        g.view.change(1, board.point(g.pins["M"]))
        self.frame()
        baseline = self.board_state()
        self.key(pg.K_h)
        visit = g.hint_visit
        self.assertIsNotNone(visit)
        self.assertIsInstance(visit.illustration, tide_hint.TapPractice)
        self.assertEqual(visit.target, g.pins["M"])
        self.assertEqual(visit.page, 0)
        self.assertRegex(visit.lines[0], rf"\b{expected}(?:\.0+)? V\b")
        self.assertEqual(visit.illustration.tap, 0 if expected == 5 else 2)
        self.assertEqual(visit.illustration.volts, expected)
        return visit, baseline

    def remove_tap(self, bad_wire):
        g = self.game
        g.view.change(-5)
        self.frame()
        path = board.paths(g)[bad_wire]
        distances = arc_lengths(path)
        for step in range(8, int(distances[-1]) - 8, 3):
            _, spot = along(path, distances, step)
            if board.part_at(g, spot) is None and board.wire_at(g, spot) == bad_wire:
                self.player.click(spot, button=3)
                break
        self.assertNotIn(bad_wire, g.wires)
        self.assertIsNone(tip_to_ground(g.circuit, g.pins["M"]))

    def finish_repair(self, bad_wire, junction):
        g = self.game
        self.remove_tap(bad_wire)
        for name in ("M", junction):
            self.player.click(board.point(g.pins[name]))
        self.assertFalse(g.circuit.error)
        self.assertAlmostEqual(tip_to_ground(g.circuit, g.pins["M"])[0], 2.5)
        self.player.check_circuit()
        self.assertEqual(g.mode, "win")
        self.assertEqual(g.best[5], 3)

    def assert_meter_hint(self, volts):
        g = self.game
        _, reading, label = measurement(g)
        self.assertEqual(reading, volts)
        self.assertEqual(label, "OPEN" if volts is None else f"{volts:.2f} V")
        self.assertIn(label, g.hint_pages[0])
        self.assertNotRegex(" ".join(g.hint_pages), r"\b[RT][12]\b")

    def read_paid_visit(self, number):
        g = self.game
        before = g.snapshot(), g.past.copy(), g.marked_wire, g.measured, g.probe_index
        self.player.click(HELP_BUTTON.center)
        self.frame(.8)
        visit = g.hint_visit
        self.assertTrue(visit.paid and visit.manual)
        self.assertEqual((visit.title, len(visit.lines)), (f"Hint {number}", 2))
        self.assertEqual(tuple(visit.lines), tuple(g.hint_pages))
        for page in (0, 1):
            self.frame(20)
            self.assertIs(g.hint_visit, visit)
            self.assertEqual(visit.page, page)
            self.key(pg.K_RETURN)
            self.frame(.8)
        self.assertIsNone(g.hint_visit)
        self.assertEqual((g.snapshot(), g.past, g.marked_wire, g.measured, g.probe_index), before)
        self.assertEqual((g.hints, g.rating), (number, 3 - number))
        return visit

    def paid_visit(self, number, volts, *, chain=True):
        visit = self.read_paid_visit(number)
        self.assert_meter_hint(volts)
        diagram = visit.illustration
        self.assertEqual(diagram.display, measurement(self.game)[2])
        self.assertEqual(diagram.chain_ready, chain)
        self.assertEqual(diagram.tap, {5: 0, 2.5: 1, 0: 2}.get(volts) if chain else None)
        return visit.lines

    def test_sensor_review_follows_the_real_return_and_saved_probe_reference(self):
        # The old second hint began with + to R1, shorting one board and driving M high on the other.
        cases = (
            ("+ S2, S1 U1, U2 T1 M, T2 R1 -", "M R2", False, "SHORT"),
            ("+ U1, U2 S1, S2 T1 R1 M, T2 -", "R2 -", True, "5.00 V"),
        )
        for plan, repair, spare, fault in cases:
            with self.subTest(plan=plan):
                p, g = self.player, self.game
                self.app.settings["reduced_motion"] = g.c.reduced_motion = spare
                g.begin(22)
                p.click((1171, 44))
                self.connect(plan, spare=spare)
                p.check_circuit()
                self.key(pg.K_h)
                self.assertFalse(g.hint_visit.paid)
                p.dismiss_hint()
                self.assertEqual((g.hints, g.measured), (0, 0))
                r, t, u, s, _ = g.level.modules
                for number in (1, 2):
                    visit = self.read_paid_visit(number)
                    self.assertNotRegex(" ".join(visit.lines), r"\b[RTUS][12]\b")
                    self.assertIn("1.67 V", " ".join(visit.lines))
                    tip = visit.illustration
                    self.assertAlmostEqual(tip.volts, 5 / 3)
                    self.assertEqual(tip.upper, (u, s) if spare else (s, u))
                    self.assertEqual(tip.returns, (t,))
                p.click(REVIEW[1].center)
                self.frame()
                saved = g.snapshot(), g.speech()
                self.game = g = p.reopen_island()
                self.app = p.app
                g.begin(22)
                self.assertTrue(g.drafts.restore(g))
                self.assertEqual((g.shown_hint, g.hint_page, g.hints), (2, 1, 2))
                self.assertEqual((g.snapshot(), g.speech()), saved)
                self.connect("+ R1", spare=spare)
                self.assertEqual(measurement(g)[2], fault)
                if g.circuit.short:
                    self.assertIn("Check circuit", g.speech())
                else:
                    self.assertIn(fault, " ".join(g.hint_pages))
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.frame()
                self.assertEqual((g.snapshot(), g.speech()), saved)
                self.connect(repair, spare=spare)
                self.assertTrue(g.has_task_help and not g.ready)
                self.assertEqual((g.shown_hint, g.measured), (0, 0))
                p.click(REVIEW[0].center)
                self.assertCountEqual(g.live_paid_hint(2).returns, (r, t))
                self.assertIn("1.00 V", " ".join(g.hint_pages))
                self.key(pg.K_v)
                self.frame()
                self.assertEqual((measurement(g)[2], g.measured), ("-4.00 V", 1))
                self.assertAlmostEqual(g.live_paid_hint(2).volts, -4)
                self.assertIn("-4.00 V", " ".join(g.hint_pages))
                self.connect("+ -")
                self.assertEqual(g.measured, 0)
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.frame()
                self.assertEqual((measurement(g)[2], g.measured), ("-4.00 V", 1))
                p.check_circuit()
                self.assertEqual((g.mode, g.hints, g.rating), ("win", 2, 1))

    def test_same_sensor_reading_does_not_prove_a_return_is_missing(self):
        g = self.game
        g.begin(22)
        self.player.click((1171, 44))
        self.connect("+ R1, R2 M U1 S1, U2 S2 -")
        self.assertEqual(measurement(g)[2], "1.67 V")
        tip = self.read_paid_visit(1).illustration
        self.assertAlmostEqual(tip.volts, 5 / 3)
        self.assertEqual(tip.upper, (g.level.modules[0],))
        self.assertCountEqual(tip.returns, g.level.modules[2:4])
        self.assertNotIn("One return", " ".join(tip.lines))
        self.assertFalse(g.ready)

    def test_free_sensor_comparison_leaves_reversed_hand_probes_and_credit_alone(self):
        g = self.game
        g.begin(22)
        self.player.click((1171, 44))
        self.connect("+ S2, S1 U1, U2 T1 M R2, T2 R1 -")
        self.key(pg.K_m)
        for pin in ("+", "M"):
            self.player.click(board.point(g.pins[pin]))
        self.assertEqual(measurement(g)[2], "4.00 V")
        before = g.snapshot(), g.tips.copy(), g.meter_instruction().text
        self.player.click(HELP_BUTTON.center)
        self.frame(.8)
        visit = g.hint_visit
        self.assertTrue(visit.manual and not visit.paid)
        self.assertEqual(visit.lines[0], before[2])
        tip = visit.illustration
        self.assertTrue(tip.task and tip.hand)
        self.assertEqual((tip.reference, tip.display), (0, "1.00 V"))
        self.key(pg.K_s)  # The comparison cannot swap the real probes.
        self.frame(20)
        self.assertIs(g.hint_visit, visit)
        self.player.dismiss_hint()
        self.assertEqual((g.snapshot(), g.tips, g.meter_instruction().text), before)
        self.assertEqual((g.measured, g.probe_index, g.hints), (0, 0, 0))
        self.key(pg.K_s)
        self.assertEqual((measurement(g)[2], g.measured), ("-4.00 V", 1))
        self.player.check_circuit()
        self.assertEqual((g.mode, g.rating), ("win", 3))

    def test_paid_hint_only_highlights_a_tap_on_a_complete_divider(self):
        cases = (
            ("+ T2, T1 R2, R1 -", None, True),
            ("+ T2, T1 R2, R1 -, M T1", 2.5, True),
            ("+ R1, R2 M", 5, False),  # A meter alone draws no current through R.
            ("- R1, R2 M", 0, False),
        )
        for plan, volts, chain in cases:
            with self.subTest(plan=plan):
                self.start_level(plan)
                self.paid_visit(1, volts, chain=chain)

    def test_paid_hint_keeps_the_board_reading_separate_from_a_lifted_hand_probe(self):
        self.start_level("+ R2, R1 T2, T1 -, M R1")
        g = self.game
        self.key(pg.K_m)
        for pin in ("-", "+"):
            self.player.click(board.point(g.pins[pin]))
        self.player.click(MOVE_TIP[0].center)
        self.assertEqual((g.moving_tip, measurement(g)[2]), (0, "-5.00 V"))
        self.player.click(HELP_BUTTON.center)
        self.frame(.8)
        visit = g.hint_visit
        self.assertIn("M to ground reads 2.50 V", visit.lines[0])
        self.assertIn("hand probes", visit.lines[0])
        self.assertEqual((visit.illustration.display, visit.illustration.tap), ("2.50 V", 1))
        self.key(pg.K_ESCAPE)
        self.frame(.8)
        self.assertEqual((g.moving_tip, measurement(g)[2]), (0, "-5.00 V"))
        self.player.click(board.point(g.pins["R1"]))
        self.assertEqual((g.moving_tip, measurement(g)[2]), (None, "-2.50 V"))

    def test_paid_hints_follow_the_real_tap_after_reload_short_undo_and_repair(self):
        # The old hint always began with + to R1 and ended with M to R2.
        cases = (
            ("+ T2, T1 R2, R1 -", "M +", 5, "+ R1", "M T1", False),
            ("+ R2, R1 T2, T1 -", "M -", 0, "M R2", "M R1", True),
            ("+ T1, T2 R1, R2 -", "M +", 5, "M R2", "M T2", False),
        )
        for chain, tap, volts, short, repair, spare in cases:
            with self.subTest(chain=chain):
                self.start_level(f"{chain}, {tap}", spare=spare, steady=spare)
                g = self.game
                bad_wire = play.build(g.pins, tap, alternate=spare)[0]
                free, before = self.open_visit(volts)
                self.frame(.8)
                self.key(pg.K_RETURN)
                self.frame()
                self.key(pg.K_2)
                self.assertEqual(free.illustration.volts, 2.5)
                self.key(pg.K_ESCAPE)
                self.frame(.8)
                self.assertEqual(self.board_state(), before)
                self.assertEqual(g.hints, 0)
                self.paid_visit(1, volts)
                pages = self.paid_visit(2, volts)
                self.player.click(REVIEW[1].center)
                self.frame()
                g = self.player.reopen_island()
                self.game, self.app = g, self.player.app
                g.begin(5)
                self.assertTrue(g.drafts.restore(g))
                self.assertEqual((g.hints, g.shown_hint, g.hint_page, g.speech()), (2, 2, 1, pages[1]))
                self.connect(short)
                self.assertTrue(g.circuit.short)
                self.assertEqual(measurement(g)[2], "SHORT")
                self.assertIn("Check circuit", g.speech())
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.frame()
                self.assertEqual(g.snapshot(), before[0])
                self.player.click(REVIEW[0].center)
                self.assert_meter_hint(volts)
                self.remove_tap(bad_wire)
                self.assert_meter_hint(None)
                if short == "M R2":
                    self.connect(short)
                    self.assertFalse(g.ready)
                    self.assert_meter_hint(5 - volts)
                    self.key(pg.K_z, mod=pg.KMOD_CTRL)
                    self.frame()
                self.connect(repair, spare=spare)
                self.assert_meter_hint(2.5)
                self.player.check_circuit()
                self.assertEqual((g.mode, g.hints, g.rating), ("win", 2, 1))

    def test_positive_tap_practice_owns_only_its_painted_page(self):
        self.start_level("+ R1, R2 T1, T2 -, M +")
        g = self.game
        bad_wire = play.build(g.pins, "M +")[0]
        visit, baseline = self.open_visit(5)
        exercise = visit.illustration
        initial = exercise.tap
        self.key(pg.K_2)
        self.assertEqual(exercise.tap, initial)

        self.frame(.8)
        self.queued_click(tide_hint.TAPS[1].center)
        self.assertEqual(exercise.tap, initial)
        self.key(pg.K_RETURN)
        self.assertEqual(visit.page, 1)
        self.key(pg.K_KP_ENTER)
        self.key(pg.K_2)
        self.queued_click(tide_hint.TAPS[2].center)
        self.assertEqual((visit.page, exercise.tap), (1, initial))

        self.frame(.01)
        self.queued_click(tide_hint.CONTACTS[1].center)
        self.assertEqual((exercise.tap, exercise.volts), (1, 2.5))
        self.key(pg.K_KP_ENTER)
        self.assertEqual(visit.page, 1)
        self.frame()
        for key, tap, voltage in ((pg.K_3, 2, 0), (pg.K_1, 0, 5), (pg.K_KP2, 1, 2.5)):
            self.key(key)
            self.assertEqual((exercise.tap, exercise.volts), (tap, voltage))
            self.frame()
        self.key(pg.K_3, repeat=True)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.assertEqual(exercise.tap, 1)
        self.assertEqual(self.board_state(), baseline)
        self.key(pg.K_RETURN)
        self.assertEqual(visit.page, 2)
        self.frame()
        self.key(pg.K_3)
        self.player.click(tide_hint.TAPS[0].center)
        self.assertEqual((visit.page, exercise.tap), (2, 1))

        self.key(pg.K_ESCAPE)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.queued_click(g.view.screen(board.point(g.pins["M"])))
        self.frame(.7)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.board_state(), baseline)
        self.finish_repair(bad_wire, "R2")

    def test_ground_tap_practice_and_alternate_divider_in_reduced_motion(self):
        self.start_level("+ T1, T2 R1, R2 -, M -", steady=True, spare=True)
        g = self.game
        bad_wire = play.build(g.pins, "M -", alternate=True)[0]
        visit, baseline = self.open_visit(0)
        self.frame()
        self.player.click(visit.controls[2].center)
        self.frame()
        self.assertEqual(visit.page, 1)
        for tap, voltage in ((0, 5), (2, 0), (1, 2.5)):
            self.player.click(tide_hint.TAPS[tap].center)
            self.frame()
            self.assertEqual((visit.illustration.tap, visit.illustration.volts), (tap, voltage))
        self.player.click(visit.controls[2].center)
        self.frame()
        self.assertEqual(visit.page, 2)
        self.player.click(visit.controls[2].center)
        self.queued_click(g.view.screen(board.point(g.pins["M"])))
        self.frame()
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.board_state(), baseline)
        self.finish_repair(bad_wire, "T2")

    def test_rail_short_takes_priority_over_meter_practice(self):
        self.start_level("+ R1, R2 T1, T2 -, + -")
        self.player.check_circuit()
        self.frame()
        self.key(pg.K_h)
        visit = self.game.hint_visit
        self.assertIsNotNone(visit)
        self.assertIsInstance(visit.illustration, short_hint.ShortPractice)
        self.assertEqual(visit.illustration.labels, ("+", "−"))

    def test_open_divider_and_unconnected_meter_keep_their_own_explanation(self):
        g = self.game
        for plan in ("+ R1, R2 T1, T2 -", "+ R1, R2 T1, M +"):
            with self.subTest(plan=plan):
                self.start_level(plan)
                self.player.check_circuit()
                self.frame()
                self.assertTrue(g.circuit.error or g.circuit.short)
                self.key(pg.K_h)
                if visit := g.hint_visit:
                    self.assertIsNone(visit.illustration)
                    self.key(pg.K_ESCAPE)
                    self.frame(.8)
