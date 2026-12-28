"""Check the examples against working circuits and real Parts menu gestures."""

from unittest.mock import patch

import pygame as pg

from battery_quest.common.wiring import hole
from battery_quest.island import island_board as board
from battery_quest.sandbox import part_examples as examples, sandbox_sheets
from battery_quest.sandbox.sandbox_library import CATALOG, card
from battery_quest.sandbox.sandbox_sheets import Datasheet
from tests.island.test_board_workspace import BoardWindowFixture


class PartExamples(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.g.open_logic_board()
        self.s = self.g.sandbox
        self.frame()

    def test_every_gate_case_agrees_with_the_powered_datasheet(self):
        for key, part in CATALOG.items():
            if part.op:
                demo = Datasheet(key, 0)
                actual = {tuple(map(int, row.inputs)): row.levels["O1"] for row in demo.rows}
                self.assertEqual(dict(examples.gate_cases(part.op)), actual, key)
                self.assertEqual(len(actual), 2 if part.enable else 4)

    def test_gate_sheets_keep_the_trainer_numbers_in_the_real_contact_order(self):
        def labels():
            with patch.object(sandbox_sheets, "center", wraps=sandbox_sheets.center) as captions:
                self.frame()
            return {
                call.args[1]: call.args[2]
                for call in captions.call_args_list
                if pg.Rect(332, 178, 242, 139).collidepoint(call.args[2])
            }

        def order(positions, expected, below):
            aliases = [alias for _, _, alias in expected]
            self.assertFalse(set(aliases) - positions.keys(), positions)
            self.assertEqual(sorted(aliases, key=positions.__getitem__), aliases)
            for number, role, alias in expected:
                self.assertEqual(positions[number][0], positions[alias][0])
                self.assertEqual(positions[role][0], positions[alias][0])
                self.assertEqual(positions[alias][1] > positions[role][1], below)

        s = self.s
        self.key(pg.K_F2)
        for key, expected in (
            ("not", ((1, "IN", "X1"), (3, "P+", "O1+"), (2, "OUT", "O1"), (4, "EN", "O1-"))),
            ("and", ((3, "A", "X1"), (1, "VCC", "O1+"), (4, "B", "Y1"), (2, "GND", "O1-"), (5, "Y", "O1"))),
        ):
            with self.subTest(key=key):
                self.move(self.ui.project(card(key).center))
                self.key(pg.K_d)
                positions = labels()
                self.key(pg.K_ESCAPE)
                order(positions, expected, below=False)
        for column, row in ((10, 3), (28, 6)):
            self.use(card("not").center)
            self.use(board.point(hole(0, column, row)))
        before = s.snapshot(), s.path.read_bytes(), list(s.past)
        self.move(self.ui.project(board.point(s.pins["O2-"])))
        self.key(pg.K_d)
        order(labels(), ((4, "EN", "O2-"), (1, "IN", "X2"), (3, "P+", "O2+"), (2, "OUT", "O2")), below=True)
        self.key(pg.K_e)
        self.assertNotIn("O1", s.sheet.row.levels)
        self.key(pg.K_ESCAPE)
        self.assertEqual((s.snapshot(), s.path.read_bytes(), s.past), before)

    def test_each_card_shows_the_right_example_in_both_layouts_without_placing_anything(self):
        s = self.s
        self.key(pg.K_n)
        before = s.snapshot(), s.tips.copy(), s.manual_reading, len(s.past), s.path.read_bytes()
        for guide in (False, True):
            if guide:
                self.key(pg.K_F2)
            else:
                self.click(self.ui.controls["parts"].center)
            self.assertEqual(self.ui.panels, guide)
            for key in CATALOG:
                self.move(self.ui.project(card(key).center))
                with patch.object(examples, "draw", wraps=examples.draw) as draw:
                    self.frame()
                visible = [call.args[1] for call in draw.call_args_list if (len(call.args) == 2) == guide]
                if not guide and s.part_choice(s.pointer).note:
                    self.assertEqual(visible, [])  # Wide keeps Find and F zoom instructions.
                else:
                    self.assertEqual(visible, [key])
                self.assertEqual((s.snapshot(), s.tips, s.manual_reading, len(s.past), s.path.read_bytes()), before)
            if not guide:
                self.key(pg.K_ESCAPE)

    def test_pending_card_returns_after_hover_and_escape_restores_the_probes(self):
        self.key(pg.K_F2)
        self.key(pg.K_n)
        s = self.s
        before = s.snapshot(), s.tips.copy(), s.manual_reading, len(s.past)
        self.use(card("red").center)
        for target, key in ((card("xor").center, "xor"), (board.block(5).center, "red")):
            self.move(self.ui.project(target))
            with patch.object(examples, "draw", wraps=examples.draw) as draw:
                self.frame()
            self.assertEqual(draw.call_args.args[1], key)
            self.assertEqual(s.pending, "red")
        self.key(pg.K_ESCAPE)
        self.assertEqual((s.snapshot(), s.tips, s.manual_reading, len(s.past)), before)

    def test_lamp_examples_keep_both_signs_and_the_right_resistor(self):
        self.key(pg.K_F2)
        for key in ("red", "green", "blue", "r220", "r330"):
            self.move(self.ui.project(card(key).center))
            with patch.object(examples, "terminal", wraps=examples.terminal) as pins, \
                    patch.object(examples, "resistor_icon", wraps=examples.resistor_icon) as resistor:
                self.frame()
            terminals = sorted(call.args[1:] for call in pins.call_args_list)
            self.assertEqual([p[2:] for p in terminals], [(True,), (True, "A"), (False, "K"), (False,)])
            self.assertEqual(resistor.call_args.args[0].ohms, 220 if key == "r220" else 330)

    def test_full_switch_card_finds_the_part_and_only_the_board_press_toggles_it(self):
        self.key(pg.K_F2)
        self.use(card("switch").center)
        self.use(board.block(2).center)
        s = self.s
        switch = board.body(s, 0).center
        for opened in (True, False):
            self.use(s.view.screen(switch))
            self.assertEqual(s.switch_open, opened)
        before = s.snapshot(), len(s.past), s.path.read_bytes()
        self.move(self.ui.project(card("switch").center))
        with patch.object(examples, "draw", wraps=examples.draw) as draw:
            self.frame()
        self.assertIn("Click to find", draw.call_args.kwargs["status"])
        self.use(card("switch").center)
        self.assertEqual(s.view.framed, 0)
        self.assertEqual((s.snapshot(), len(s.past), s.path.read_bytes()), before)
        self.assertGreater(s.view.zoom, 1)
        self.use(s.view.screen(switch))
        self.assertIsNone(s.start)
        self.assertTrue(s.switch_open)
        self.move((1, 1))
        with patch.object(s.c, "text", wraps=s.c.text) as text:
            self.frame()
        self.assertIn("Switch open", [call.args[0] for call in text.call_args_list])

    def test_reading_pass_finishes_on_the_same_picture_as_reduced_motion(self):
        self.key(pg.K_F2)
        c = self.s.c

        def capture(dt):
            self.frame(dt)
            return pg.image.tobytes(c.screen.subsurface(examples.GUIDE), "RGB")

        for key in ("green", "r680", "button", "switch", "not", "nor"):
            self.move(self.ui.project(card(key).center))
            c.reduced_motion = False
            start = capture(.02)
            self.assertNotEqual(start, capture(.85), key)
            settled = capture(3.1)
            c.reduced_motion = True
            self.assertEqual(settled, capture(.01), key)
            self.assertEqual(settled, capture(.86), key)
