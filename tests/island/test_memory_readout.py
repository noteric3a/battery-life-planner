"""Hover real flip-flops, keeping the socket grid and all shortcuts available."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.common.wiring import hole
from battery_quest.island.gate_display import gate_phase
from battery_quest.island.gate_focus import PRACTICE
from battery_quest.workbench import memory_readout
from tests.island.test_board_workspace import BUILDS, BoardWindowFixture, board, build, pg, ui


class MemoryReadoutChecks(BoardWindowFixture):
    def inspect(self, d="D0"):
        g = self.g
        i = next(j for j, m in enumerate(g.level.modules) if m.pins[0] == d)
        self.move(self.ui.project(g.view.screen(board.body(g, i).center)))
        self.frame(.04)
        self.assertIsNone(self.ui.diagram)
        self.frame(.62)
        self.assertEqual(g.inspected_gate, i)
        self.assertLessEqual(self.ui.diagram.bottom, ui.LARGE.top)
        return g.level.modules[i]

    def captions(self):
        with patch.object(memory_readout, "center", wraps=memory_readout.center) as text:
            self.frame(.03)
        return [call.args[1] for call in text.call_args_list]

    def test_first_click_on_a_previously_hidden_socket_starts_a_wire(self):
        self.begin(43, True)
        g, w = self.g, self.ui
        self.key(pg.K_1)
        before = g.snapshot(), g.bits.copy(), g.past[:], g.drafts.path.read_bytes()
        self.inspect()
        self.assertIn("From A", self.captions())
        self.assertTrue(all(not w.diagram.colliderect(r.window) for r in w.regions))
        socket = hole(0, 3, 0)
        pos = w.project(board.point(socket))
        self.move(pos)
        self.press(pos)
        self.release(pos)
        self.assertEqual(g.start, socket)
        self.frame()
        self.assertIsNone(w.diagram)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.bits, g.past, g.drafts.path.read_bytes()), before)
        self.inspect("D1")
        self.use(PRACTICE.center)
        self.assertEqual((g.mode, g.sheet_module.pins), ("sheet", ("D1", "Q1")))

    def test_backbeat_shows_live_d_but_only_moves_the_captured_value(self):
        self.begin(41, True)
        g = self.g
        part = self.inspect()
        for steady, after in ((False, 1), (True, 0)):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            self.assertEqual(g.next_memory["Q0"], after)
            with patch.object(memory_readout, "moving_bit", wraps=memory_readout.moving_bit) as bit:
                self.key(pg.K_t, delay=.13)
                self.assertEqual(memory_readout.readout(g, part)[:3], ("From N", 1 - after, after))
                words = self.captions()
            self.assertIn(f"D0={1 - after}", words)
            self.assertIn(f"Read {after}", words)
            self.assertIn(f"Q0={after}", words)
            self.assertEqual(bit.called, not steady)
            for call in bit.call_args_list:
                self.assertEqual(call.args[2], after)
        self.key(pg.K_F2)
        self.assertTrue(self.ui.panels)
        self.assertIsNone(self.ui.diagram)
        self.assertIs(g.level.modules[g.inspected_gate], part)

    def test_switch_stops_capture_on_both_chip_and_header_even_in_one_frame(self):
        self.begin(19, True)
        g = self.g
        self.key(pg.K_1)
        part = self.inspect()
        for delay in (.08, 0):
            with self.subTest(delay=delay), patch.object(memory_readout, "moving_bit") as bit:
                self.player.meter_key(pg.K_t)
                history = g.tick_at, g.last_sample
                self.assertIsNotNone(gate_phase(g, part))
                if delay:
                    self.frame(delay)
                    bit.assert_called()
                    bit.reset_mock()
                self.key(pg.K_1, delay=.06)
                self.assertEqual((g.tick_at, g.last_sample), history)
                self.assertIn("Read 1", self.captions())
                bit.assert_not_called()
                self.assertIsNone(gate_phase(g, part))

    def test_one_open_input_stops_both_without_erasing_held_data(self):
        self.begin(43, True)
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_2)
        self.key(pg.K_t)
        self.assertEqual(g.memory_value(g.bits), 3)
        wire = next(w for w in g.wires if g.pins["D1"] in w)
        for h in wire:
            self.use(board.point(h))
        self.key(pg.K_DELETE)
        self.assertNotIn(wire, g.wires)
        self.inspect()
        with patch.object(memory_readout, "paused_wave", wraps=memory_readout.paused_wave) as pause:
            self.key(pg.K_t)
            labels = self.captions()
        self.assertTrue(pause.called)
        self.assertIn("No D1 signal", labels)
        self.assertIn("Q0=1", labels)
        self.assertEqual(g.memory_value(g.bits), 3)
        self.assertIsNone(g.next_memory)

    def test_header_points_to_open_gate_input_before_the_clock_pin(self):
        self.begin(18)
        g = self.g
        for start, end in (("PWR", "+"), ("N+", "+"), ("N-", "-")):
            for pin in (start, end):
                self.use(board.point(g.pins[pin]))
        self.key(pg.K_RETURN)
        self.assertEqual((g.circuit.floating_input, g.missing_data), ("N1", "D0"))
        self.assertEqual(g.repair_socket, g.pins["N1"])

        def header():
            with (
                patch.object(g.c, "text", wraps=g.c.text) as ordinary,
                patch.object(board_text, "show", wraps=board_text.show) as fitted,
            ):
                self.frame(.03)
            return (
                [call.args[0] for call in ordinary.call_args_list if call.args[1:3] == (955, 559)]
                + [call.args[2] for call in fitted.call_args_list if tuple(call.args[1]) == (955, 557, 296, 23)]
            )

        self.assertEqual(header(), ["No signal at N1. Wire this input."])
        for pin in ("A", "N1"):
            self.use(board.point(g.pins[pin]))
        self.assertEqual((g.circuit.floating_input, g.missing_data), ("D0", "D0"))
        self.assertEqual(header(), ["Tick paused. No signal at D0."])
        before = g.bits.copy()
        self.key(pg.K_t)
        self.assertEqual(g.bits, before)
        self.assertIsNotNone(g.blocked_tick_at)

    def test_unpowered_gate_is_not_mistaken_for_an_unwired_pin(self):
        self.begin(44)
        g = self.g
        for wire in build(g.pins, BUILDS[44] + ", - X-", alternate=True, power_gates=False):
            for h in wire:
                self.use(board.point(h))
        self.assertEqual(g.circuit.nodes["D0"], g.circuit.nodes["X"])
        self.assertNotEqual(g.circuit.nodes["X+"], g.circuit.nodes["+"])
        self.inspect("D1")
        self.assertIn("No D0 signal", self.captions())
        self.assertIsNone(g.next_memory)

    def test_short_pauses_the_wave_without_faking_a_new_value(self):
        self.begin(43, True)
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.assertEqual(g.bits["Q0"], 1)
        for pin in ("+", "-"):
            self.use(board.point(g.pins[pin]))
        self.assertTrue(g.circuit.short)
        self.inspect()
        with patch.object(memory_readout, "moving_bit") as pulse:
            self.key(pg.K_t)
            text = self.captions()
        pulse.assert_not_called()
        self.assertIn("Short", text)
        self.assertIn("Paused", text)
        self.assertIn("D0=?", text)
        self.assertIn("Q0=1", text)

    def test_missed_tick_keeps_the_diagnosis(self):
        self.begin(41)
        g, w = self.g, self.ui
        for wire in build(g.pins, "Q0 N1, Q0 R2, R1 L, K -, + D0", alternate=True):
            for h in wire:
                self.use(board.point(h))
        self.inspect()
        self.key(pg.K_t)
        self.key(pg.K_t)
        self.assertIsNotNone(g.missed_tick)
        self.assertLess(w.diagram.bottom, 29)
        self.assertIn("Q0=1", self.captions())

    def test_two_bit_missed_tick_shows_the_sampled_input_even_over_the_other_chip(self):
        cases = (
            ("D0", "D1", "Q0 D1 L0 N1, Q1 L1", 2),
            ("D1", "D0", "Q0 L0, Q1 N1 L1 D1", 1),
        )
        for failed, hovered, feedback, stored in cases:
            with self.subTest(failed=failed):
                self.begin(49)
                g = self.g
                layout = f"{feedback}, N D0, K0 R1, R2 -, K1 U1, U2 -"
                for wire in build(g.pins, layout, alternate=True):
                    for contact in wire:
                        self.use(board.point(contact))
                part = self.inspect(hovered)
                self.key(pg.K_t)
                self.assertIsNone(g.missed_tick)
                self.key(pg.K_t)
                self.assertEqual(g.memory_value(g.bits), stored)
                self.assertEqual(g.missed_tick.first_difference(g.level.outputs), (failed, "0", "1"))
                self.assertIs(g.level.modules[g.inspected_gate], part)
                captions = self.captions()
                self.assertIn(f"{failed}=0", captions)
                self.assertIn(f"Q{failed[-1]}=0", captions)
                self.assertIn("Read", captions)
                self.assertFalse(any(text.startswith(hovered + "=") for text in captions))

    def test_h_traces_the_painted_failed_tick_and_then_offers_free_explain(self):
        for view in ("board", "guide", "tasks"):
            with self.subTest(view=view):
                if self.ui.panels:
                    self.key(pg.K_F2)
                self.begin(49)
                g = self.g
                plan = "Q0 L0, Q1 N1 L1 D1, N D0, K0 R1, R2 -, K1 U1, U2 -"
                for wire in build(g.pins, plan, alternate=True):
                    for contact in wire:
                        self.use(board.point(contact))
                if view == "guide":
                    self.key(pg.K_F2)
                self.key(pg.K_t)
                self.player.meter_key(pg.K_t)
                sample = g.missed_tick
                self.assertIsNotNone(sample)
                self.player.meter_key(pg.K_h)
                self.assertIs(g.missed_tick, sample)
                self.frame()
                if view == "board":
                    socket = hole(0, 29, 0)
                    position = self.ui.project(board.point(socket))
                    self.press(position)
                    self.release(position)
                    self.player.meter_key(pg.K_h)
                    self.assertEqual(g.start, socket)
                    self.assertIs(g.missed_tick, sample)
                    self.key(pg.K_ESCAPE)
                    self.key(pg.K_t)
                    sample = g.missed_tick
                    self.assertIsNotNone(sample)
                if view == "tasks":
                    self.player.meter_key(pg.K_F4)
                    self.player.meter_key(pg.K_h)
                    self.assertIs(g.missed_tick, sample)
                    self.frame()
                    self.assertTrue(self.ui.task_visible(g.trace_tick_button))
                self.key(pg.K_h, mod=pg.KMOD_CTRL)
                self.key(pg.K_h, repeat=True)
                self.assertIs(g.missed_tick, sample)
                self.key(pg.K_h, delay=.75)
                self.assertIsNone(self.ui.drawer)
                self.assertIsNone(g.missed_tick)
                self.assertIsNone(g.hint_visit)
                self.assertEqual((g.marked_case.inputs, g.marked_case.pin), ("01", "D1"))
                self.assertEqual((g.live.inputs, g.stage, g.hints), ("01", 0, 0))
                self.key(pg.K_h)
                self.assertIsNotNone(g.hint_visit)
                self.assertFalse(g.hint_visit.paid)
                self.assertEqual(g.hints, 0)
                self.key(pg.K_ESCAPE, delay=.75)

    def test_forecast_stays_clickable(self):
        self.begin(49, True)
        g, w = self.g, self.ui
        self.inspect()
        self.assertFalse(w.diagram.colliderect(ui.FORECAST))
        part, _ = w.forecast_target
        self.click(ui.FORECAST.center)
        self.assertEqual(g.view.framed, part)
