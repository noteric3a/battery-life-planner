"""Exercise the isolated Mini datasheet trainer beside actual board readings."""

import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.console import font
from battery_quest.island import gate_practice, island_board as board, island_guide as guide, island_sheet
from battery_quest.island.gate_display import gate_values
from battery_quest.island.island_pulse import along, arc_lengths
from battery_quest.island.island_sheet import practice_setup
from tests.island import test_campaign as play


class GatePracticePlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.app, self.game = self.player.app, self.player.g

    def frame(self):
        self.app.advance(.25)
        self.app.draw()

    def key(self, key, *, mod=0, repeat=False):
        for kind in (pg.KEYDOWN, pg.KEYUP):
            self.app.event(pg.event.Event(kind, key=key, mod=mod, repeat=repeat))

    def start_level(self, level, plan, *, spare=False, steady=False):
        g = self.game
        self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        g.begin(level)
        self.player.click((1171, 44))
        self.assertFalse(g.installing)
        for wire in play.build(g.pins, plan, alternate=spare):
            for contact in wire:
                self.player.click(board.point(contact))
            self.assertIn(wire, g.wires)
        self.assertFalse(g.circuit.error)

    def open_sheet(self, label):
        self.player.click((837, 35))
        self.frame()
        self.assertEqual(self.game.mode, "sheet")
        self.assertEqual(self.game.sheet_module.label, label)

    def board_state(self):
        g = self.game
        return (g.snapshot(), g.view.crop.copy(), g.bits.copy(), g.live.levels.copy(),
                g.past.copy(), g.future.copy(), g.start, g.hints, g.best.copy())

    def input_buttons(self):
        g = self.game
        area = guide.practice_area(g.level)
        buttons = gate_practice.input_rects(area.top + 64, g.sheet_module)
        self.assertTrue(all(area.contains(rect) for rect in buttons))
        return buttons

    def readout(self, row, inputs, output):
        """Check the data sent to both painted readouts and the target table highlight."""
        g = self.game
        with (patch.object(gate_practice, "draw_gate", wraps=gate_practice.draw_gate) as trainer,
              patch.object(gate_practice, "center", wraps=gate_practice.center) as captions,
              patch.object(g.c, "box", wraps=g.c.box) as boxes):
            self.frame()
        self.assertEqual(gate_practice.row_label(g), row)
        self.assertIn(row, [call.args[1] for call in captions.call_args_list])
        trainer.assert_called_once()
        self.assertEqual(trainer.call_args.args[2:], (g.sheet_module, inputs, output))
        card = [call.args[1] for call in captions.call_args_list if call.args[2][0] == 613]
        label = {None: "No signal", 0: "Low   0 V", 1: "High   5 V"}[output]
        self.assertEqual(card, [f"{g.sheet_module.pins[-1]} out", "?" if output is None else output, label])
        highlights = [call.args[0] for call in boxes.call_args_list if len(call.args) > 1
                      and isinstance(call.args[0], tuple) and len(call.args[0]) == 4
                      and call.args[0][0] == 742 and call.args[0][2] == 440 and call.args[1] == "#ffebc0"]
        self.assertEqual(len(highlights), 1)
        return highlights[0]

    def remove_wire(self, plan, *, spare):
        g = self.game
        wire = play.build(g.pins, plan, alternate=spare)[0]
        path = board.paths(g)[wire]
        lengths = arc_lengths(path)
        for step in range(8, int(lengths[-1]) - 8, 3):
            _, spot = along(path, lengths, step)
            if board.part_at(g, spot) is None and board.wire_at(g, spot) == wire:
                self.player.click(spot, button=3)
                break
        self.assertNotIn(wire, g.wires)

    def test_and_practice_can_be_high_while_both_board_switches_stay_off(self):
        self.start_level(8, "A P1, B P2, P L, K R1, R2 -")
        baseline = self.board_state()
        self.open_sheet("AND")
        row = "Board   A=0   B=0"
        highlight = self.readout(row, (0, 0), 0)
        first, second = self.input_buttons()
        self.assertFalse(first.colliderect(second))
        self.player.click(second.center)
        self.assertEqual(self.readout(row, (0, 1), 0), highlight)
        self.key(pg.K_1)
        self.assertEqual(self.readout(row, (1, 1), 1), highlight)
        self.assertEqual(gate_values(self.game, self.game.sheet_module)[0], (0, 0, 0))
        self.assertEqual(self.board_state(), baseline)
        top = guide.practice_area(self.game.level).top + 64
        self.player.click(gate_practice.copy_rect(top).center)
        self.readout(row, (0, 0), 0)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.game.mode, "play")
        self.assertEqual(self.board_state(), baseline)

    def test_copied_gate_inputs_follow_actual_wires_and_do_not_invent_a_missing_signal(self):
        g = self.game
        self.start_level(8, "A P2, B P1, P L, K R1, R2 -", spare=True, steady=True)
        self.key(pg.K_2)
        baseline = self.board_state()
        self.open_sheet("AND")
        row = "Board   A=0   B=1"
        highlight = self.readout(row, (1, 0), 0)
        self.player.click(self.input_buttons()[1].center)
        self.readout(row, (1, 1), 1)
        self.key(pg.K_b, mod=pg.KMOD_CTRL)
        self.key(pg.K_b, repeat=True)
        self.assertEqual(g.pin_setting, 3)
        self.key(pg.K_b)
        self.assertEqual(self.readout(row, (1, 0), 0), highlight)
        self.key(pg.K_UP)
        self.assertTrue(g.sheet_module.is_button)
        self.key(pg.K_1)
        self.assertEqual(g.pin_setting, 1)  # The button row has not appeared yet.
        self.frame()
        self.key(pg.K_1)
        self.key(pg.K_b)
        self.assertEqual(g.pin_setting, 3)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.board_state(), baseline)
        self.frame()

        self.remove_wire("B P1", spare=True)
        baseline = self.board_state()
        self.open_sheet("AND")
        self.assertIsNone(practice_setup(g, g.sheet_module))
        self.assertEqual(gate_values(g, g.sheet_module)[0], (None, 0, None))
        with patch.object(island_sheet, "show", wraps=island_sheet.show) as board_text:
            self.assertEqual(self.readout(row, (0, 0), 0), highlight)
        self.assertIn("P1 has no signal", " ".join(str(call.args[2]) for call in board_text.call_args_list))
        self.key(pg.K_1)
        self.key(pg.K_b)
        self.readout(row, (1, 0), 0)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.board_state(), baseline)

    def test_not_distinguishes_an_enabled_zero_from_a_disabled_output(self):
        g = self.game
        self.start_level(7, "A N1, N R1, R2 L, K -", spare=True)
        self.key(pg.K_1)
        baseline = self.board_state()
        self.open_sheet("NOT")
        row = "Board   A=1"
        highlight = self.readout(row, (1,), 0)
        self.key(pg.K_e)
        with patch.object(gate_practice, "center", wraps=gate_practice.center) as practice_text:
            self.assertEqual(self.readout(row, (1,), None), highlight)
        captions = [str(call.args[1]) for call in practice_text.call_args_list]
        self.assertTrue(any("Disabled" in text and "No signal" in text for text in captions))
        (data,) = self.input_buttons()
        self.player.click(data.center)
        self.readout(row, (0,), None)
        self.key(pg.K_e)
        self.readout(row, (0,), 1)
        self.key(pg.K_b)
        self.readout(row, (1,), 0)
        self.assertEqual(gate_values(g, g.sheet_module), ((1, 0), (True, True)))
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.board_state(), baseline)

    def test_xor_and_example_keep_their_own_target_rows(self):
        g = self.game
        self.start_level(28, play.BUILDS[28], spare=True, steady=True)
        baseline = self.board_state()
        self.open_sheet("XOR")
        row = "Board   A=0   B=0   C=0"
        self.key(pg.K_2)
        highlight = self.readout(row, (0, 1), 1)
        self.player.click(self.input_buttons()[0].center)
        self.assertEqual(self.readout(row, (1, 1), 0), highlight)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.board_state(), baseline)

        self.start_level(8, "B P1, A P2, P L, K R1, R2 -", spare=True)
        baseline = self.board_state()
        self.player.click((690, 36))  # Lesson has its own A/B inputs.
        self.frame()
        self.key(pg.K_RETURN)
        self.key(pg.K_1)
        self.key(pg.K_2)
        self.key(pg.K_d)
        self.assertEqual((g.mode, g.sheet_return), ("sheet", "lesson"))
        row = "Example   A=1   B=1"
        highlight = self.readout(row, (0, 0), 0)
        self.key(pg.K_1)
        self.key(pg.K_b)
        self.assertEqual(self.readout(row, (1, 0), 0), highlight)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "lesson")
        self.assertEqual(g.example.bits, {"A": 1, "B": 1})
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.board_state(), baseline)

    def test_long_example_badge_keeps_all_bits_inside_its_highlight(self):
        g = self.game
        g.begin(50)
        self.player.place_wires(50, alternate=True)
        g.teach()
        self.frame()
        self.key(pg.K_d)
        self.assertEqual((g.mode, g.sheet_return), ("sheet", "lesson"))
        expected = "Example   A=0   B=0   Q1=0   Q0=0"
        with (patch.object(gate_practice, "center", wraps=gate_practice.center) as captions,
              patch.object(g.c, "text", wraps=g.c.text) as text,
              patch.object(g.c, "box", wraps=g.c.box) as boxes):
            self.frame()
        badge = next(pg.Rect(call.args[0]) for call in boxes.call_args_list
                     if call.args[1] == "#ffebc0" and pg.Rect(call.args[0]).top == 138)
        _, label, center, size, *_ = next(call.args for call in captions.call_args_list if call.args[1] == expected)
        label_bounds = pg.Rect((0, 0), font(size).size(label))
        label_bounds.center = center
        self.assertTrue(badge.inflate(-14, 0).contains(label_bounds), (badge, label_bounds))
        title, x, y, size, _, pixel = next(call.args for call in text.call_args_list if call.args[0] == "3    Targets")
        self.assertFalse(badge.colliderect(pg.Rect((x, y), font(size, pixel).size(title))))
