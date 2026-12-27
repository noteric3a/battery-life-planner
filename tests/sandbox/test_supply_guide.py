"""Exercise loose power leads against actual rails, output states and Guide controls."""

from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.wiring import hole, LOWER_PLUS, LOWER_MINUS, TOP_MINUS, TOP_PLUS
from battery_quest.island import island_board as board
from battery_quest.island.island_circuit import pin_holes
from battery_quest.sandbox import sandbox_guide, supply_guide
from battery_quest.sandbox.sandbox_circuit import SandboxCircuit, make_level
from battery_quest.sandbox.sandbox_library import card
from tests.island.test_board_workspace import BoardWindowFixture
from tests.sandbox.test_pin_guide import circuit


def read(c, start, end=None, **overrides):
    start = c.pins.get(start, start)
    end = c.pins.get(end, end)
    game = SimpleNamespace(mode="play", wiring_circuit=c, start=start, tips=None, selected=None,
                           moving_wire=None, moving=None, alert=False, indication=None, wire_marker=None,
                           wire_preview_notice=None, pins=c.pins, page=start[1], power_aim=None,
                           view=SimpleNamespace(space=False, pan_button=None, crop=board.BOARD),
                           c=SimpleNamespace(keyboard_contact=None))
    vars(game).update(overrides)
    return supply_guide.read(game, end)


class SupplyGuideChecks(unittest.TestCase):
    def test_remote_gate_prefers_powered_local_rows_only_when_they_match(self):
        level = make_level(["and"], [35])
        pins = pin_holes(level, [(11, 23, 6)])
        for pin, rail, bottom in (("Oz+", "+", LOWER_PLUS), ("Oz-", "-", LOWER_MINUS)):
            local = hole(11, 1, bottom)
            loose = SandboxCircuit(level, pins, [])
            self.assertEqual(read(loose, pin).target, pins[rail])
            self.assertIn("Use Find", read(loose, pin).line)
            self.assertEqual(read(loose, pin, local).observed, "No supply")
            fed = SandboxCircuit(level, pins, [(local, pins[rail])])
            self.assertEqual(read(fed, pin).target, local)
            self.assertEqual(read(fed, pin, hole(11, 7, bottom)).picture, "fits")
            self.assertNotIn("Press J", read(fed, pin).line)
            swapped = SandboxCircuit(level, pins, [(local, pins["-" if rail == "+" else "+"])])
            self.assertEqual(read(swapped, pin).target, pins[rail])
            self.assertEqual(read(swapped, pin, local).picture, "blocked")

    def test_rail_sign_does_not_override_voltage_and_matching_holes_do_not_edit(self):
        c = circuit("button", "")
        other = hole(0, 18, LOWER_MINUS)
        c = SandboxCircuit(c.lesson, c.pins, [(other, c.pins["+"])])
        start = c.pins["A+"]
        spare = hole(0, start[2], 0)
        for h in (start, spare):
            a = read(c, h, other)
            self.assertEqual((a.pin, a.start, a.hover, a.volts), ("A+", h, other, "5 V"))
            self.assertEqual(a.picture, "fits")
            self.assertIn("Click", a.line)
            self.assertEqual(read(c, h, hole(0, 14, TOP_MINUS)).picture, "blocked")
        self.assertEqual(read(c, start, spare).observed, "Already linked")
        self.assertEqual(c.wires, ((other, c.pins["+"]),))

    def test_enable_is_a_signal_and_may_be_set_before_power(self):
        c = circuit("not", "")
        self.assertEqual(read(c, "O1-").role, "EN")
        self.assertIn("set EN to 0", read(c, "O1-", "-").line)
        self.assertIn("turns NOT off", read(c, "O1-", "+").line)
        shared = circuit("not and", "O1- O2-")
        self.assertEqual(read(shared, "O1-").role, "Shared")
        self.assertEqual(read(shared, "O1-", "+").picture, "blocked")
        for bit in (0, 1):
            c = circuit("not button", "+ A+ O1+, X1 -", A=bit)
            self.assertIn(f"A sends {bit}", read(c, "O1-", "A").line)

    def test_unknown_and_feedback_outputs_are_never_offered_to_enable(self):
        for keys, wiring, pin in (
            ("not", "+ O1+, X1 -", "O1"),
            ("not and", "+ O1+ O2+ Y2, - X1 O2-, O1 X2", "O2"),
            ("not not", "+ O1+ O2+ O2-, - X1 X2", "O2"),
            ("not button", "+ O1+, X1 -", "A"),
        ):
            c = circuit(keys, wiring)
            self.assertEqual(read(c, "O1-", pin).picture, "blocked")
        c = circuit("not not", "+ O1+ O2+, - O2- X1 X2")
        self.assertIn("O2 sends 1", read(c, "O1-", "O2").line)

    def test_leave_faults_repair_gestures_and_tools_to_their_own_guides(self):
        unsafe = circuit("button red", "A A1, K1 -")
        self.assertIsNone(read(unsafe, "A+", "+"))
        c = circuit("button", "")
        for key, value in (("mode", "flow"), ("alert", True), ("indication", True), ("tips", []),
                           ("wire_preview_notice", "Paused"), ("moving_wire", True), ("moving", 0)):
            self.assertIsNone(read(c, "A+", "+", **{key: value}))


