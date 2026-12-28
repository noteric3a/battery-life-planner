"""Exercise the logic board with real input events and temporary profiles."""

import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.wiring import hole
from battery_quest.island import island_board as board
from battery_quest.island.island_editor import WIRE_ENDS
from battery_quest.island.island_parts import ENABLED
from battery_quest.sandbox import sandbox_library as library
from battery_quest.sandbox import sandbox_guide, sandbox_meter, sandbox_save
from battery_quest.sandbox.sandbox import TRY_NOT
from battery_quest.sandbox.sandbox_meter import contact_role
from battery_quest.workbench.board_workspace import BoardWorkspace
from tests.island import test_campaign as play


class SandboxControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.s = self.player.open_sandbox()
        self.app = self.player.app
        self.click = self.player.click
        self.key = self.player.meter_key

    def touch(self, *pins):
        for pin in pins:
            self.click(self.s.view.screen(board.point(self.s.pins[pin])))

    def add(self, name, slot):
        self.click(library.card(name).center)
        self.click(board.block(slot).center)
        self.assertEqual(self.s.keys[-1], name)

    def guide_at(self, pos):
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        with patch.object(sandbox_guide, "draw", wraps=sandbox_guide.draw) as draw:
            self.app.advance(.2)
            self.app.draw()
        draw.assert_called_once()
        return draw.call_args.args[1]

    def test_resistor_picture_matches_the_actual_five_rows_and_undo(self):
        s = self.s
        original = s.snapshot(), len(s.past)
        self.click(library.card("r330").center)
        self.key(pg.K_r)
        for row in range(6):
            pos = board.block((0, 10, row, 1)).center
            cue = self.guide_at(pos)
            self.assertEqual(cue.resistor.ohms, 330)
            if row in (0, 5):
                self.assertEqual((cue.picture, cue.gap), ("bypass", None))
            else:
                self.assertEqual((cue.picture, cue.gap), ("fits", 5 - row))
            self.assertEqual((s.snapshot(), len(s.past)), original)
        self.click(pos)
        self.assertEqual(s.circuit.nodes["R1"], s.circuit.nodes["T1"])
        parked = self.guide_at(board.body(s, 0).center)
        self.assertEqual(parked.picture, "bypass")
        self.assertIn("R1 and T1", parked.line)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((s.snapshot(), len(s.past)), original)

    def test_guide_distinguishes_a_blocked_pad_from_a_swap_on_the_same_led(self):
        s = self.s
        self.add("red", 0)
        self.touch("K1", "-")
        before = s.snapshot(), s.path.read_bytes(), len(s.past)
        self.click(library.card("blue").center)
        self.assertEqual(self.guide_at(board.point(s.pins["A1"])).picture, "blocked")
        spot = board.body(s, 0).center
        self.assertEqual(self.guide_at(spot).picture, "swap")
        self.assertEqual((s.snapshot(), s.path.read_bytes(), len(s.past)), before)
        wires = s.wires.copy()
        self.click(spot)
        self.assertEqual((s.keys, s.wires), (["blue"], wires))
        self.assertEqual(self.guide_at(spot).picture, "supply")

    def test_guide_names_the_two_sources_actually_joined(self):
        for a, b, labels in (("+", "-", ("5 V", "0 V")), ("A", "B", ("A", "B")), ("A", "-", ("A", "0 V"))):
            self.s.replace_board("Two-button AND")
            self.touch(a, b)
            self.assertTrue(self.s.circuit.short)
            cue = self.guide_at((2, 2))
            self.assertEqual(cue.picture, "")
            pair, _ = cue.line.split(" are joined.")
            self.assertEqual(set(pair.split(" and ")), set(labels))

    def test_guide_speaks_without_delaying_the_label_and_respects_reduced_motion(self):
        s = self.s

        def capture(left, width):
            return pg.image.tobytes(s.c.screen.subsurface((left, 78, width, 68)), "RGB")

        for steady in (False, True):
            s.c.reduced_motion = steady
            self.click(library.card("green").center)
            self.guide_at(board.block(2).center)
            portrait, label = capture(27, 102), capture(208, 700)
            self.app.advance(.15)
            self.app.draw()
            self.assertEqual(label, capture(208, 700))
            self.assertEqual(steady, portrait == capture(27, 102))
            self.key(pg.K_ESCAPE)

    def test_try_not_opens_at_five_volts_and_one_undo_restores_the_blank_board(self):
        s = self.s
        for use_key in (True, False):
            self.assertTrue(s.can_try_example)
            if use_key:
                self.key(pg.K_n)
            else:
                self.click(TRY_NOT.center)
            self.assertEqual(s.circuit.inverter_controls(), {"A": "IN", "B": "EN"})
            pair = [s.pins["O1"], s.pins["-"]]
            self.assertEqual((s.tips, s.manual_reading), (pair, "5.00 V"))
            self.assertIn("A is input. B=0 enables NOT.", BoardWorkspace.sandbox_prompt(s))
            self.key(pg.K_z, mod=pg.KMOD_CTRL)
            self.assertTrue(s.empty)
            self.assertIsNone(s.tips)
            self.key(pg.K_y, mod=pg.KMOD_CTRL)
            self.assertEqual((s.tips, s.manual_reading), (pair, "5.00 V"))
            self.key(pg.K_1)
            self.app.draw()
            rect = board.body(s, 2)
            self.assertEqual(s.manual_reading, "0.00 V")
            self.assertEqual(self.player.surface.get_at((rect.x + 5, rect.y + 1)), pg.Color(ENABLED))
            self.key(pg.K_2)
            self.key(pg.K_n)
            self.assertIn("Floating output", s.manual_reading)
            self.assertEqual(s.circuit.disabled, {"O1"})
            s.replace_board()

    def test_stopped_replay_keeps_escape_until_the_board_draws(self):
        s = self.s
        for steady in (False, True):
            s.c.reduced_motion = steady
            for mouse in (False, True):
                for probing in (False, True):
                    with self.subTest(steady=steady, mouse=mouse, probing=probing):
                        s.replace_board()
                        self.key(pg.K_n)
                        if not probing:
                            self.key(pg.K_m)
                        probes = s.tips, s.manual_reading
                        self.assertEqual(bool(s.tips), probing)
                        before = s.snapshot(), s.past.copy(), s.future.copy(), s.path.read_bytes()
                        self.app.draw()
                        self.key(pg.K_KP_ENTER)
                        self.app.draw()
                        self.assertEqual((s.mode, s.drawn_mode), ("flow", "flow"))
                        if mouse:
                            self.player.press_before_redraw((65, 34))
                        else:
                            self.key(pg.K_ESCAPE)
                        self.assertEqual((s.mode, s.drawn_mode), ("play", "flow"))
                        for _ in range(2):
                            self.key(pg.K_ESCAPE)
                        self.assertEqual(self.app.campaign.mode, "sandbox")
                        self.assertEqual((s.tips, s.manual_reading), probes)
                        self.assertEqual((s.snapshot(), s.past, s.future, s.path.read_bytes()), before)
                        self.key(pg.K_KP_ENTER)
                        self.assertEqual((s.mode, s.tips, s.manual_reading), ("play", *probes))
                        self.app.draw()
                        self.key(pg.K_KP_ENTER)
                        self.assertEqual((s.mode, s.tips, s.manual_reading), ("flow", *probes))
                        self.key(pg.K_ESCAPE)
                        self.app.draw()
                        self.assertEqual((s.mode, s.drawn_mode), ("play", "play"))
                        if probing:
                            self.key(pg.K_ESCAPE)
                            self.assertEqual((s.tips, s.manual_reading), (None, None))

    def test_lifting_a_probe_labels_the_existing_voltage_as_the_last_reading(self):
        self.key(pg.K_n)
        with patch.object(sandbox_meter, "center", wraps=sandbox_meter.center) as settled:
            self.app.draw()
        self.key(pg.K_TAB)
        self.assertEqual((self.s.moving_tip, self.s.manual_reading), (0, "5.00 V"))
        with patch.object(sandbox_meter, "center", wraps=sandbox_meter.center) as held:
            self.app.draw()
        self.assertNotIn("LAST READING", [call.args[1] for call in settled.call_args_list])
        self.assertIn("LAST READING", [call.args[1] for call in held.call_args_list])
        original_size = next(call.args[3] for call in settled.call_args_list if call.args[1] == "5.00 V")
        held_size = next(call.args[3] for call in held.call_args_list if call.args[1] == "5.00 V")
        self.assertEqual(held_size, original_size)

    def meter_labels(self):
        with patch.object(sandbox_meter, "center", wraps=sandbox_meter.center) as drawn:
            self.app.draw()
        return [call.args[1] for call in drawn.call_args_list]

    def test_three_equal_resistors_keep_the_true_difference_in_both_directions(self):
        s = self.s
        for slot in (0, 2, 4):
            self.add("r220", slot)
        self.touch("+", "R1", "T1", "R2", "T2", "R3", "T3", "-")
        before = s.snapshot(), s.path.read_bytes(), len(s.past)
        self.key(pg.K_m)
        self.touch("T1", "T2")
        for reading in ("1.67 V", "-1.67 V"):
            self.assertEqual(self.meter_labels(), ["Tips rounded", reading])
            self.assertIn("Tips rounded", BoardWorkspace.sandbox_prompt(s))
            self.assertEqual([s.tip_labels[s.pins[p]][1] for p in ("T1", "T2")], ["3.33 V", "1.67 V"])
            self.key(pg.K_s)
        self.key(pg.K_TAB)
        self.assertEqual(self.meter_labels(), ["LAST READING", "1.67 V"])
        self.assertNotIn("Tips rounded", BoardWorkspace.sandbox_prompt(s))
        self.key(pg.K_ESCAPE)
        self.touch("+", "T1")
        self.assertEqual(self.meter_labels(), ["Red − Black", "1.67 V"])
        self.assertNotIn("Tips rounded", BoardWorkspace.sandbox_prompt(s))
        self.assertEqual((s.snapshot(), s.path.read_bytes(), len(s.past)), before)

    def test_live_meter_separates_a_low_output_from_a_disabled_one(self):
        self.key(pg.K_n)
        for key, number in ((pg.K_1, "0.00 V"), (pg.K_2, "FLOAT"), (pg.K_2, "0.00 V"),
                            (pg.K_1, "5.00 V"), (pg.K_s, "-5.00 V")):
            self.key(key)
            label = "No fixed voltage" if number == "FLOAT" else "Red − Black"
            self.assertEqual(self.meter_labels(), [label, number])
        self.key(pg.K_m)
        self.assertEqual(self.meter_labels(), ["Last pair"])
        self.click(self.s.retest_button.center)
        self.assertEqual(self.meter_labels(), ["Red − Black", "-5.00 V"])

    def test_signed_led_estimate_stays_marked_on_the_meter(self):
        self.add("red", 2)
        self.add("r330", 4)
        self.touch("+", "R1", "T1", "A1", "K1", "-")
        self.key(pg.K_m)
        self.touch("K1", "A1")
        self.assertEqual(self.meter_labels(), ["Red − Black", "≈ -1.909 V"])
        self.assertNotIn("Tips rounded", BoardWorkspace.sandbox_prompt(self.s))

    def test_meter_change_moves_only_the_underline_and_keeps_digits_clear_of_clicks(self):
        c = self.s.c

        def sample(dt):
            self.app.advance(dt)
            self.app.draw()
            body = sandbox_meter.RESULT.copy()
            body.h -= 6
            line = pg.Rect(body.x, body.bottom, body.w, 6)
            return tuple(pg.image.tobytes(c.screen.subsurface(area), "RGB") for area in (body, line))

        self.click((795, 110))  # Try voltage divider, where the result will appear.
        for steady in (False, True):
            c.reduced_motion = steady
            if steady:
                self.key(pg.K_m)
                self.click(self.s.retest_button.center)
            start, moving, end = sample(.016), sample(.12), sample(.25)
            self.assertEqual(self.s.manual_reading, "2.50 V")
            self.assertEqual(start[0], end[0])
            self.assertEqual(moving[0], end[0])
            self.assertEqual(moving[1] == end[1], steady)

    def test_blank_board_shortcut_never_steals_a_gesture_or_overwrites_a_bad_save(self):
        s = self.s
        self.key(pg.K_n, repeat=True)
        for modifier in (pg.KMOD_CTRL, pg.KMOD_ALT, pg.KMOD_SHIFT, pg.KMOD_GUI):
            self.key(pg.K_n, mod=modifier)
        self.key(pg.K_F1)
        self.key(pg.K_n)
        self.assertEqual(s.mode, "controls")
        self.key(pg.K_ESCAPE)
        self.touch("+")
        self.key(pg.K_n)
        self.assertEqual(s.start, s.pins["+"])
        self.key(pg.K_ESCAPE)
        self.key(pg.K_m)
        self.key(pg.K_n)
        self.assertEqual(s.tips, [])
        self.key(pg.K_m)
        self.click(library.card("not").center)
        self.key(pg.K_n)
        self.assertEqual(s.pending, "not")
        self.key(pg.K_ESCAPE)
        self.assertTrue(s.empty)
        s.path.write_bytes(b"damaged")
        game = self.player.reopen_island()
        self.click((990, 34))
        s = game.sandbox
        self.key(pg.K_n)
        self.click(TRY_NOT.center)
        self.assertTrue(s.empty and s.needs_backup)
        self.assertEqual(s.path.read_bytes(), b"damaged")

    def test_first_lamp_from_missing_resistor_to_a_measured_loop(self):
        s = self.s
        self.add("red", 2)
        self.touch("+", "A1", "K1", "-")
        self.click(library.RUN.center)
        self.app.advance(10)
        self.assertIn(s.pins["K1"], s.wire_marker)
        self.click((821, 694))
        self.assertEqual(len(s.wires), 1)
        self.click(library.PICK_RESISTOR.center)
        self.assertEqual(s.pending, "r330")
        self.click(board.block(4).center)
        self.touch("K1", "T1", "R1", "-")
        self.assertTrue(s.is_lit("A1"))
        old = s.wires.copy(), len(s.past)
        readings = []
        for rect, pair in zip(library.PROBE_PARTS, (("A1", "K1"), ("T1", "R1")), strict=True):
            self.click(rect.center)
            self.assertEqual(s.tips, [s.pins[p] for p in pair])
            readings.append(float(s.manual_reading.split()[-2]))
            self.key(pg.K_s)
            self.assertLess(float(s.manual_reading.split()[-2]), 0)
        self.assertAlmostEqual(sum(readings), 5)
        self.assertEqual(old, (s.wires, len(s.past)))

    def test_idle_parts_shelf_expands_for_live_controls_and_probe_moves(self):
        s = self.s

        def details():
            with patch.object(s.c, "box", wraps=s.c.box) as boxes:
                self.app.draw()
            return sum(pg.Rect(call.args[0]) == (940, 447, 322, 96) for call in boxes.call_args_list)

        self.add("green", 2)
        with patch.object(library.part_examples, "led_path", wraps=library.part_examples.led_path) as path:
            self.assertEqual(details(), 0)
        self.assertEqual(path.call_args.args[1], "green")
        self.click(library.PICK_RESISTOR.center)
        self.assertEqual(s.pending, "r330")
        self.assertEqual(details(), 1)
        self.click(board.block(4).center)
        self.assertEqual(details(), 0)
        self.touch("+", "A1", "K1", "T1", "R1", "-")
        self.assertEqual(details(), 1)
        self.click(library.PROBE_PARTS[0].center)
        self.assertEqual(s.tips, [s.pins["A1"], s.pins["K1"]])
        self.key(pg.K_TAB)
        self.assertEqual(s.moving_tip, 0)
        self.assertEqual(details(), 1)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_F1)
        self.assertEqual(s.mode, "controls")

    def test_another_gate_can_control_en_without_rewiring_or_lifting_the_probes(self):
        s = self.s
        for name, slot in (("button", 0), ("button", 6), ("or", 1), ("not", 3)):
            self.add(name, slot)
        for pin in ("A+", "B+", "O1+", "O2+"):
            self.touch(pin, "+")
        self.touch("O1-", "-")
        self.touch("A", "X1", "A", "X2", "O1", "O2-")
        self.click(library.RUN.center)
        self.app.advance(10)
        self.app.draw()
        self.assertTrue(s.alert)
        self.assertEqual(s.marked_hole, s.pins["Y1"])
        self.touch("B", "Y1")
        self.assertFalse(s.circuit.error)
        self.key(pg.K_1)
        self.key(pg.K_m)
        self.touch("O2", "-")
        saved = s.wires.copy(), s.tips.copy()
        self.click(library.RUN.center)
        self.app.advance(10)
        self.app.draw()
        self.assertFalse(s.alert)
        self.assertIn("Click A", s.message)
        self.assertIn("Floating output", s.manual_reading)
        self.key(pg.K_2)
        self.assertEqual(s.circuit.held_enable.row, "00")
        self.click((380, 34))
        self.click((920, 113))
        self.assertIn("O1 sends 1 to EN", s.previews[0].status)
        self.assertEqual(s.previews[0].reading, "FLOAT")
        self.key(pg.K_ESCAPE)
        self.key(pg.K_t)
        self.key(pg.K_HOME)
        with (
            patch.object(s.c, "text", wraps=s.c.text) as text,
            patch.object(library.board_text, "show", wraps=library.board_text.show) as captions,
        ):
            self.app.draw()
        self.assertIn("Enable", [call.args[0] for call in text.call_args_list])
        notes = [call.args[2] for call in captions.call_args_list]
        self.assertTrue(any("O1 sends 0 to EN" in line and "O2 send 1" in line for line in notes))
        self.key(pg.K_RETURN)
        self.assertEqual((s.wires, s.tips), saved)
        self.assertEqual(s.manual_reading, "5.00 V")
        self.assertFalse(s.circuit.error)

    def test_inverter_off_and_low_are_distinct_in_the_table_and_on_the_chip(self):
        s = self.s
        s.replace_board("NOT with enable")
        self.key(pg.K_m)
        self.touch("O1", "-")
        self.assertEqual(s.manual_reading, "5.00 V")
        self.key(pg.K_1)
        self.assertEqual(s.manual_reading, "0.00 V")
        self.key(pg.K_KP2)
        self.assertIn("Floating output", s.manual_reading)
        saved, edits, probes = s.path.read_bytes(), len(s.past), s.tips.copy()
        self.key(pg.K_t)
        self.app.draw()
        self.assertEqual((s.mode, s.truth_index, s.control_roles), ("truth", 3, {"A": "IN", "B": "EN"}))
        self.assertEqual([row.reading for row in s.samples], ["5.00 V", "FLOAT", "0.00 V", "FLOAT"])
        self.assertEqual(["O1" in row.enabled for row in s.samples], [True, False, True, False])
        self.key(pg.K_UP)
        self.key(pg.K_1)
        self.key(pg.K_RETURN, repeat=True)
        self.assertEqual((s.truth_index, s.path.read_bytes(), len(s.past)), (2, saved, edits))
        self.assertIn("O1", s.circuit.disabled)
        self.key(pg.K_KP_ENTER)
        self.key(pg.K_RETURN, repeat=True)
        self.assertEqual((s.mode, s.manual_reading, s.tips), ("play", "0.00 V", probes))
        self.app.draw()
        case = board.body(s, 2)
        self.assertEqual(self.player.surface.get_at((case.left + 5, case.top + 1)), pg.Color(ENABLED))
        self.assertEqual(len(s.past), edits + 1)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((s.path.read_bytes(), s.tips), (saved, probes))
        self.assertIn("Floating output", s.manual_reading)

    def test_retest_an_open_inverter_after_repair_without_moving_either_tip(self):
        s = self.s
        s.replace_board("NOT with enable")
        self.key(pg.K_m)
        self.touch("O1", "-")
        pair = s.tips.copy()
        self.key(pg.K_m)
        self.touch("B", "O1-")
        self.click((820, 694))
        self.click(s.retest_button.center)
        self.assertEqual(s.tips, pair)
        self.assertEqual(s.probe_issue.gate.enable, "O1-")
        self.assertIsNone(s.probe_focus)
        self.key(pg.K_s)
        self.assertEqual(s.probe_issue.gate.enable, "O1-")
        self.click(library.RUN.center)
        self.app.advance(12)
        self.app.draw()
        self.assertTrue(s.alert)
        self.key(pg.K_v)
        self.assertIsNone(s.tips)
        self.touch("O1-", "-")
        original = s.snapshot(), len(s.past), s.path.read_bytes()
        self.key(pg.K_v)
        self.assertEqual((s.tips, s.manual_reading), (pair[::-1], "-5.00 V"))
        self.assertEqual((s.snapshot(), len(s.past), s.path.read_bytes()), original)
        self.key(pg.K_1)
        self.assertEqual(s.manual_reading, "0.00 V")
        self.key(pg.K_BACKSPACE)
        self.key(pg.K_m)
        self.assertFalse(s.can_retest)

    def test_retest_never_interrupts_a_wire_or_restores_holes_on_a_replaced_build(self):
        s = self.s
        s.replace_board("Voltage divider")
        self.key(pg.K_m)
        self.touch("T1", "-")
        self.key(pg.K_m)
        self.assertTrue(s.can_retest)
        for mod in (pg.KMOD_CTRL, pg.KMOD_ALT, pg.KMOD_GUI, pg.KMOD_SHIFT):
            self.key(pg.K_v, mod=mod)
        self.key(pg.K_v, repeat=True)
        self.assertIsNone(s.tips)
        self.touch("T1")
        self.key(pg.K_v)
        s.retest()  # A click from the previous frame.
        self.assertEqual((s.start, s.tips), (s.pins["T1"], None))
        self.key(pg.K_ESCAPE)
        self.assertTrue(s.can_retest)
        s.replace_board("Two-button AND")
        self.assertFalse(s.can_retest)
        self.key(pg.K_v)
        self.assertIsNone(s.tips)

    def test_retest_between_boards_keeps_polarity_until_the_second_board_is_removed(self):
        s = self.s
        self.touch("+")
        self.click((905, 642))
        other = hole(1, 7, 0)
        self.click(board.point(other))
        self.key(pg.K_m)
        self.click(board.point(other))
        self.click((751, 642))
        self.touch("-")
        self.assertEqual(s.manual_reading, "5.00 V")
        self.key(pg.K_m)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)  # Remove only the jumper.
        self.key(pg.K_v)
        self.assertEqual(s.tips, [other, s.pins["-"]])
        self.assertIn("Floating red", s.manual_reading)
        self.key(pg.K_m)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(s.pages, 1)
        self.assertFalse(s.can_retest)
        self.key(pg.K_v)
        self.assertIsNone(s.tips)

    def test_recent_recomputes_each_saved_gate_and_meter_before_reopening(self):
        s = self.s
        s.replace_board("NOT with enable")
        self.key(pg.K_m)
        self.touch("O1", "-")
        for button in (None, pg.K_1, pg.K_2):
            if button:
                self.key(button)
            self.click((380, 34))
            self.click((920, 113))
            self.key(pg.K_ESCAPE)
        before = s.snapshot(), s.tips.copy(), len(s.past)
        self.click((380, 34))
        self.assertEqual([p.reading for p in s.previews], ["FLOAT", "0.00 V", "5.00 V"])
        self.assertIn("NOT off", s.previews[0].status)
        self.assertIn("NOT enabled", s.previews[1].status)
        self.assertIn("OUT 0", s.previews[1].status)
        self.assertIn("OUT 1", s.previews[2].status)
        self.assertEqual((s.snapshot(), s.tips, len(s.past)), before)
        self.click((930, 406))
        self.assertEqual((s.manual_reading, s.tips), ("0.00 V", before[1]))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((s.snapshot(), s.tips), before[:2])
        self.assertIn("O1", s.circuit.disabled)

    def test_new_build_keyboard_starts_on_cancel_and_archives_only_after_paint(self):
        s = self.s
        s.replace_board("Balanced bridge")
        self.key(pg.K_m)
        self.touch("R5", "T5")
        before = s.snapshot(), s.tips.copy(), len(s.past), s.path.read_bytes()
        s.open_panel("reset")
        for key in (pg.K_UP, pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
            self.key(key)
        self.assertEqual(s.mode, "reset")
        self.assertEqual((s.snapshot(), s.tips, len(s.past), s.path.read_bytes()), before)
        self.app.draw()
        self.key(pg.K_RETURN)
        self.assertEqual(s.mode, "play")
        self.assertEqual((s.snapshot(), s.tips, len(s.past), s.path.read_bytes()), before)

        for via_mouse in (False, True):
            with self.subTest(via_mouse=via_mouse):
                s.open_panel("reset")
                self.app.draw()
                with patch.object(s, "remember", wraps=s.remember) as archived:
                    if via_mouse:
                        clear = next(box for box, action in s.c.targets if action == s.replace_board)
                        self.player.press_before_redraw(clear.center)
                    else:
                        self.key(pg.K_UP)
                        self.key(pg.K_KP_ENTER, repeat=True)
                        self.assertEqual(s.mode, "reset")
                        self.key(pg.K_KP_ENTER)
                    self.key(pg.K_KP_ENTER, repeat=True)
                archived.assert_called_once()
                self.assertTrue(s.empty)
                self.assertEqual((s.mode, len(s.past)), ("play", before[2] + 1))
                saved, = sandbox_save.recent(s.recent_path)
                self.assertEqual((saved.state, saved.probes), (before[0], tuple(before[1])))
                self.app.draw()
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual((s.snapshot(), s.tips, len(s.past), s.path.read_bytes()), before)

    def test_tip_names_follow_the_actual_strip_and_both_readings_refresh(self):
        s = self.s
        s.replace_board("NOT with enable")
        for pin, name in (("X1", "IN"), ("O1", "OUT"), ("O1+", "P+"), ("O1-", "EN")):
            pad = s.pins[pin]
            for h in (pad, hole(pad[1], pad[2], 0)):
                self.assertEqual(contact_role(s.circuit, h), f"{pin}  ·  NOT {name}")
        self.assertEqual(contact_role(s.circuit, s.pins["-"]), "Ground")
        self.assertEqual(contact_role(s.circuit, s.pins["R1"]), "R1  ·  330 Ω")
        self.assertEqual(contact_role(s.circuit, s.pins["A1"]), "A1  ·  Green LED +")
        self.key(pg.K_m)
        self.touch("O1", "O1-")
        self.app.draw()
        self.assertEqual([s.tip_labels[h][1] for h in s.tips], ["5.00 V", "0.00 V"])
        self.key(pg.K_s)
        self.assertEqual(s.manual_reading, "-5.00 V")
        self.key(pg.K_2)
        self.app.draw()
        self.assertEqual([s.tip_labels[h][1] for h in s.tips], ["5.00 V", "FLOAT"])
        with patch.object(s.circuit, "row_voltage", wraps=s.circuit.row_voltage) as measure:
            self.app.draw()
            self.app.draw()
            measure.assert_not_called()

    def test_input_keys_pause_during_edits_help_and_meter_moves(self):
        s = self.s
        s.replace_board("Two-button AND")
        original = s.snapshot()
        for key in (pg.K_1, pg.K_KP2, pg.K_t):
            self.key(key, repeat=True)
            for mod in (pg.KMOD_CTRL, pg.KMOD_ALT, pg.KMOD_GUI, pg.KMOD_SHIFT):
                self.key(key, mod=mod)

        def paused():
            self.key(pg.K_1)
            self.key(pg.K_t)
            self.assertEqual(s.snapshot(), original)
            self.assertNotEqual(s.mode, "truth")

        self.touch("A")
        paused()
        self.assertEqual(s.start, s.pins["A"])
        self.click(library.TRUTH.center)
        self.key(pg.K_ESCAPE)
        self.assertEqual(s.start, s.pins["A"])
        self.key(pg.K_ESCAPE)
        self.key(pg.K_m)
        self.touch("O1", "-")
        self.key(pg.K_TAB)
        paused()
        self.assertEqual(s.moving_tip, 0)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_F1)
        paused()
        self.assertEqual(s.mode, "controls")
        self.key(pg.K_ESCAPE)
        self.click(library.card("xor").center)
        paused()
        self.assertEqual(s.pending, "xor")
        self.key(pg.K_ESCAPE)
        self.assertEqual(s.tips, [s.pins["O1"], s.pins["-"]])
        self.key(pg.K_1)
        self.key(pg.K_KP2)
        self.assertEqual(s.manual_reading, "5.00 V")

    def test_keys_and_table_keep_the_visible_order_after_replacing_button_a(self):
        s = self.s
        s.replace_board("NOT with enable")
        self.click(board.body(s, 0).center, 3)
        self.add("button", 0)
        self.assertEqual(s.numbered_buttons, ("B", "A"))
        self.key(pg.K_1)
        self.assertEqual(s.bits, {"B": 1, "A": 0})
        self.assertIn("O1", s.circuit.disabled)
        self.key(pg.K_t)
        self.app.draw()
        self.assertEqual((s.truth_index, s.control_roles), (2, {"A": "IN", "B": "EN"}))
        self.key(pg.K_UP)
        self.key(pg.K_RETURN)
        self.assertEqual(s.bits, {"B": 0, "A": 1})
        self.assertEqual(s.live.levels["O1"], 0)

    def test_live_row_can_be_on_page_two_and_a_switch_change_is_one_edit(self):
        s = self.s
        s.replace_board("Lamp and switch")
        for slot in (0, 6, 8, 11):
            self.add("button", slot)
        for k in (pg.K_1, pg.K_KP3, pg.K_4):
            self.key(k)
        self.key(pg.K_m)
        self.touch("S2", "-")
        before, probes = s.snapshot(), s.tips.copy()
        self.key(pg.K_t)
        self.app.draw()
        self.assertEqual((s.row_page, s.truth_index), (1, 23))
        self.key(pg.K_PAGEUP)
        self.assertEqual((s.row_page, s.truth_index), (0, 7))
        self.key(pg.K_END)
        self.key(pg.K_UP)
        self.assertEqual(s.samples[s.truth_index].reading, "FLOAT")
        self.assertEqual(s.snapshot(), before)
        self.key(pg.K_RETURN)
        self.assertTrue(s.switch_open)
        self.assertIn("Floating red", s.manual_reading)
        self.assertEqual(s.bits, dict.fromkeys("ABCD", 1))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((s.snapshot(), s.tips, s.manual_reading), (before, probes, "5.00 V"))

    def test_short_circuit_row_keeps_the_switch_open_and_the_probes_in_place(self):
        s = self.s
        s.replace_board("Lamp and switch")
        self.player.click_switch(s)
        self.touch("S2", "-")
        self.key(pg.K_m)
        self.touch("S1", "S2")
        saved = s.snapshot(), s.tips.copy(), len(s.past)
        self.key(pg.K_t)
        self.app.draw()
        row = library.truth_page(s)
        _, pitch, panel = library.truth_layout(s)
        self.click((row.centerx, panel.top + 159 + pitch + pitch // 2))
        self.assertTrue(s.samples[s.truth_index].short)
        with patch.object(library, "wrap", wraps=library.wrap) as text:
            self.app.draw()
        self.assertIn("Short blocked. This setting would join the supplies.",
                      [call.args[1] for call in text.call_args_list])
        self.assertEqual((s.snapshot(), s.tips, len(s.past)), saved)
        self.key(pg.K_UP)
        self.assertIsNone(s.short_attempt_at)
        self.key(pg.K_DOWN)
        self.assertTrue(s.samples[s.truth_index].short)
        self.key(pg.K_RETURN)
        self.assertEqual(s.short_attempt_at, s.c.animation_time)
        self.assertEqual(s.mode, "truth")
        self.key(pg.K_ESCAPE)
        self.assertEqual((s.snapshot(), s.tips, len(s.past)), saved)
        self.assertEqual(s.manual_reading, "5.00 V")

    def test_follow_a_marked_jumper_across_boards_without_disturbing_the_meter(self):
        s = self.s
        s.replace_board("NOT with enable")
        self.touch("+")
        self.click((905, 641))
        for row in (1, 3):
            self.click(board.point(hole(1, 29, row)))
        self.click((750, 641))
        self.touch("-")
        self.key(pg.K_m)
        self.touch("O1", "-")
        s.view.change(4, (721, 420))
        self.click(library.RUN.center)
        wire = s.wire_marker
        self.assertTrue(wire and s.circuit.short)
        saved = s.wires.copy(), len(s.past), s.tips.copy(), s.view.zoom
        for i in (0, 1, 0):
            self.click(WIRE_ENDS[i].center)
            h = wire[i]
            self.assertEqual((s.page, s.indication[0]), (h[1], board.point(h)))
            self.assertTrue(s.view.crop.collidepoint(board.point(h)))
            self.assertIn(board.address(wire[1 - i]), s.indication[2])
            self.assertEqual(s.wire_marker, wire)
            self.assertEqual((s.wires, len(s.past), s.tips, s.view.zoom), saved)
        self.click((819, 694))
        self.assertEqual((s.tips, s.manual_reading), (saved[2], "5.00 V"))
        self.assertNotIn(wire, s.wires)
        s.find_marked_end(wire, wire[1])  # Late click from an earlier frame
        self.assertIsNone(s.wire_marker)
        self.assertEqual(s.page, 0)
        self.click((55, 646))
        self.assertEqual(s.wires, saved[0])
        self.assertTrue(s.circuit.short)

    def test_recover_a_shorted_meter_without_losing_the_probes(self):
        s = self.s
        s.replace_board("NOT with enable")
        wires = s.wires.copy()
        self.touch("+", "-")
        self.key(pg.K_m)
        self.touch("O1", "-")
        probes = s.tips.copy()
        self.key(pg.K_t)
        self.assertEqual(s.mode, "play")
        self.assertIsNotNone(s.wire_marker)
        self.assertIn("short", s.manual_reading)
        self.assertEqual(s.tips, probes)
        self.click((820, 694))
        self.assertEqual((s.wires, s.tips, s.manual_reading), (wires, probes, "5.00 V"))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(s.circuit.short)
        self.click(library.RUN.center)
        self.app.advance(10)
        self.assertEqual(s.tips, probes)
        self.key(pg.K_z, mod=pg.KMOD_CTRL | pg.KMOD_SHIFT)
        self.assertEqual((s.wires, s.tips, s.manual_reading), (wires, probes, "5.00 V"))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.key(pg.K_y)
        self.assertTrue(s.circuit.short)
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertEqual((s.wires, s.tips, s.manual_reading), (wires, probes, "5.00 V"))
