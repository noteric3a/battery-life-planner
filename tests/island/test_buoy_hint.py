"""Follow the Twin buoys explanation and repair its live breadboard."""

import unittest

import pygame as pg

from battery_quest.common.wiring import strip
from battery_quest.island import buoy_hint, island_board as board, lamp_hint
from battery_quest.island.island_branches import measured_paths
from battery_quest.island.island_pulse import along, arc_lengths
from tests.island import test_campaign as play


class BuoyHintPlay(unittest.TestCase):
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
        g.begin(4)
        self.player.click((1171, 44))
        self.assertFalse(g.installing)
        self.wire_plan(plan, spare=spare)

    def wire_plan(self, plan, *, spare=False):
        g = self.game
        for wire in play.build(g.pins, plan, alternate=spare):
            for contact in wire:
                if g.page != contact[1]:
                    g.set_page(contact[1])
                self.player.click(board.point(contact))
            self.assertIn(wire, g.wires)

    def board_state(self):
        g = self.game
        return (g.snapshot(), g.view.crop.copy(), g.view.zoom, g.past.copy(), g.future.copy(),
                g.start, g.selected, g.indication, g.message, g.hints, g.best.copy(), g.drafts.path.read_bytes())

    def open_visit(self, *, before=(), after=()):
        g = self.game
        self.player.check_circuit()
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.circuit.lit, {"A1", "A2"})
        self.assertIn("share both ends", g.message)
        diagram = measured_paths(g.circuit)
        self.assertIsNotNone(diagram)
        self.assertEqual({tuple(part.pins[0] for part in lane) for lane in diagram.lanes}, {("A1",), ("A2",)})
        self.assertEqual(tuple(part.pins[0] for part in diagram.before), before)
        self.assertEqual(tuple(part.pins[0] for part in diagram.after), after)
        g.view.change(1, board.point(g.pins["A2"]))
        self.frame()
        baseline = self.board_state()
        self.key(pg.K_h)
        visit = g.hint_visit
        self.assertIsNotNone(visit)
        self.assertIsInstance(visit.illustration, buoy_hint.BuoyTrace)
        self.assertEqual(visit.illustration.routes, diagram)
        self.assertEqual(visit.target, g.pins["A2"])
        self.assertEqual((visit.page, len(visit.lines), visit.illustration.lane), (0, 3, 0))
        return visit, baseline

    def finish_repair(self, shared, lift, destination, add_wire, *, spare=False):
        g = self.game
        g.view.change(-5)
        self.frame()
        shared_wire = play.build(g.pins, shared, alternate=spare)[0]
        path = board.paths(g)[shared_wire]
        lengths = arc_lengths(path)
        for step in range(8, int(lengths[-1]) - 8, 3):
            _, spot = along(path, lengths, step)
            if board.target_at(g, spot) == (None, shared_wire):
                self.player.click(spot)
                break
        self.assertEqual(g.selected, shared_wire)
        index = next(i for i, end in enumerate(shared_wire) if strip(end) == strip(g.pins[lift]))
        self.key((pg.K_LEFT, pg.K_RIGHT)[index])
        self.assertEqual(g.moving_wire, shared_wire)
        self.assertEqual(g.start, shared_wire[1 - index])
        self.player.click(board.point(g.pins[destination]))
        self.assertNotIn(shared_wire, g.wires)
        self.assertIsNone(g.moving_wire)
        self.wire_plan(add_wire, spare=spare)
        self.assertFalse(g.circuit.error)
        self.assertEqual(g.circuit.lit, {"A1", "A2"})
        self.player.check_circuit()
        self.assertEqual(g.mode, "win")
        self.assertEqual(g.best[4], 3)

    def test_shared_feed_trace_owns_the_first_visible_practice_frame(self):
        self.start_level("+ R1, R2 A1, A1 A2, K1 -, K2 -")
        g = self.game
        visit, baseline = self.open_visit(before=("R1",))
        trace = visit.illustration
        self.frame(.8)
        self.key(pg.K_2)
        self.queued_click(buoy_hint.LANES[1].center)
        self.assertEqual((visit.page, trace.lane), (0, 0))
        self.key(pg.K_RETURN)
        self.key(pg.K_KP_ENTER)
        self.key(pg.K_2)
        self.queued_click(buoy_hint.LAMPS[1].center)
        self.assertEqual((visit.page, trace.lane), (1, 0))
        self.frame(.01)
        self.queued_click(buoy_hint.LAMPS[1].center)
        self.assertEqual((visit.page, trace.lane), (1, 1))
        self.key(pg.K_KP_ENTER)
        self.assertEqual(visit.page, 1)
        self.frame()
        self.key(pg.K_1, repeat=True)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.assertEqual(trace.lane, 1)
        self.key(pg.K_1)
        self.assertEqual(trace.lane, 0)
        self.key(pg.K_2)
        self.assertEqual(trace.lane, 1)
        self.key(pg.K_RETURN)
        self.frame()
        self.assertEqual(visit.page, 2)
        self.key(pg.K_1)
        self.player.click(buoy_hint.LANES[0].center)
        self.assertEqual(trace.lane, 1)
        self.assertEqual(self.board_state(), baseline)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.queued_click(g.view.screen(board.point(g.pins["A2"])))
        self.frame(.7)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.board_state(), baseline)
        self.finish_repair("A1 A2", "A1", "T2", "+ T1")

    def test_shared_return_trace_and_repair_using_spare_contacts(self):
        self.start_level("+ A1, + A2, K2 T1, K1 K2, T2 -", steady=True, spare=True)
        g = self.game
        visit, baseline = self.open_visit(after=("T1",))
        trace = visit.illustration
        self.frame()
        self.player.click(visit.controls[2].center)
        self.frame(0)
        self.assertEqual(visit.page, 1)
        for lane in (1, 0, 1):
            self.player.click(buoy_hint.LANES[lane].center)
            self.assertEqual(trace.lane, lane)
        self.player.click(visit.controls[2].center)
        self.frame()
        self.assertEqual(visit.page, 2)
        self.player.click(visit.controls[2].center)
        self.queued_click(g.view.screen(board.point(g.pins["K1"])))
        self.frame()
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.board_state(), baseline)
        self.finish_repair("K1 K2", "K2", "R1", "R2 -", spare=True)

    def test_trace_identifies_a_common_resistor_on_each_side(self):
        self.start_level("+ R1, R2 A1 A2, K1 K2 T1, T2 -")
        visit, baseline = self.open_visit(before=("R1",), after=("T1",))
        self.frame(.8)
        self.key(pg.K_RETURN)
        self.frame()
        self.player.click(buoy_hint.LAMPS[1].center)
        self.assertEqual((visit.page, visit.illustration.lane), (1, 1))
        self.assertEqual(self.board_state(), baseline)

    def test_bypassed_resistor_keeps_the_jumper_warning_at_a2_on_board_two(self):
        g = self.game
        self.start_level("")
        index = next(i for i, part in enumerate(g.level.modules) if "A2" in part.pins)
        self.player.click(board.body(g, index).center)
        g.set_page(1)
        slot = next(s for s in board.suggested_positions(g.level.modules[index], 1) if g.available(index, s))
        self.player.click(board.block(slot).center)
        self.assertEqual(g.pins["A2"][1], 1)
        self.wire_plan("+ T1, T2 A1, A1 A2, K1 -, K2 -, R1 A1, R2 A2")
        self.player.check_circuit()
        self.frame()
        self.assertIn("bypasses", g.message)
        self.assertEqual(g.circuit.fault_hole, g.pins["A2"])
        self.assertIsNotNone(g.circuit.fault_wire)
        self.key(pg.K_h)
        self.assertIsNone(g.hint_visit.illustration)
        self.assertIn("jumper", g.hint_visit.lines[0])

    def test_other_faults_do_not_offer_the_shared_resistor_trace(self):
        g = self.game
        cases = (
            "+ R1, R2 A1, K1 A2, K2 T1, T2 -",  # One loop through both LEDs.
            "+ A1 A2, K1 K2 -",  # No protection on either path.
            "+ R1 T1, R2 T2 A1 A2, K1 K2 -",  # The parallel resistor pair creates four routes.
            "+ R1, R2 A1 A2, K1 -",  # Only one buoy has a complete path.
        )
        for plan in cases:
            with self.subTest(plan=plan):
                self.start_level(plan)
                self.player.check_circuit()
                self.frame()
                self.assertTrue(g.circuit.error)
                self.key(pg.K_h)
                if visit := g.hint_visit:
                    if g.circuit.bare_leds:
                        self.assertIsInstance(visit.illustration, lamp_hint.LampTrace)
                        self.assertTrue(visit.illustration.protection)
                    else:
                        self.assertIsNone(visit.illustration)
                    self.key(pg.K_ESCAPE)
                    self.frame(.8)
