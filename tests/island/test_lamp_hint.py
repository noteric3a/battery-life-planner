"""Try the LED explanation on diagnosed circuits through the campaign controls."""

import unittest

import pygame as pg

from battery_quest.island import island_board as board, lamp_hint
from battery_quest.island.island_pulse import along, arc_lengths
from battery_quest.island.island_troubleshooting import checked_contact
from tests.island import test_campaign as play


class LampHintPlay(unittest.TestCase):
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

    def key(self, key, *, repeat=False, mod=0):
        for kind in (pg.KEYDOWN, pg.KEYUP):
            self.app.event(pg.event.Event(kind, key=key, mod=mod, repeat=repeat))

    def queued_click(self, pos):
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(kind, pos=pos, button=1))

    def start_level(self, number, plan, *, spare=False, steady=False):
        g = self.game
        self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        g.begin(number)
        self.player.click((1171, 44))
        self.assertFalse(g.installing)
        for wire in play.build(g.pins, plan, alternate=spare):
            self.connect(wire)

    def connect(self, wire):
        for contact in wire:
            self.player.click(board.point(contact))
        self.assertIn(wire, self.game.wires)

    def state(self):
        g = self.game
        return (g.snapshot(), g.view.crop.copy(), g.view.zoom, g.past.copy(), g.future.copy(),
                g.bits.copy(), g.start, g.indication, g.marked_wire, g.message, g.hints, g.best.copy())

    def check(self):
        self.player.check_circuit()
        self.frame()
        self.assertEqual(self.game.mode, "play")
        target = checked_contact(self.game)
        self.assertIsNotNone(target)
        return target

    def open_visit(self, target, anode, *, protection):
        g = self.game
        part = next(p for p in g.circuit.parts if p.led and p.pins[0] == anode)
        if protection:
            self.assertIn(anode, g.circuit.bare_leds)
        else:
            self.assertIs(g.circuit.reversed_led, part)
            self.assertEqual(target, g.pins[anode])
        g.view.change(1, board.point(target))
        self.frame()
        baseline = self.state()
        self.key(pg.K_h)
        visit = g.hint_visit
        self.assertIsNotNone(visit)
        self.assertIsInstance(visit.illustration, lamp_hint.LampTrace)
        self.assertEqual((visit.page, len(visit.lines), visit.target), (0, 3, target))
        self.assertEqual((visit.illustration.lamp, visit.illustration.protection, visit.illustration.selection),
                         (part, protection, 0))
        return visit, baseline

    def dismiss(self, baseline):
        g = self.game
        pos = g.view.screen(board.point(g.hint_visit.target))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.queued_click(pos)
        self.frame(.8)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.state(), baseline)

    def repair(self, plan, *, spare=False):
        g = self.game
        g.view.change(-5)
        self.frame()
        expected = play.build(g.pins, plan, alternate=spare)
        for wire in tuple(g.wires):
            if wire in expected:
                continue
            path = board.paths(g)[wire]
            lengths = arc_lengths(path)
            for step in range(8, int(lengths[-1]) - 8, 3):
                _, spot = along(path, lengths, step)
                if board.part_at(g, spot) is None and board.wire_at(g, spot) == wire:
                    self.player.click(spot, button=3)
                    break
            self.assertNotIn(wire, g.wires)
        for wire in expected:
            if wire not in g.wires:
                self.connect(wire)
        self.assertFalse(g.circuit.error)
        self.assertFalse(g.circuit.bare_leds)
        self.assertIsNone(g.circuit.reversed_led)

    def test_reversed_pier_lamp_only_accepts_choices_on_painted_practice(self):
        self.start_level(1, "+ R1, R2 K, A -")
        visit, baseline = self.open_visit(self.check(), "A", protection=False)
        trace = visit.illustration
        self.frame(.8)
        self.key(pg.K_2)
        self.queued_click(lamp_hint.CHOICES[1].center)
        self.assertEqual((visit.page, trace.selection), (0, 0))
        self.key(pg.K_RETURN)
        self.key(pg.K_KP_ENTER)
        self.key(pg.K_2)
        self.queued_click(lamp_hint.EXAMPLES[1].center)
        self.assertEqual((visit.page, trace.selection), (1, 0))
        self.frame(.01)
        self.queued_click(lamp_hint.EXAMPLES[1].center)
        self.assertEqual(trace.selection, 1)
        self.frame()
        self.key(pg.K_1, repeat=True)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.assertEqual(trace.selection, 1)
        self.key(pg.K_KP1)
        self.assertEqual(trace.selection, 0)
        self.player.click(lamp_hint.CHOICES[1].center)
        self.assertEqual(trace.selection, 1)
        self.key(pg.K_RETURN)
        self.frame()
        self.key(pg.K_1)
        self.player.click(lamp_hint.EXAMPLES[0].center)
        self.assertEqual((visit.page, trace.selection), (2, 1))
        self.dismiss(baseline)
        self.repair("+ R1, R2 A, K -")
        self.assertTrue(self.game.is_lit("A"))

    def test_named_reversed_fixtures_and_opposite_resistor_order(self):
        cases = (
            (1, "+ K, A R1, R2 -", "A", "+ A, K R1, R2 -"),
            (4, "+ R1 T1, R2 A1, T2 K2, K1 A2 -", "A2", "+ R1 T1, R2 A1, T2 A2, K1 K2 -"),
            (7, "A N1, N K, L R1, R2 -", "L", "A N1, N L, K R1, R2 -"),
        )
        for number, wrong, anode, correct in cases:
            with self.subTest(level=number):
                self.start_level(number, wrong, spare=True, steady=True)
                visit, baseline = self.open_visit(self.check(), anode, protection=False)
                self.frame()
                self.player.click(visit.controls[2].center)
                self.frame()
                self.key(pg.K_KP2)
                self.assertEqual((visit.page, visit.illustration.selection), (1, 1))
                self.dismiss(baseline)
                self.repair(correct, spare=True)
                self.assertTrue(self.game.is_lit(anode))

    def test_pier_bare_explanation_can_follow_a_verified_wire_at_either_leg(self):
        cases = (
            (False, "+ R1, R2 A, K -, + A", "A", "+ R1, R2 A, K -"),
            (True, "+ A, K -, + R1, R2 -", "K", "+ A, K R1, R2 -"),
        )
        g = self.game
        for spare, wrong, leg, correct in cases:
            with self.subTest(leg=leg):
                self.start_level(1, wrong, spare=spare, steady=spare)
                target = self.check()
                self.assertEqual(board.strip(target), board.strip(g.pins[leg]))
                self.assertIn(target, g.marked_wire)
                self.assertIsNone(g.circuit.reversed_led)
                visit, baseline = self.open_visit(target, "A", protection=True)
                self.frame(.8)
                self.player.click(visit.controls[2].center)
                self.frame()
                self.player.click(lamp_hint.EXAMPLES[1].center)
                self.assertEqual(visit.illustration.selection, 1)
                self.dismiss(baseline)
                self.repair(correct, spare=spare)
                self.assertTrue(g.is_lit("A"))

    def test_dark_logic_row_can_still_have_an_unprotected_path(self):
        g = self.game
        self.start_level(8, "A P1, B P2, P L, K -", steady=True)
        target = self.check()
        self.assertEqual(target, g.pins["L"])
        self.assertEqual([row.inputs for row in g.circuit.rows if "L" in row.unprotected], ["11"])
        self.assertFalse(g.live.unprotected)
        self.assertFalse(g.is_lit("L"))
        visit, baseline = self.open_visit(target, "L", protection=True)
        self.assertIn("A=1, B=1", visit.lines[0])
        self.frame()
        self.key(pg.K_RETURN)
        self.frame()
        self.key(pg.K_2)
        self.assertEqual(visit.illustration.selection, 1)
        self.assertFalse(g.is_lit("L"))
        self.dismiss(baseline)
        self.repair("A P1, B P2, P L, K R1, R2 -")
        self.key(pg.K_1)
        self.key(pg.K_2)
        self.assertTrue(g.is_lit("L"))

    def test_bare_lamp_takes_priority_over_a_different_reversed_fixture(self):
        g = self.game
        self.start_level(35, "A L1 N1, N K0, L0 R1, R2 -, K1 -")
        target = self.check()
        self.assertIn("is reversed", g.circuit.error)
        self.assertIsNone(g.circuit.reversed_led)
        self.assertEqual(g.circuit.bare_leds, {"L1"})
        self.assertEqual(target, g.pins["L1"])
        visit, baseline = self.open_visit(target, "L1", protection=True)
        self.assertEqual(visit.illustration.lamp.pins, ("L1", "K1"))
        self.frame(.8)
        self.dismiss(baseline)

    def test_open_short_and_ambiguous_wiring_keep_their_original_explanations(self):
        cases = (
            (1, "+ K, A -"),  # Reversing alone would create an unprotected path.
            (1, "+ R1, R2 A"),  # Open return, with no complete lamp path.
            (2, "+ -"),  # Supply short takes priority.
            (4, "+ R1 T1, R2 A1, T2 K2, A2 -"),  # Open red branch and backwards green.
            (4, "+ R1 T1, R2 K1, T2 K2, A1 A2 -"),  # Two reversals need two repairs.
        )
        for number, plan in cases:
            with self.subTest(level=number, plan=plan):
                self.start_level(number, plan)
                target = self.check()
                self.assertIsNone(self.game.circuit.reversed_led)
                self.assertIsNone(lamp_hint.lamp_at(self.game, target))
                self.key(pg.K_h)
                self.assertIsNotNone(self.game.hint_visit)
                self.assertNotIsInstance(self.game.hint_visit.illustration, lamp_hint.LampTrace)
                self.key(pg.K_ESCAPE)
                self.frame(.8)
