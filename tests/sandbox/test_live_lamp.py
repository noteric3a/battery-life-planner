"""Compare the Guide with real button states, switch positions and LED voltages."""

from itertools import product
import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.island import island_board
from battery_quest.sandbox import live_lamp, part_examples
from battery_quest.sandbox.sandbox_circuit import Caution
from battery_quest.sandbox.sandbox_library import card
from tests.island.test_board_workspace import BoardWindowFixture
from tests.island.test_island import build
from tests.sandbox.test_sandbox_circuit import board


class LampReadings(unittest.TestCase):
    def test_button_can_supply_the_lamp_or_take_current_back(self):
        for bit, other_holes, color in product((0, 1), (False, True), ("red", "green", "blue")):
            for plan, first, last, order in (
                ("A T1, R1 A1, K1 -", ("A", bit), ("-", 0), ("R1", "A1")),
                ("+ A1, K1 R1, T1 A", ("+", 1), ("A", bit), ("A1", "R1")),
            ):
                circuit = board(f"button r680 {color}", plan, A=bit, alternate=other_holes)
                view = live_lamp.describe(circuit)
                self.assertEqual((view.left, view.right), (first, last))
                self.assertEqual(tuple(m.pins[0] for m in view.parts), order)
                self.assertEqual(view.lit, bool(circuit.lit))
                self.assertEqual(view.lit, first[1] > last[1])
                if not view.lit:
                    self.assertIn(f"Both ends at {5 * bit} V", view.caption)

    def test_open_switch_stays_in_the_correct_place_even_at_the_return(self):
        for wiring, index in (
            ("+ S2, S1 R1, T1 A1, K1 A", 0),
            ("+ R1, T1 S1, S2 A1, K1 A", 1),
            ("+ R1, T1 A1, K1 S2, S1 A", 2),
        ):
            for opened in (False, True):
                circuit = board("button red r330 switch", wiring, switch_open=opened)
                view = live_lamp.describe(circuit)
                self.assertEqual(view.parts[index].pins, ("S1", "S2"))
                self.assertEqual(view.opened, opened)
                self.assertEqual(view.lit, not opened)
                self.assertEqual("Switch is open" in view.caption, opened)

    def test_two_buttons_can_reverse_the_voltage_without_moving_wires(self):
        for a, b in product((0, 1), repeat=2):
            view = live_lamp.describe(board("button button red r220", "B A1, K1 R1, T1 A", A=a, B=b))
            self.assertEqual((view.left, view.right), (("B", b), ("A", a)))
            self.assertEqual(view.lit, b > a)
            self.assertEqual("reversed" in view.caption, a > b)

    def test_hidden_bare_led_and_short_on_close_give_warnings_before_run(self):
        for keys, wiring in (
            ("button red", "A A1, K1 -"),
            ("button red r330 switch", "A R1 S1, S2 T1 A1, K1 -"),
            ("button switch", "A S1, + S2"),
            ("red switch", "+ S2, S1 -"),
        ):
            c = board(keys, wiring, switch_open="switch" in keys)
            self.assertFalse(c.error)
            before = c.wires, c.inputs.copy(), c.rows[0].voltages.copy(), c.switch_open
            self.assertIsInstance(live_lamp.describe(c), Caution)
            self.assertEqual(before, (c.wires, c.inputs, c.rows[0].voltages, c.switch_open))

    def test_shared_wires_and_disconnected_loads_never_invent_a_current_path(self):
        for keys, wiring in (
            ("button red r330", "A R1, T1 A1"),
            ("button red r330 r680", "A R1, T1 A1 R2, K1 - T2"),
            ("button red r330", "A R1, T1 K1, A1 -"),
            ("button red green r330", "A R1, T1 A1, K1 A2, K2 -"),
        ):
            c = board(keys, wiring, A=1)
            view = live_lamp.describe(c)
            self.assertIsInstance(view, live_lamp.Indicators)
            self.assertEqual(view.active, c.lit)
        bank = board("red blue red green blue r220", "+ A5, K5 R1, T1 -")
        self.assertIn("A5 on", live_lamp.describe(bank).caption)

    def test_keep_other_guides_for_simple_lamp_unpowered_logic_and_bad_wires(self):
        for c in (board("red r330", "+ R1, T1 A1, K1 -"), board("button"), board("not", "+ X1"),
                  board("red button", "A A1, K1 -", A=1), board("button", "+ A")):
            self.assertIsNone(live_lamp.describe(c))


class LiveLampWindow(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_F2)
        self.s = self.g.sandbox
        for i, key in enumerate(("button", "red", "r330")):
            self.use(card(key).center)
            self.use(island_board.block(i).center)
        for pin in ("A+", "+", "+", "A1", "K1", "T1", "R1", "A"):
            self.use(self.s.view.screen(island_board.point(self.s.pins[pin])))
        self.move((1, 1))
        self.assertTrue(self.s.is_lit("A1"))

    def test_diagram_yields_to_parts_wires_meter_and_truth_without_editing_the_build(self):
        s = self.s

        def displayed():
            with patch.object(live_lamp, "draw", wraps=live_lamp.draw) as draw:
                self.frame()
            return draw.called

        before = s.snapshot(), len(s.past), s.path.read_bytes()
        self.assertTrue(displayed())
        self.move(self.ui.project(card("blue").center))
        self.assertFalse(displayed())
        self.use(s.view.screen(island_board.point(s.pins["K1"])))
        self.assertTrue(s.start)
        self.assertFalse(displayed())
        self.key(pg.K_ESCAPE)
        for key in (pg.K_m, pg.K_t):
            self.key(key)
            self.assertFalse(displayed())
            self.key(pg.K_ESCAPE)
            self.assertTrue(displayed())
        self.assertEqual(before, (s.snapshot(), len(s.past), s.path.read_bytes()))

    def test_mistakes_and_marked_gaps_never_restart_the_first_led_lesson(self):
        s = self.s
        for wiring in ("A +", "A R1, T1 A1 K1", "+ K1, A1 T1, R1 -", "A R1, T1 A1"):
            s.wires = dict.fromkeys(build(s.pins, wiring), "Auto")
            s.update()
            if not s.circuit.error:
                self.key(pg.K_RETURN)
                self.frame(10)
                self.assertTrue(s.indication)
            with patch.object(s.c, "text", wraps=s.c.text) as text:
                self.frame()
            labels = [call.args[0] for call in text.call_args_list]
            self.assertNotIn("Light an LED", labels)
            self.assertTrue(any(str(label).startswith("Check ") for label in labels))

    def test_current_arrow_travels_only_when_lit_and_settles_to_the_steady_picture(self):
        c = self.s.c

        def capture(dt):
            self.frame(dt)
            return pg.image.tobytes(c.screen.subsurface(part_examples.GUIDE), "RGB")

        c.reduced_motion = False
        self.key(pg.K_1, .01)
        self.assertFalse(self.s.is_lit("A1"))
        self.assertEqual(capture(.03), capture(.2))
        self.key(pg.K_1, .01)
        self.assertTrue(self.s.is_lit("A1"))
        self.assertNotEqual(capture(.03), capture(.2))
        settled = capture(.7)
        c.reduced_motion = True
        self.assertEqual(settled, capture(.02))
        self.assertEqual(settled, capture(.8))
