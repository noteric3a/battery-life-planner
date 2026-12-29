"""Exercise the gate close-up through the same controls as a player."""

from unittest.mock import patch

from battery_quest.island import gate_lab, gate_paths, gate_practice, island_sheet, not_sheet
from battery_quest.island.island_circuit import Circuit
from battery_quest.island.gate_display import gate_values
from battery_quest.island.island_sheet import practice_setup
from tests.island.test_board_workspace import BoardWindowFixture, board, build, pg


class GateLabPlay(BoardWindowFixture):
    def frame(self, delay=.4):
        self.app.advance(delay)
        self.app.present(delay)

    def state(self):
        g = self.g
        return (g.snapshot(), g.bits.copy(), g.start, g.past[:], g.future[:], g.hints,
                g.view.crop.copy(), g.drafts.path.read_bytes())

    def open_gate(self, output):
        g = self.g
        gate = next(m for m in g.level.modules if m.pins[-1] == output and m.op)
        g.datasheet(gate)
        self.frame()
        self.assertIn(gate_lab.OPEN, [r for r, _ in g.c.targets])
        self.click(gate_lab.OPEN.center)
        self.assertEqual(g.mode, "gate_lab")
        self.assertIs(gate, g.gate_lab.module)
        return gate

    def labels(self):
        with patch.object(gate_lab, "center", wraps=gate_lab.center) as captions:
            self.frame()
        return [str(call.args[1]) for call in captions.call_args_list]

    def test_double_click_back_stops_on_the_sheet_with_a_jumper_in_hand(self):
        self.begin(8, wired=True)
        self.use(board.point(self.g.pins["+"]))
        before = self.state()
        self.open_gate("P")
        self.click(gate_lab.BACK.center, delay=.035)
        self.click(gate_lab.BACK.center)
        self.assertEqual(self.g.mode, "sheet")
        self.assertEqual(self.state(), before)
        self.click(gate_lab.BACK.center)
        self.assertEqual(self.g.mode, "play")
        self.assertEqual(self.state(), before)

    def test_all_six_gate_rules_and_tried_rows_match_the_displayed_output(self):
        for n, output, expected in ((7, "N", "10"), (8, "P", "0001"), (9, "O", "0111"),
                                    (13, "X", "0110"), (29, "P", "1110"), (30, "O", "1000")):
            with self.subTest(level=n):
                self.begin(n)
                g = self.g
                before = self.state()
                m = self.open_gate(output)
                symbol = pg.mask.from_surface(gate_lab.lab_symbol(m.op, True))
                w, h = symbol.get_size()
                for y in ((h // 2,) if m.enable else (h // 2 - 24, h // 2 + 24)):
                    self.assertTrue(symbol.get_at((0, y)))
                self.assertTrue(symbol.get_at((w - 1, h // 2)))
                self.assertEqual(g.gate_lab.seen, {0: int(expected[0])})
                for i, rect in reversed(list(enumerate(gate_lab.rows(m)))):
                    self.click(rect.center)
                    self.assertEqual(g.pin_setting, i)
                    self.assertIn(f"{5 * int(expected[i])} V", self.labels())
                    self.assertEqual(g.gate_lab.seen[i], int(expected[i]))
                self.assertEqual(g.gate_lab.seen, dict(enumerate(map(int, expected))))
                self.key(pg.K_ESCAPE)
                self.assertEqual(g.mode, "sheet")
                self.key(pg.K_ESCAPE)
                self.assertEqual(self.state(), before)

    def test_xray_traces_only_the_connected_driver_for_all_twenty_input_pairs(self):
        # Each digit counts the conducting gold branches, including simultaneous ones.
        for n, output, counts in ((8, "P", "0001"), (9, "O", "0112"), (13, "X", "0110"),
                                  (29, "P", "2110"), (30, "O", "1000")):
            self.begin(n)
            g = self.g
            before = self.state()
            m = self.open_gate(output)
            self.key(pg.K_x)
            for i, rect in enumerate(gate_lab.rows(m)):
                with self.subTest(gate=m.op, setting=i):
                    self.click(rect.center)
                    with patch.object(gate_paths, "marker", wraps=gate_paths.marker) as pulses:
                        self.frame(.24)
                    high = int(counts[i])
                    result = int(high > 0)
                    self.assertEqual(g.gate_lab.seen[i], result)
                    self.assertEqual(pulses.call_count, high or 1)
                    for call in pulses.call_args_list:
                        self.assertEqual(call.args[2], result)
                        self.assertEqual(call.args[1][0], gate_paths.ONE if result else gate_paths.ZERO)
                        self.assertEqual(call.args[1][-1], gate_lab.OUTPUT.midleft)
                    # Test the painted links, independently of the displayed number.
                    self.frame(1.35)
                    end = (gate_lab.OUTPUT.left - 7, gate_lab.OUTPUT.centery)
                    for bit, (x, y) in enumerate((gate_paths.ZERO, gate_paths.ONE)):
                        color = pg.Color(gate_paths.TRACE[bit])
                        mask = pg.mask.from_threshold(g.c.screen, color, (1, 1, 1, 255))
                        connected = mask.connected_component((x + 24, y)).get_at(end)
                        self.assertEqual(bool(connected), bit == result)
            self.key(pg.K_ESCAPE)
            self.key(pg.K_ESCAPE)
            self.assertEqual(self.state(), before)

    def test_xray_preview_pin_and_leave_use_the_same_practice_inputs(self):
        self.begin(8, wired=True)
        g = self.g
        self.use(board.point(g.pins["+"]))
        before = self.state()
        m = self.open_gate("P")
        lab = g.gate_lab
        original = g.pin_setting, g.pin_started, lab.changed, lab.seen.copy()
        with patch.object(pg.mouse, "get_pos", return_value=gate_lab.CHIP.center) as pointer:
            self.frame()
            self.assertTrue(lab.inspecting)
            self.assertFalse(lab.xray)
            pointer.return_value = (gate_paths.FACE.left + 6, gate_paths.FACE.centery)
            self.frame()
            self.assertTrue(lab.inspecting)
            pointer.return_value = (20, 20)
            self.frame()
            self.assertFalse(lab.inspecting)
            self.assertEqual((g.pin_setting, g.pin_started, lab.changed, lab.seen), original)
            pointer.return_value = gate_lab.CHIP.center
            self.frame()
            self.click(gate_lab.CHIP.center)
            self.assertTrue(lab.xray)
            self.key(pg.K_x)
            self.assertFalse(lab.inspecting or lab.xray)
            self.frame()
            self.assertFalse(lab.inspecting)
            pointer.return_value = (20, 20)
            self.frame()
            pointer.return_value = gate_lab.CHIP.center
            self.frame()
            self.assertTrue(lab.inspecting)
        self.key(pg.K_x, mod=pg.KMOD_CTRL)
        self.key(pg.K_x, repeat=True)
        self.assertFalse(lab.xray)
        self.click(gate_lab.XRAY.center)
        self.assertEqual((g.pin_setting, g.pin_started, lab.seen), (original[0], original[1], original[3]))
        self.click(gate_lab.inputs(m)[0].center)
        self.key(pg.K_KP2)
        self.assertTrue(lab.xray and lab.seen[3] == 1)
        self.click(gate_lab.COPY.center)
        self.assertEqual((g.pin_setting, lab.xray), (0, True))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.state(), before)

    def test_steady_xray_and_the_simple_not_gate(self):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = True
        self.begin(13)
        self.open_gate("X")
        g = self.g
        with patch.object(gate_paths, "marker", wraps=gate_paths.marker) as pulse:
            self.key(pg.K_x)
            self.key(pg.K_2)
            self.assertTrue(g.gate_lab.inspecting)
            frame = pg.image.tobytes(g.c.screen.subsurface(gate_paths.FACE), "RGB")
            self.frame(.58)
            self.assertEqual(frame, pg.image.tobytes(g.c.screen.subsurface(gate_paths.FACE), "RGB"))
            pulse.assert_not_called()
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.begin(7)
        self.open_gate("N")
        with patch.object(pg.mouse, "get_pos", return_value=gate_lab.CHIP.center):
            self.key(pg.K_x)
            self.click(gate_lab.CHIP.center)
            self.assertFalse(g.gate_lab.inspecting or g.gate_lab.xray)
            self.assertTrue(g.pin_enabled)
            self.click(gate_lab.ENABLE.center)
            self.assertFalse(g.pin_enabled)
            self.assertIn("No signal", self.labels())

    def test_switching_off_is_not_a_zero_or_a_discovered_result(self):
        self.begin(7, wired=True)
        g = self.g
        self.key(pg.K_1)
        self.use(board.point(g.pins["+"]))
        self.assertEqual(g.start, g.pins["+"])
        before = self.state()
        m = self.open_gate("N")
        self.assertEqual(g.gate_lab.seen, {1: 0})
        self.click(gate_lab.ENABLE.center)
        self.key(pg.K_KP1)
        self.assertEqual((g.pin_setting, g.pin_enabled, g.gate_lab.seen), (0, False, {1: 0}))
        labels = self.labels()
        self.assertIn("No signal", labels)
        self.assertIn("N = 0", labels)
        self.assertIn("EN low", labels)
        self.key(pg.K_e)
        self.assertEqual(g.gate_lab.seen, {1: 0, 0: 1})
        self.assertEqual(gate_values(g, m), ((1, 0), (True, True)))
        self.click(gate_lab.COPY.center)
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, True))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.state(), before)

    def test_high_and_open_enable_are_distinct_even_when_both_gate_outputs_float(self):
        for enable, label in ((", + N-", "EN high"), ("", "EN open")):
            with self.subTest(enable=label):
                self.begin(7)
                g = self.g
                for wire in build(g.pins, "A N1, + N+" + enable, power_gates=False):
                    for h in wire:
                        self.use(board.point(h))
                self.open_gate("N")
                self.assertFalse(g.pin_enabled)
                captions = self.labels()
                self.assertIn(label, captions)
                self.assertIn("N = ?", captions)
                self.assertFalse(g.gate_lab.seen)
                self.key(pg.K_e)
                self.assertEqual(g.gate_lab.seen, {0: 1})
                self.assertEqual(gate_lab.COPY in [rect for rect, _ in g.c.targets], bool(enable))
                self.key(pg.K_b)
                # A known high can be copied. An open EN has no level to copy.
                self.assertEqual(g.pin_enabled, not enable)
                self.key(pg.K_ESCAPE)
                self.key(pg.K_ESCAPE)

    def test_lesson_not_practice_matches_wired_low_high_and_open_enable(self):
        self.begin(7, wired=True)
        g = self.g
        g.teach()
        self.frame()
        before = self.state(), g.example.bits.copy()
        self.key(pg.K_d)
        self.assertTrue(g.sheet_practice)

        plan = "A N1, + N+, N L, K R1, R2 -"
        for level, feed, socket in zip(not_sheet.LEVELS, (", - N-", ", + N-", ""), not_sheet.ENABLE, strict=True):
            wires = build(g.pins, plan + feed, alternate=True, power_gates=False)
            expected = [row.levels.get("N") for row in Circuit(g.level, g.pins, wires).rows]
            self.click(socket.center)
            self.assertEqual(g.pin_enable_level, level)
            for bit, out in enumerate(expected):
                if g.pin_setting != bit:
                    self.key(pg.K_1)
                with patch.object(not_sheet, "signal", wraps=not_sheet.signal) as signal:
                    self.frame()
                self.assertEqual([call.args[3] for call in signal.call_args_list], [bit, out])

        self.key(pg.K_e)
        self.assertEqual((g.pin_setting, g.pin_enable_level), (1, 0))
        self.key(pg.K_e)
        self.assertEqual(g.pin_enable_level, 1)
        self.key(pg.K_g)
        self.assertTrue(g.sheet_practice)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_d, mod=0))
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_g, mod=0))
        self.assertEqual((g.mode, g.sheet_practice), ("sheet", False))
        with patch.object(gate_practice, "center", wraps=gate_practice.center) as text:
            self.frame()
        self.assertIn("5 V   •   Off", [call.args[1] for call in text.call_args_list])
        self.key(pg.K_g)
        self.assertEqual((g.mode, g.pin_enable_level), ("gate_lab", 1))
        self.key(pg.K_e)
        self.key(pg.K_e)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_d)
        self.assertTrue(g.sheet_practice)
        self.assertIsNone(g.pin_enable_level)
        self.assertFalse(g.pin_enabled)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "lesson")
        self.assertEqual((self.state(), g.example.bits), before)

    def test_copy_uses_swapped_wires_and_an_unknown_lead_never_becomes_a_zero(self):
        for second in (", B P1", ""):
            with self.subTest(second=second):
                self.begin(8)
                g = self.g
                plan = "A P2, P R1, R2 L, K -" + second
                for wire in build(g.pins, plan, alternate=True):
                    for h in wire:
                        self.use(board.point(h))
                self.key(pg.K_2)
                before = self.state()
                m = self.open_gate("P")
                self.assertEqual(practice_setup(g, m), (2, True) if second else None)
                self.assertIn("P1 = 1" if second else "P1 = ?", self.labels())
                self.assertEqual(gate_lab.COPY in [r for r, _ in g.c.targets], bool(second))
                self.click(gate_lab.inputs(m)[1].center)
                self.assertEqual(g.pin_setting, 3 if second else 1)
                self.key(pg.K_b)
                self.assertEqual(g.pin_setting, 2 if second else 1)
                self.assertEqual(self.state(), before)
                self.key(pg.K_ESCAPE)
                self.key(pg.K_ESCAPE)

    def test_only_painted_rows_count_and_shortcuts_stay_with_the_visible_page(self):
        for steady in (False, True):
            self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
            self.begin(8, wired=True)
            g, press = self.g, self.player.meter_key
            g.datasheet()
            press(pg.K_g)
            self.assertEqual(g.mode, "sheet")
            self.frame()
            self.key(pg.K_g, repeat=True)
            self.key(pg.K_g, mod=pg.KMOD_CTRL)
            self.assertEqual(g.mode, "sheet")
            press(pg.K_g)
            press(pg.K_1)
            press(pg.K_ESCAPE)
            self.assertEqual((g.mode, g.pin_setting), ("gate_lab", 0))
            self.frame(.03)
            self.assertEqual(self.app.transition.outgoing is None, steady)
            self.frame()
            self.key(pg.K_KP1, repeat=True)
            self.key(pg.K_1, mod=pg.KMOD_CTRL)
            press(pg.K_1)
            press(pg.K_KP2)
            self.frame()
            self.assertEqual(g.gate_lab.seen, {0: 0, 3: 1})
            self.key(pg.K_DOWN)
            self.assertEqual(g.pin_setting, 0)
            self.key(pg.K_UP)
            self.assertEqual(g.pin_setting, 3)
            press(pg.K_ESCAPE)
            press(pg.K_1)
            press(pg.K_DOWN)
            self.assertEqual((g.mode, g.pin_setting, g.sheet_module.op), ("sheet", 3, "AND"))
            self.frame(.03)
            self.assertEqual(self.app.transition.outgoing is None, steady)
            self.frame()
            self.key(pg.K_g)
            self.assertEqual(g.gate_lab.seen, {0: 0, 3: 1})
            self.key(pg.K_ESCAPE)
            self.key(pg.K_ESCAPE)

    def test_same_kind_different_pins_keep_separate_tables_in_the_lesson(self):
        self.begin(9)
        g = self.g
        g.teach()
        self.frame()
        before = g.example.bits.copy()
        self.open_gate("O")
        self.assertIn("Pin guide", self.labels())
        self.assertNotIn(gate_lab.COPY, [r for r, _ in g.c.targets])
        self.key(pg.K_1)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_DOWN)
        self.assertEqual(g.sheet_module.pins[-1], "T")
        self.key(pg.K_g)
        self.assertEqual(g.gate_lab.seen, {0: 0})
        self.key(pg.K_ESCAPE)
        self.key(pg.K_UP)
        self.key(pg.K_g)
        self.assertEqual(g.gate_lab.seen, {0: 0, 2: 1})
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.example.bits), ("lesson", before))
