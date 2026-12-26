"""Try Half tide's guided measurements through the campaign board."""

import unittest

import pygame as pg

from battery_quest.island import island_board as board, short_hint, tide_hint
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

    def finish_repair(self, bad_wire, junction):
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
        for name in ("M", junction):
            self.player.click(board.point(g.pins[name]))
        self.assertFalse(g.circuit.error)
        self.assertAlmostEqual(tip_to_ground(g.circuit, g.pins["M"])[0], 2.5)
        self.player.check_circuit()
        self.assertEqual(g.mode, "win")
        self.assertEqual(g.best[5], 3)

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
