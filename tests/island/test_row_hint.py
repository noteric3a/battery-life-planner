"""Inspect a failed test in place and explore the circuit without changing the board."""

from unittest.mock import patch

from battery_quest.island import row_hint
from battery_quest.island.island_editor import WIRE_ENDS
from battery_quest.island.island_table import TABLE_BUTTON, table_layout
from tests.island.test_board_workspace import BUILDS, BoardWindowFixture, board, build, pg


class RowHintPlay(BoardWindowFixture):
    def install(self, level, plan, *, alternate=False):
        self.begin(level)
        g = self.g
        for wire in build(g.pins, plan, alternate=alternate):
            for end in wire:
                self.use(board.point(end), delay=.09)
            self.assertIn(wire, g.wires)

    def check(self):
        self.key(pg.K_RETURN, .85)
        if self.g.mode == "flow":
            self.key(pg.K_SPACE, .85)

    def state(self):
        g = self.g
        return (g.snapshot(), g.bits.copy(), g.last_sample, g.tick_at, g.hints, g.stage,
                g.marked_case, g.indication, g.view.crop.copy(), g.past[:], g.future[:],
                g.drafts.path.read_bytes())

    def explore(self):
        g = self.g
        self.before = self.state()
        case = g.marked_case
        self.key(pg.K_h, .85)
        visit = g.hint_visit
        self.assertEqual(visit.target, g.pins[case.pin])
        self.assertEqual(visit.lines[0], case.result)
        self.assertNotIn(case.advice, visit.lines)
        model = visit.illustration
        self.assertIsInstance(model, row_hint.RowPractice)
        self.assertIs(model.checked, g.circuit.rows[int(case.inputs, 2)])
        self.player.meter_key(pg.K_RETURN)
        self.player.meter_key(pg.K_1)
        self.player.meter_key(pg.K_TAB)
        self.frame()
        self.assertIs(model.preview, model.checked)
        self.assertIsNone(visit.reaction)
        return model

    def close(self):
        self.key(pg.K_ESCAPE, .85)
        self.assertIsNone(self.g.hint_visit)
        self.assertEqual(self.state(), self.before)

    def test_first_page_shows_tested_inputs_separately_from_the_live_board(self):
        self.install(8, "A P1 P2, P L, K R1, R2 -")
        g = self.g
        self.check()
        self.assertEqual((g.live.inputs, g.marked_case.inputs), ("00", "10"))
        before = self.state()
        with patch.object(row_hint.board_text, "show", wraps=row_hint.board_text.show) as text:
            self.key(pg.K_h, .85)
        model = g.hint_visit.illustration
        self.assertEqual((model.on_board, model.checked.inputs), ("00", "10"))
        labels = [call.args[2] for call in text.call_args_list]
        self.assertIn("Board now", labels)
        self.assertIn("Tested L", labels)
        self.assertIn("1 On", labels)
        self.assertIn("0 Off", labels)
        self.key(pg.K_ESCAPE, .85)
        self.assertEqual(self.state(), before)
        g.try_inputs("10")
        self.frame()
        self.assertEqual(g.live.inputs, "10")
        self.assertTrue(g.is_lit("L"))
        with patch.object(row_hint.board_text, "show", wraps=row_hint.board_text.show) as text:
            self.key(pg.K_h, .85)
        self.assertIsNone(g.hint_visit.illustration.on_board)
        self.assertFalse(any(call.args[2] == "Board now" for call in text.call_args_list))
        self.assertEqual(g.live.inputs, "10")

    def test_radio_names_the_checked_and_preview_receiver_decisions(self):
        for pattern, checked, goal, expected, steady in (
            ("111", "0", "1", ["Resend", "Accept", "Resend", "Resend"], True),
            ("101", "1", "0", ["Accept", "Resend", "Accept", "Accept"], False),
        ):
            with self.subTest(pattern=pattern):
                self.install(10, BUILDS[10].replace("C Y2", "- Y2"), alternate=steady)
                g = self.g
                self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                for pin, bit in zip("ABC", pattern, strict=True):
                    if g.bits[pin] != int(bit):
                        g.toggle(pin)
                self.check()
                self.assertEqual((g.marked_case.inputs, g.live.inputs), (pattern, pattern))
                with patch.object(row_hint.board_text, "show", wraps=row_hint.board_text.show) as text:
                    model = self.explore()
                self.assertEqual((model.checked.actual, model.checked.target), (checked, goal))
                self.assertIn(f"{expected[0]} ({checked})", [call.args[2] for call in text.call_args_list])
                self.assertIn(f"{expected[1]} ({goal})", [call.args[2] for call in text.call_args_list])
                with patch.object(row_hint.board_text, "show", wraps=row_hint.board_text.show) as text:
                    if steady:
                        self.key(pg.K_3)
                    else:
                        self.click(model.controls[2].center)
                labels = [call.args[2] for call in text.call_args_list if call.args[2] in ("Accept", "Resend")]
                self.assertEqual(labels[-4:], expected)
                self.assertEqual((model.checked.inputs, model.preview.inputs), (pattern, pattern[:2] + "0"))
                self.assertFalse(model.checked.passed)
                self.assertTrue(model.preview.passed)
                self.close()

    def test_quiet_water_keeps_the_original_failure_and_repairs_the_real_wire(self):
        self.install(30, BUILDS[30].replace("C P2", "B P2"))
        g = self.g
        self.check()
        self.assertEqual((g.live.inputs, g.marked_case.inputs), ("000", "001"))
        case = g.marked_case
        model = self.explore()
        self.assertEqual(model.output, "L")
        self.assertEqual((model.checked.actual, model.checked.target), ("0", "1"))
        self.key(pg.K_3, repeat=True)
        self.key(pg.K_3, mod=pg.KMOD_CTRL)
        self.assertIs(model.preview, model.checked)
        self.key(pg.K_KP3)
        self.assertIs(model.preview, g.circuit.rows[0])
        self.assertIn("goal changed with C", g.hint_visit.current_line)
        self.click(model.controls[0].center)
        self.assertIs(model.preview, g.circuit.rows[4])
        self.assertIn("2 bits changed", g.hint_visit.current_line)
        self.key(pg.K_r, mod=pg.KMOD_ALT)
        self.assertEqual(model.preview.inputs, "100")
        self.click(row_hint.RESET.center)
        self.assertIs(model.preview, model.checked)
        self.close()
        self.assertIs(g.marked_case, case)
        lead = g.circuit.case_wire(case)
        self.use(g.case_wire_button.center)
        self.use(WIRE_ENDS[lead.wire.index(lead.fixed)].center)
        self.use(board.point(g.pins["C"]))
        self.assertFalse(g.circuit.error)
        self.assertTrue(all(row.passed for row in g.circuit.rows))
        self.assertEqual(g.hints, 0)

    def test_saved_q_examples_never_tick_or_replace_the_inspected_row(self):
        g = self.g
        self.install(43, BUILDS[43].replace("A D0, B D1", "A D1, B D0"), alternate=True)
        if not self.ui.panels:
            self.key(pg.K_F2)
        self.use(TABLE_BUTTON.center)
        self.click(table_layout(len(g.circuit.rows))[2][11].center, delay=.85)
        self.assertEqual((g.marked_case.inputs, g.live.inputs), ("1011", "0000"))
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            model = self.explore()
            self.assertEqual((model.output, model.column), ("D1", 2))
            self.assertIn("Try a different saved bit.", g.hint_visit.current_line)
            self.assertIsNone(model.lamp)
            # Both lamps follow saved 11. A and B reach D1 and D0 in the wrong order.
            self.assertEqual((model.checked.actual, model.checked.target), ("1110", "1101"))
            self.key(pg.K_KP4, .06)
            button = model.controls[3]
            early = pg.image.tobytes(g.c.screen.subsurface(button), "RGB")
            self.frame()
            self.assertEqual(early == pg.image.tobytes(g.c.screen.subsurface(button), "RGB"), steady)
            self.assertIs(model.preview, g.circuit.rows[10])
            self.key(pg.K_t)
            self.assertEqual(self.state(), self.before)
            self.key(pg.K_RIGHT)
            self.key(pg.K_1)
            self.key(pg.K_LEFT)
            self.assertEqual(model.preview.inputs, "1010")
            self.key(pg.K_r)
            self.assertIs(model.preview, model.checked)
            self.close()

    def test_sos_cache_suggests_a_contrast_for_the_checked_data_input(self):
        wrong = BUILDS[48].replace("O I, B J", "O J, B I")
        for row, chosen, other, alternate, readings in (
            ("100", 0, 2, False, ("00", "01")),
            ("001", 2, 0, True, ("10", "11")),
        ):
            with self.subTest(row=row):
                self.install(48, wrong, alternate=alternate)
                if not self.ui.panels:
                    self.key(pg.K_F2)
                self.use(TABLE_BUTTON.center)
                self.click(table_layout(8)[2][int(row, 2)].center, delay=.85)
                model = self.explore()
                pin = model.inputs[chosen]
                advice = f"Change just {pin}. Does D0 follow the goal?"
                self.assertEqual((model.checked.inputs, model.output), (row, "D0"))
                self.assertEqual((model.checked.actual, model.checked.target), readings)
                self.assertEqual(self.g.hint_visit.current_line, advice)

                self.click(model.controls[other].center)
                self.assertEqual((model.preview.actual[1], model.preview.target[1]), ("0", "1"))
                self.key(pg.K_TAB)
                self.assertEqual(model.output, "L")
                self.assertIn("L matches on the bottom row. Look at D0.", self.g.hint_visit.current_line)
                self.key(pg.K_LEFT)
                self.key(pg.K_RETURN)
                self.assertEqual(model.output, "L")
                self.assertIn("L matches on the bottom row. Look at D0.", self.g.hint_visit.current_line)
                self.key(pg.K_TAB)
                self.key(pg.K_2)
                preview = model.preview
                multi_change = "2 bits changed. D0 matches the goal below. Try switching just one back."
                self.assertEqual(self.g.hint_visit.current_line, multi_change)
                self.key(pg.K_RETURN)
                self.key(pg.K_LEFT)
                self.assertIs(model.preview, preview)
                self.assertEqual(self.g.hint_visit.current_line, multi_change)

                self.key(pg.K_r)
                self.assertIs(model.preview, model.checked)
                self.assertEqual(self.g.hint_visit.current_line, advice)
                self.click(model.controls[chosen].center)
                self.assertEqual((model.preview.actual[1], model.preview.target[1]), ("0", "0"))
                self.assertIn(f"Goal changed with {pin}. D0 stayed at 0.", self.g.hint_visit.current_line)

                self.key(pg.K_r)
                self.key(pg.K_2)
                self.assertIn("Goal changed with B. D0 stayed at 0.", self.g.hint_visit.current_line)
                self.assertEqual(model.checked.inputs, row)
                self.close()
                self.key(pg.K_F2)

    def test_lamp_match_is_scoped_to_the_selected_output(self):
        self.install(13, "A X1 P1, - X2, + P2, X L0, P L1, K0 R1, R2 -, K1 U1, U2 -")
        if not self.ui.panels:
            self.key(pg.K_F2)
        self.use(TABLE_BUTTON.center)
        self.click(table_layout(4)[2][2].center, delay=.85)
        self.key(pg.K_ESCAPE)
        model = self.explore()
        self.assertEqual(model.output, "L1")
        self.assertEqual(model.lamp.fixture, "stack")
        with patch.object(row_hint, "draw_match", wraps=row_hint.draw_match) as marks:
            self.key(pg.K_2)
        self.assertEqual((model.preview.actual, model.preview.target), ("11", "10"))
        self.assertFalse(model.preview.passed)
        self.assertEqual([call.args[3] for call in marks.call_args_list], [False, True])
        self.assertEqual(model.matches, (True, False))
        self.assertIn("Look at L0", self.g.hint_visit.current_line)
        self.click(model.tabs[1].center)
        self.assertEqual((model.output, model.lamp.fixture), ("L0", "crate"))
        self.assertEqual((model.checked.inputs, model.preview.inputs), ("10", "11"))
        self.assertIn("L0 stayed at 1", self.g.hint_visit.current_line)
        with patch.object(row_hint, "draw_tested_result", wraps=row_hint.draw_tested_result) as readings:
            self.key(pg.K_LEFT)
        self.assertEqual([call.args[2] for call in readings.call_args_list], ["Tested L1", "Goal"])
        self.assertEqual([call.args[5] for call in readings.call_args_list],
                         [model.checked.actual[model.initial], model.checked.target[model.initial]])
        self.assertEqual((model.output, model.preview.inputs), ("L0", "11"))
        self.key(pg.K_RETURN)
        with patch.object(row_hint, "draw_match", wraps=row_hint.draw_match) as marks:
            self.frame()
        self.assertEqual([call.args[3] for call in marks.call_args_list], [True, False])
        self.click(row_hint.RESET.center)
        self.assertIs(model.preview, model.checked)
        self.assertEqual((model.output, model.matches), ("L1", (False, True)))
        self.close()

    def test_tab_separates_lamps_and_data_waiting_for_tick(self):
        self.install(43, BUILDS[43].replace("A D0, B D1", "A D1, B D0"), alternate=True)
        if not self.ui.panels:
            self.key(pg.K_F2)
        self.use(TABLE_BUTTON.center)
        self.click(table_layout(16)[2][11].center, delay=.85)
        model = self.explore()
        self.assertEqual(model.output, "D1")
        self.assertEqual(model.matches, (True, True, False, False))
        self.key(pg.K_TAB, mod=pg.KMOD_CTRL)
        self.key(pg.K_TAB, repeat=True)
        self.click(model.tabs[0].center, button=3)
        self.assertEqual(model.output, "D1")
        self.key(pg.K_TAB)
        self.assertEqual(model.output, "D0")
        self.assertIsNone(model.lamp)
        self.key(pg.K_TAB)
        self.assertEqual((model.output, model.lamp.fixture), ("L1", "pair"))
        self.assertIn("Look at D1", self.g.hint_visit.current_line)
        self.key(pg.K_2)
        self.assertEqual(model.matches, (True,) * 4)
        self.assertIn("This row matches", self.g.hint_visit.current_line)
        self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
        self.assertEqual((model.output, model.preview.inputs), ("D0", "1111"))
        self.key(pg.K_RIGHT)
        self.key(pg.K_TAB)
        self.key(pg.K_LEFT)
        self.assertEqual((model.output, model.preview.inputs), ("D0", "1111"))
        self.key(pg.K_r)
        self.assertEqual((model.output, model.preview.inputs), ("D1", "1011"))
        self.close()

    def test_unsuffixed_lamp_keeps_its_own_art_next_to_l1(self):
        self.install(29, "A P1 N1, B P2, P L, N L1, K R1, R2 -, K1 U1, U2 -")
        self.check()
        model = self.explore()
        self.assertEqual((model.output, model.lamp.fixture), ("L1", "dock"))
        self.assertEqual(model.matches, (True, False))
        self.click(model.tabs[0].center)
        self.assertEqual((model.output, model.lamp.fixture), ("L", "mooring"))
        self.assertIn("Look at L1", self.g.hint_visit.current_line)
        self.close()

    def test_selector_compares_real_signposts_and_names_the_selected_input(self):
        plan = BUILDS[14].replace("A P1", "B P1").replace("B T2", "A T2")
        self.install(14, plan, alternate=True)
        self.check()
        model = self.explore()
        self.assertTrue(model.selector)
        self.assertFalse(model.tabs)
        self.key(pg.K_TAB)
        self.assertIsNone(self.g.hint_visit.reaction)
        with patch.object(row_hint, "mounted_fixture", wraps=row_hint.mounted_fixture) as art:
            self.key(pg.K_3)
        self.assertEqual([call.args[1][2] for call in art.call_args_list], [0, 0, 1, 1])
        self.assertEqual([call.args[1][0] for call in art.call_args_list], [True, False, False, True])
        self.close()

    def test_selector_clue_keeps_the_failed_rows_choice_in_view(self):
        for setting, picked, wrong, alternate in (
            (0, "A", ("A P1", "B P1"), False),
            (1, "B", ("B T2", "A T2"), True),
        ):
            with self.subTest(setting=setting):
                self.app.settings["reduced_motion"] = self.g.c.reduced_motion = alternate
                self.install(14, BUILDS[14].replace(*wrong), alternate=alternate)
                self.key(pg.K_1)
                if setting:
                    self.key(pg.K_3)
                self.check()
                model = self.explore()
                self.assertEqual(model.checked.inputs, f"10{setting}")
                self.assertIn(f"Keep C at {setting}. Change {picked}.", self.g.hint_visit.current_line)
                if setting:
                    self.click(model.controls[1].center)
                else:
                    self.key(pg.K_1)
                self.assertEqual(model.preview.inputs, ("000", "111")[setting])
                self.assertEqual(model.preview.actual, model.checked.actual)
                self.assertNotEqual(model.preview.target, model.checked.target)
                self.assertIn(f"The goal changed with {picked}", self.g.hint_visit.current_line)
                self.key(pg.K_3)
                self.assertEqual(model.preview.inputs[-1], str(1 - setting))
                self.key(pg.K_RETURN)
                self.assertIn(f"The check asked for {picked}.", self.g.hint_visit.current_line)
                self.close()

    def test_program_fault_and_unused_button_have_different_board_clues(self):
        for n, plan, clue in ((8, "A P1 P2, P L, K R1, R2 -", "listening"),
                              (38, BUILDS[38], "compare programs")):
            with self.subTest(n=n):
                self.install(n, plan)
                self.check()
                self.explore()
                self.assertIn(clue, self.g.hint_visit.lines[2])
                self.close()

    def test_exit_sign_input_key_can_try_a_checked_program(self):
        g = self.g
        self.install(38, BUILDS[38])
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        self.key(pg.K_p)
        self.key(pg.K_3)
        self.key(pg.K_RETURN, .85)
        self.assertEqual(g.mode, "flow")
        self.player.meter_key(pg.K_SPACE)
        self.assertEqual((g.mode, g.drawn_mode), ("play", "flow"))
        self.player.meter_key(pg.K_1)
        self.assertEqual(g.bits["A"], 0)
        self.frame()
        self.assertTrue(g.circuit.program_fault)
        case = g.marked_case
        self.assertEqual((case.inputs, case.pin), ("1", "E"))
        wires, hints = g.wires.copy(), g.hints

        self.key(pg.K_c)
        self.assertEqual(self.ui.drawer, "colors")
        self.key(pg.K_1)
        self.assertEqual(g.bits["A"], 0)
        self.assertIs(g.marked_case, case)

        for guide, key, target in ((False, pg.K_1, 1), (True, pg.K_KP1, 0)):
            with self.subTest(guide=guide):
                if guide:
                    self.key(pg.K_F2)
                self.assertEqual(self.ui.panels, guide)
                self.key(key, repeat=True)
                self.key(key, mod=pg.KMOD_SHIFT)
                self.assertEqual(g.bits["A"], 1 - target)
                self.key(key)
                self.assertEqual(g.bits["A"], target)
                self.assertFalse(g.alert)
                self.assertTrue(g.is_lit("L"))
                self.assertEqual((g.wires, g.hints), (wires, hints))
                self.check()
                self.assertEqual(g.marked_case, case)

        self.use(board.point(g.pins["R1"]))
        self.assertEqual(g.start, g.pins["R1"])
        self.key(pg.K_1)
        self.assertEqual((g.start, g.bits["A"]), (g.pins["R1"], 0))
        self.key(pg.K_ESCAPE)
        self.check()
        self.explore()
        self.close()