class SupplyGuideWindow(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_F2)
        self.s = self.g.sandbox
        self.use(card("button").center)
        self.use(board.block(2).center)

    def socket(self, h):
        return self.ui.project(self.s.view.screen(board.point(h)))

    def cue(self):
        with patch.object(sandbox_guide, "draw", wraps=sandbox_guide.draw) as draw:
            self.frame(.02)
        return draw.call_args.args[1]

    def test_aim_needs_confirmation_and_escape_leaves_the_saved_build_alone(self):
        s = self.s
        before = s.snapshot(), s.path.read_bytes(), len(s.past)
        for confirm in (False, True):
            self.click(self.socket(s.pins["A+"]))
            self.assertIn("Press J", self.cue().line)
            self.key(pg.K_j)
            self.assertIn("Enter", self.cue().line)
            self.assertEqual(self.cue().hover, s.c.keyboard_contact)
            self.assertEqual(before, (s.snapshot(), s.path.read_bytes(), len(s.past)))
            self.key(pg.K_RETURN if confirm else pg.K_ESCAPE)
            self.assertIsNone(s.start)
            self.assertNotIsInstance(self.cue(), supply_guide.Guide)
            if not confirm:
                self.assertEqual(before, (s.snapshot(), s.path.read_bytes(), len(s.past)))
        self.assertEqual(len(s.wires), 1)
        self.assertFalse(s.circuit.error)

    def test_moving_across_rows_updates_both_pictures_without_attaching_the_wire(self):
        s = self.s
        self.click(self.socket(s.pins["A+"]))
        for row, state in ((TOP_MINUS, "blocked"), (LOWER_PLUS, "blocked"), (TOP_PLUS, "fits")):
            end = hole(0, 12, row)
            self.move(self.socket(end))
            with patch.object(supply_guide, "draw_card", wraps=supply_guide.draw_card) as card_draw:
                cue = self.cue()
            self.assertEqual(cue, card_draw.call_args.args[1])
            self.assertEqual((cue.hover, cue.picture), (end, state))
            self.assertFalse(s.wires)
        self.assertIn("Click", cue.line)
        self.click(self.socket(end))
        self.assertFalse(s.circuit.error)

    def test_blocked_power_keeps_the_character_and_the_caution_in_agreement(self):
        s = self.s
        self.click(self.socket(s.pins["A"]))
        self.click(self.socket(s.pins["-"]))
        self.click(self.socket(s.pins["A+"]))
        cue = self.cue()
        self.assertEqual(cue.picture, "blocked")
        self.assertIn(s.circuit.supply_caution(s.start).title, cue.line)
        self.assertIsNone(s.power_aim)

    def test_animation_settles_to_the_reduced_motion_picture(self):
        s = self.s

        def picture(dt):
            self.frame(dt)
            return pg.image.tobytes(s.c.screen.subsurface((142, 81, 323, 61)), "RGB")

        s.c.reduced_motion = False
        self.click(self.socket(s.pins["A+"]), .01)
        self.assertNotEqual(picture(.02), picture(.16))
        settled = picture(.55)
        s.c.reduced_motion = True
        self.assertEqual(settled, picture(.02))
        self.assertEqual(settled, picture(.9))
