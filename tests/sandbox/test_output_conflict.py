"""Catch output conflicts before power is wired and repair the actual jumper."""

import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.wiring import TOP_MINUS, hole, normalized_wire
from battery_quest.island import island_board as board
from battery_quest.island.island_editor import MOVE_MARKED, wire_preview
from battery_quest.island.wire_controls import REMOVE_MARKED
from battery_quest.sandbox import sandbox_guide
from battery_quest.sandbox.sandbox_circuit import SandboxCircuit
from battery_quest.sandbox.sandbox_library import card
from tests.island.test_board_workspace import BoardWindowFixture
from tests.sandbox.test_pin_guide import circuit


class OutputChecks(unittest.TestCase):
    def test_unpowered_outputs_are_checked_in_both_directions(self):
        c = circuit("button button and", "+ B+", B=1)
        cases = (("A", "+", "A meets 5 V"), ("A", "-", "A meets 0 V"),
                 ("A", "B", "A meets B"), ("A", "O1", "A meets O1"), ("O1", "B", "B meets O1"))
        for a, b, expected in cases:
            for start, end in ((a, b), (b, a)):
                headline = wire_preview(c, c.pins[start], c.pins[end])
                self.assertIn(expected, headline)
        for end in ("X1", "Y1", "A+"):
            self.assertIsNone(c.crossed_outputs(c.pins["A"], c.pins[end]))

    def test_aliases_and_closed_switches_count_but_resistors_do_not(self):
        c = circuit("button r330 switch", "A S1 R1, - T1")
        self.assertIsNone(c.wired_output_conflict)
        self.assertIsNone(c.crossed_outputs(c.pins["A"], c.pins["R1"]))
        return_row = hole(0, 11, TOP_MINUS)
        self.assertIn("A meets 0 V", wire_preview(c, c.pins["S2"], return_row))
        wires = (*c.wires, (c.pins["S2"], return_row))
        joined = SandboxCircuit(c.lesson, c.pins, wires)
        opened = SandboxCircuit(c.lesson, c.pins, wires, switch_open=True)
        self.assertIsNone(opened.wired_output_conflict)
        self.assertEqual(joined.wired_output_conflict, ("-", "A"))
        self.assertIsNone(joined.output_repair(joined.wired_output_conflict)[1])
        self.assertFalse(joined.short)


class OutputRepair(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_F2)
        self.s = self.g.sandbox
        for name, slot in (("button", 0), ("red", 2), ("r330", 4)):
            self.use(card(name).center)
            self.use(board.block(slot).center)

    def socket(self, key):
        return self.ui.project(self.s.view.screen(board.point(self.s.pins[key])))

    def wire(self, first, second):
        self.click(self.socket(first))
        self.click(self.socket(second))

    def run_repair(self):
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertEqual(self.s.wire_marker, normalized_wire(self.s.pins["A"], self.s.pins["+"]))

    def test_warning_marks_the_join_and_move_is_a_single_reversible_edit(self):
        s = self.s
        self.wire("K1", "-")
        self.wire("A1", "T1")
        self.click(self.socket("A"))
        self.move(self.socket("+"))
        with patch.object(sandbox_guide, "draw_output_conflict", wraps=sandbox_guide.draw_output_conflict) as cue:
            self.frame()
        self.assertEqual(cue.call_args.args[1], ("+", "A"))
        self.click(self.socket("+"))
        self.run_repair()
        fault = s.wire_marker
        before = s.snapshot(), len(s.past), s.path.read_bytes()
        button = MOVE_MARKED[fault.index(s.pins["+"])]
        self.use(button.center)
        self.assertEqual(s.start, s.pins["A"])
        self.assertIsNone(s.wiring_circuit.wired_output_conflict)
        self.key(pg.K_ESCAPE)
        self.assertEqual(s.wire_marker, fault)
        self.assertEqual(before, (s.snapshot(), len(s.past), s.path.read_bytes()))
        self.use(button.center)
        self.click(self.socket("R1"))
        self.assertNotIn(fault, s.wires)
        self.assertEqual(len(s.past), before[1] + 1)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(before, (s.snapshot(), len(s.past), s.path.read_bytes()))
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.wire("A+", "+")
        self.key(pg.K_1)
        self.assertTrue(s.is_lit("A1"))

    def test_remove_wire_keeps_parked_probes(self):
        s = self.s
        self.wire("A", "+")
        self.key(pg.K_m)
        self.wire("A", "-")
        tips = s.tips.copy()
        self.run_repair()
        self.assertEqual(s.tips, tips)
        self.use(REMOVE_MARKED.center)
        self.assertEqual(s.tips, tips)
        self.assertFalse(s.wires)

    def test_moving_the_wrong_end_keeps_the_supply_repair_in_view(self):
        s = self.s
        self.wire("A+", "-")
        self.key(pg.K_RETURN)
        self.frame(10)
        fault = s.wire_marker
        self.assertTrue(fault and s.rail_move)
        self.use(MOVE_MARKED[fault.index(s.pins["A+"])].center)
        self.assertTrue(s.wrong_supply_end)
        self.move(self.socket("A"))
        with patch.object(s.c, "text", wraps=s.c.text) as text:
            self.frame()
        self.assertIn("Move the supply end", [call.args[0] for call in text.call_args_list])
        self.assertIn("A meets 0 V", s.wiring_circuit.output_caution(s.start, s.pins["A"]).message)
