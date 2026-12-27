"""One real missing pin at a time, with unresolved and unsafe paths kept separate."""

import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.wiring import hole
from battery_quest.island import island_board as board
from battery_quest.island.island_circuit import pin_holes
from battery_quest.sandbox import live_gate, part_examples, pin_guide
from battery_quest.sandbox.sandbox_circuit import SandboxCircuit, make_level
from battery_quest.sandbox.sandbox_library import card
from tests.island.test_board_workspace import BoardWindowFixture
from tests.island.test_island import build


def circuit(keys, plan, alternate=False, **bits):
    lesson = make_level(keys.split())
    pins = pin_holes(lesson, range(len(lesson.modules)))
    wires = build(pins, plan, alternate, power_gates=False, power_buttons=False) if plan else []
    return SandboxCircuit(lesson, pins, wires, bits=bits)


class MissingPins(unittest.TestCase):
    def test_gate_clue_moves_to_the_next_real_fault_in_either_wiring_order(self):
        stages = (("", "O1+", "Power"), ("+ O1+", "O1-", "Ground"),
                  ("+ O1+, - O1-", "X1", "Input"), ("+ O1+ Y1, - O1-", "X1", "Input"),
                  ("+ O1+, - O1- X1", "Y1", "Input"))
        for key in ("or", "and", "xor", "nor", "nand"):
            for alternate in (False, True):
                for plan, pin, role in stages:
                    c = circuit(key, plan, alternate)
                    clue = pin_guide.diagnose(c)
                    self.assertEqual((clue.part, clue.pin, clue.role), (c.blocks[0], pin, role))
                    self.assertEqual(c.pins[pin], c.fault_hole)
                self.assertIsNone(pin_guide.diagnose(circuit(key, "+ O1+ X1, - O1- Y1", alternate)))

    def test_enable_accepts_low_from_a_button_or_rail_and_never_treats_high_as_missing(self):
        for plan, pin, role in (("", "A+", "Power"), ("+ A+", "O1+", "P+"),
                                ("+ A+ O1+", "O1-", "EN"), ("+ A+ O1+, A O1-", "X1", "IN"),
                                ("+ A+ O1+, - O1-", "X1", "IN")):
            clue = pin_guide.diagnose(circuit("button not", plan))
            self.assertEqual((clue.pin, clue.role), (pin, role))
        for plan in ("+ A+ O1+ O1-", "+ A+ O1+, A O1-", "+ A+ O1+, A O1- X1"):
            self.assertIsNone(pin_guide.diagnose(circuit("button not", plan, A=1)))

    def test_never_infer_enabled_from_a_missing_input_on_either_gate(self):
        for upstream in ("", ", + X2 Y2", ", + X2"):
            c = circuit("not and", "+ O1+ O2+, - O2-, O2 O1-" + upstream)
            self.assertEqual(c.floating_input, "X1")
            self.assertIsNone(pin_guide.diagnose(c))
        c = circuit("not and", "+ O1+ O2+, - O2- X2 Y2, O2 O1-")
        self.assertEqual(pin_guide.diagnose(c).role, "IN")

    def test_preserve_ambiguous_wiring_diagnoses_and_never_encourage_a_conflict(self):
        for keys, plan in (("not", "+ O1+ O1-"), ("not", "O1+ O1-"), ("not", "+ -"),
                           ("and", "- O1+"), ("and", "+ O1+, - O1-, X1 Y1"),
                           ("and red", "+ X1 Y1 A1, - K1"),
                           ("and r330", "+ O1+, - O1-, X1 R1"),
                           ("not r330 r220", "+ O1+ R1, - R2, T1 T2 O1-")):
            c = circuit(keys, plan)
            with self.subTest(plan=plan):
                self.assertTrue(c.error)
                self.assertIsNone(pin_guide.diagnose(c))

    def test_check_output_and_led_before_offering_power_even_if_risk_requires_a_button(self):
        for keys, plan, target in (("and", "+ O1 X1 Y1, - O1-", "5 V"), ("button", "- A", "0 V"),
                                   ("and red", "+ X1 Y1, - O1- K1, O1 A1", "LED A1"),
                                   ("not red", "+ O1+ X1 A1, K1 O1", "LED A1"),
                                   ("button red", "A A1, - K1", "LED A1")):
            c = circuit(keys, plan)
            self.assertFalse(c.short or c.bare_leds)
            caution = pin_guide.diagnose(c)
            self.assertIsInstance(caution, pin_guide.Caution)
            self.assertIn(target, caution.title)
            self.assertFalse(c.short or c.bare_leds)
        c = circuit("button red r220", "A R1, T1 A1, - K1")
        self.assertEqual(pin_guide.diagnose(c).pin, "A+")

    def test_unfed_rail_and_spare_contacts_on_another_board(self):
        lesson = make_level(["not"], [35])
        pins = pin_holes(lesson, [(11, 28, 6)])
        self.assertLess(pins["Oz-"][2], pins["Xz"][2])
        spare = hole(11, 28, 9)
        c = SandboxCircuit(lesson, pins, [(spare, hole(11, 1, -2))])
        self.assertTrue(c.missing_feed)
        self.assertIsNone(pin_guide.diagnose(c))
        c = SandboxCircuit(lesson, pins, [(spare, pins["+"])])
        clue = pin_guide.diagnose(c)
        self.assertEqual((clue.pin, board.address(pins[clue.pin])), ("Oz-", "B12 / G27"))


class PinGuideWindow(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_F2)
        self.s = self.g.sandbox

    def tap(self, pin):
        self.use(self.s.view.screen(board.point(self.s.pins[pin])))

    def test_dormant_conflict_supersedes_power_directions_until_the_wire_is_fixed(self):
        self.use(card("button").center)
        self.use(board.block(2).center)
        self.tap("A")
        self.tap("-")
        for pin in (None, "A+"):
            if pin:
                self.tap(pin)
            with patch.object(pin_guide, "draw", wraps=pin_guide.draw) as draw:
                self.frame()
            caution = draw.call_args.args[2]
            self.assertIsInstance(caution, pin_guide.Caution)
            self.assertIn("0 V", caution.title)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(pin_guide.read(self.s).pin, "A+")

    def test_closeup_yields_to_cards_wires_and_meter_then_hands_off_to_live(self):
        s = self.s
        self.use(card("not").center)
        self.use(board.block(2).center, delay=.01)

        def picture():
            return pg.image.tobytes(s.c.screen.subsurface(part_examples.GUIDE), "RGB")

        def shown():
            with patch.object(pin_guide, "draw", wraps=pin_guide.draw) as draw:
                self.frame(.1)
            if draw.called:
                return draw.call_args.args[2].pin

        before = s.snapshot(), len(s.past), s.path.read_bytes()
        first = picture()
        self.assertEqual(shown(), "O1+")
        self.frame(.5)
        settled = picture()
        self.assertNotEqual(first, settled)
        s.c.reduced_motion = True
        self.move(self.ui.project(card("xor").center))
        self.assertIsNone(shown())
        self.move((2, 2))
        self.assertEqual(shown(), "O1+")
        self.assertEqual(picture(), settled)
        self.key(pg.K_m)
        self.assertIsNone(shown())
        self.key(pg.K_m)
        self.assertEqual(before, (s.snapshot(), len(s.past), s.path.read_bytes()))
        for pin, source, following in (("O1+", "+", "O1-"), ("O1-", "-", "X1"), ("X1", "+", None)):
            self.tap(pin)
            self.assertIsNone(shown())
            self.tap(source)
            self.assertEqual(shown(), following)
        self.assertEqual(live_gate.read(s).bit, 0)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(shown(), "X1")
