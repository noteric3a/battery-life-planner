"""The guide's lamps distinguish a signal in flight from a real zero."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.island import board_pages
from battery_quest.island import island_check as check
from battery_quest.island.island_binary import CARGO_COUNT
from battery_quest.island.island_parts import ordered_lamps
from battery_quest.island.trace_key import replay_key
from battery_quest.workbench import board_workspace as workspace
from tests.island.test_board_workspace import BoardWindowFixture, board, pg
from tests.island.test_island import BUILDS, build


class TraceLamps(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = False

    def read(self, phase):
        g = self.g
        g.time = g.flow_started + phase * g.flow_duration / g.flow.stages
        before = g.snapshot(), g.bits.copy(), g.stage, g.hints
        with patch.object(check, "center", wraps=check.center) as labels:
            self.app.draw()
        self.assertEqual(before, (g.snapshot(), g.bits, g.stage, g.hints))
        return [call.args[1] for call in labels.call_args_list if call.args[1] in
                ("ON", "OFF", "Tracing", "Unknown", "Unsafe")]

    def device_replay_labels(self, phase):
        g = self.g
        g.time = g.flow_started + phase * g.flow_duration / g.flow.stages
        with (patch.object(check, "center", wraps=check.center) as center,
              patch.object(board_text, "show", wraps=board_text.show) as fitted):
            self.app.draw()
        return {call.args[1] for call in center.call_args_list} | {
            call.args[2] for call in fitted.call_args_list
        }

    def test_recorder_replay_shows_the_checked_response_only_after_arrival(self):
        plan = BUILDS[30]
        for wires, motor, actual, outcome in (
            (plan, 0, "1", "Recording"),
            (plan, 1, "0", "Idle"),
            (plan.replace("P L", "C L"), 1, "1", "Interference"),
            (plan.replace("P L, ", ""), 0, "?", "Unknown"),
            (plan.replace("K R1, R2 -", "K -"), 0, "!", "Unsafe"),
        ):
            with self.subTest(outcome=outcome):
                self.begin(30)
                g = self.g
                for wire in build(g.pins, wires, alternate=bool(motor)):
                    for end in wire:
                        self.use(board.point(end))
                self.key(pg.K_F2)
                for pin, bit in (("A", motor), ("B", 0), ("C", 1)):
                    if g.bits[pin] != bit:
                        g.toggle(pin)
                self.assertEqual(g.live.actual, actual)
                before = g.snapshot(), g.live.inputs, g.stage, g.hints
                self.key(pg.K_RETURN, .02)
                self.assertEqual(g.mode, "flow")
                if actual == "1":
                    copy = self.device_replay_labels(g.flow.leds["L"] / 2)
                    self.assertIn("Tracing", copy)
                    self.assertIn("Follow the gold dot to the recorder.", copy)
                    self.assertNotIn(outcome, copy)
                self.assertIn(outcome, self.device_replay_labels(g.flow.stages))
                if actual == "!":
                    self.assertIn("A lamp has a path without a resistor.", self.device_replay_labels(g.flow.stages))
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.live.inputs, g.stage, g.hints), before)
                self.key(pg.K_F2)

    def test_receiver_replay_uses_actual_packet_result_with_reduced_motion(self):
        plan = BUILDS[10]
        for wires, actual, outcome in (
            (plan, "1", "Accept"),
            (plan.replace("C Y2", "- Y2"), "0", "Resend"),
            (plan.replace("C Y2, ", ""), "?", "Unknown"),
        ):
            with self.subTest(outcome=outcome):
                self.begin(10)
                g = self.g
                for wire in build(g.pins, wires):
                    for end in wire:
                        self.use(board.point(end))
                for pin in "ABC":
                    if g.bits[pin] == 0:
                        g.toggle(pin)
                self.assertEqual((g.live.inputs, g.live.target, g.live.actual), ("111", "1", actual))
                before = g.snapshot(), g.live.inputs, g.stage, g.hints
                self.app.settings["reduced_motion"] = g.c.reduced_motion = True
                self.click(workspace.PRIMARY.center, delay=.02)
                self.assertEqual(g.mode, "flow")
                copy = self.device_replay_labels(0)
                self.assertIn(outcome, copy)
                if actual == "0":
                    self.assertIn("The receiver input is low at 0 V.", copy)
                if actual == "?":
                    self.assertNotIn("Resend", copy)
                    self.assertIn("The receiver has no signal yet. Follow its path back one step.", copy)
                self.key(pg.K_3, .02)
                self.assertEqual(g.live.inputs, "111")
                self.click(workspace.QUICK.center)
                self.assertEqual((g.snapshot(), g.live.inputs, g.stage, g.hints), before)

    def test_both_single_crates_and_the_pair_use_the_displayed_output_order(self):
        self.begin(CARGO_COUNT, wired=True)
        self.key(pg.K_F2)
        for pin, expected in (("B", "L0"), ("A", "L1"), ("B", "L0")):
            with self.subTest(pin=pin, expected=expected):
                self.g.toggle(pin)
                self.g.check()
                self.assertEqual(self.g.mode, "flow")
                arrival = self.g.flow.leds[expected]
                self.assertGreater(arrival, 0)
                statuses = ["OFF", "OFF"]
                statuses[self.g.level.outputs.index(expected)] = "Tracing"
                early = self.read(arrival / 2)
                late = self.read(arrival + .04)
                self.g.stop_check()
                self.frame()
                self.assertEqual(early, statuses)
                statuses[self.g.level.outputs.index(expected)] = "ON"
                self.assertEqual(late, statuses)

    def test_open_and_unsafe_outputs_are_not_zeros(self):
        plan = BUILDS[CARGO_COUNT]
        for broken, status in ((plan.replace("X L0, ", ""), "Unknown"),
                               (plan.replace("K0 R1, R2 -", "K0 -"), "Unsafe")):
            with self.subTest(status=status):
                self.begin(CARGO_COUNT)
                for wire in build(self.g.pins, broken):
                    for end in wire:
                        self.use(board.point(end))
                    self.assertIn(wire, self.g.wires)
                self.key(pg.K_F2)
                self.g.toggle("B")
                self.g.check()
                self.assertEqual(self.g.mode, "flow")
                self.assertEqual(self.read(0), ["OFF", status])
                self.assertEqual(replay_key(self.g).title, status)
                self.assertEqual(self.read(self.g.flow.stages), ["OFF", status])
                self.g.stop_check()
                self.frame()
                self.key(pg.K_F2)
                self.key(pg.K_RETURN, delay=.02)
                rows, copy = self.read_wide(0)
                self.assertEqual(rows, [(None, "OFF"), (None, status)])
                self.assertTrue(any(message.startswith(f"{status} means") for message in copy))
                self.key(pg.K_ESCAPE)

    def test_waiting_is_distinct_from_both_lit_with_reduced_motion(self):
        self.begin(4, wired=True)
        self.key(pg.K_F2)
        g = self.g
        g.check()
        self.assertEqual(self.read(0), ["Tracing", "Tracing"])
        self.assertEqual(self.read(max(g.flow.leds.values()) + .01), ["ON", "ON"])
        g.stop_check()
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        g.check()
        self.assertEqual(self.read(0), ["ON", "ON"])
        before = pg.image.tobytes(g.c.screen.subsurface((950, 396, 300, 230)), "RGB")
        self.assertEqual(self.read(.23), ["ON", "ON"])
        self.assertEqual(pg.image.tobytes(g.c.screen.subsurface((950, 396, 300, 230)), "RGB"), before)

    def read_wide(self, phase):
        g = self.g
        self.assertFalse(self.ui.panels)
        self.assertEqual(g.mode, "flow")
        g.time = g.flow_started + phase * g.flow_duration / g.flow.stages
        with (patch.object(check, "trace_lamp_track", wraps=check.trace_lamp_track) as tracks,
              patch.object(workspace, "trace_lamp_strip", wraps=workspace.trace_lamp_strip) as cards,
              patch.object(board_text, "show", wraps=board_text.show) as copy):
            self.app.draw()
        for call in cards.call_args_list:
            rect = call.args[2]
            self.assertGreaterEqual(rect.top, workspace.LARGE.bottom)
            self.assertLessEqual(rect.right, workspace.PRIMARY.left)
        return ([call.args[2:4] for call in tracks.call_args_list if call.args[1].x < workspace.PRIMARY.left],
                [call.args[2] for call in copy.call_args_list])

    def test_wide_check_follows_one_crate_and_back_keeps_the_circuit(self):
        self.begin(CARGO_COUNT, wired=True)
        g = self.g
        self.key(pg.K_2)
        before = g.snapshot(), g.bits.copy(), g.stage, g.hints
        self.click(workspace.PRIMARY.center, delay=.01)
        arrival = g.flow.leds["L0"]
        for halfway in (.25, .75):
            rows, copy = self.read_wide(arrival * halfway)
            self.assertEqual([status for _, status in rows], ["OFF", "Tracing"])
            self.assertIsNone(rows[0][0])
            self.assertAlmostEqual(rows[1][0], halfway)
            self.assertFalse(any("One crate L0 ON" in s for s in copy))
        rows, copy = self.read_wide(g.flow.stages)
        self.assertEqual(rows, [(None, "OFF"), (1, "ON")])
        self.assertTrue(any("One crate L0 ON (Board 1)" in s for s in copy))
        self.click(workspace.QUICK.center)
        self.assertEqual((g.mode, self.ui.panels), ("play", False))
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), before)

    def test_wide_check_keeps_both_pages_and_the_steady_split_summary(self):
        g = self.g
        g.begin(4)
        self.frame()
        index = next(i for i, m in enumerate(g.level.modules) if m.pins[0] == "A1")
        self.click(workspace.PARTS.center)
        self.use(board.card(g, index).center)
        self.use(board.block(next(board.suggested_positions(g.level.modules[index], 0))).center)
        self.use(board_pages.ADD.center)
        self.click(workspace.QUICK.center)
        self.assertEqual((g.pins["A1"][1], g.pins["A2"][1]), (0, 1))
        for wire in build(g.pins, BUILDS[4]):
            for h in wire:
                if g.page != h[1]:
                    self.use((board_pages.NEXT if h[1] else board_pages.PREVIOUS).center)
                self.use(board.point(h))
            self.assertIn(wire, g.wires)
        before = g.page, g.snapshot()
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        self.key(pg.K_RETURN, delay=.02)
        self.assertEqual(set(g.flow.leds), {"A1", "A2"})
        rows, copy = self.read_wide(0)
        self.assertEqual(rows, [(1, "ON"), (1, "ON")])
        self.assertIn(g.flow_summary, copy)
        self.assertIn("(Board 1)", g.flow_summary)
        self.assertIn("(Board 2)", g.flow_summary)
        self.key(pg.K_p)
        self.key(pg.K_F2)
        labels = self.guide_labels()
        first, second = labels.index("Pin A1"), labels.index("Pin A2")
        self.assertEqual(labels[first + 1], "Board 1")
        self.assertEqual(labels[second + 1], "Board 2")
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.page, g.snapshot()), before)

    def guide_labels(self):
        self.assertEqual(self.g.c.replay_layout, "guide")
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            self.app.draw()
        return [call.args[2] for call in labels.call_args_list if 950 <= pg.Rect(call.args[1]).x]

    def partial_check(self, level, absent, plan, *, steady=False, high=()):
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        self.begin(level)
        for i, module in enumerate(g.level.modules):
            if module.pins[0] in absent:
                g.put_back(i)
        for wire in build(g.pins, plan):
            for end in wire:
                g.connect(end)
        for pin in high:
            g.toggle(pin)
        self.frame()
        self.key(pg.K_RETURN, .02)
        self.key(pg.K_p)
        self.assertTrue(g.flow_paused)
        return g

    def test_unplaced_buoy_has_no_board_number_or_false_off_reading(self):
        g = self.partial_check(4, {"A2"}, "+ R1, R2 A1, K1 -")
        before = g.snapshot(), g.stage, g.hints
        lamps = ordered_lamps(g.level)
        self.assertEqual(replay_key(g).title, "Missing")
        self.assertEqual(check.trace_lamp_state(g, lamps[0])[1], "Tracing")
        _, status, _, track = check.trace_lamp_state(g, lamps[1])
        self.assertEqual((status, track), ("Missing", None))
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            self.app.draw()
            tags = [call.args[2] for call in labels.call_args_list]
            self.assertIn("Pin A1  ·  Board 1", tags)
            self.assertIn("Pin A2  ·  In Parts", tags)
            self.key(pg.K_F2)
            self.assertIn("Look for Starboard buoy in Parts.", [call.args[2] for call in labels.call_args_list])
        guide = self.guide_labels()
        self.assertEqual(guide[guide.index("Pin A2") + 1], "In Parts")
        self.assertEqual(guide.count("Board 1"), 1)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.stage, g.hints), before)
        g.place_all()
        self.frame()
        self.key(pg.K_RETURN, .02)
        self.assertEqual(check.trace_lamp_state(g, lamps[1])[1], "OFF")

    def test_no_mounted_lamps_still_show_both_parts_when_a_resistor_conducts(self):
        g = self.partial_check(4, {"A1", "A2"}, "+ R1, R2 -", steady=True)
        with patch.object(workspace, "trace_lamp_strip", wraps=workspace.trace_lamp_strip) as cards:
            self.app.draw()
        self.assertEqual([call.args[1].pins[0] for call in cards.call_args_list], ["A1", "A2"])
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            self.key(pg.K_F2)
        self.assertIn("Look in Parts for both lights.", [call.args[2] for call in labels.call_args_list])
        self.key(pg.K_SPACE)
        self.assertTrue(g.installing)
        self.assertEqual(g.mode, "play")

    def test_missing_load_is_distinct_from_a_floating_input(self):
        g = self.partial_check(CARGO_COUNT, {"L1"}, "A X1 P1, B X2 P2, X L0, K0 R1, R2 -",
                               steady=True, high=("A", "B"))
        self.assertIn("?", g.live.actual)
        self.assertEqual(replay_key(g).title, "Missing")
        self.assertEqual([check.trace_lamp_state(g, lamp)[1] for lamp in ordered_lamps(g.level)],
                         ["Missing", "OFF"])

    def test_resistor_warning_takes_priority_over_a_second_missing_lamp(self):
        g = self.partial_check(4, {"A2"}, "+ A1, K1 -, + R1, R2 -", steady=True)
        self.assertEqual(replay_key(g).title, "Unsafe")
        self.assertEqual([check.trace_lamp_state(g, lamp)[1] for lamp in ordered_lamps(g.level)],
                         ["Unsafe", "Missing"])
        self.key(pg.K_F2)
        self.assertIn("Can current reach a light without a resistor?", self.guide_labels())

    def test_saved_bits_stay_in_q_order_when_lamps_are_crossed_and_inputs_change(self):
        # The player saved B, then flipped both switches. Only the lamps are swapped.
        crossed = "A D0, B D1, Q1 L0, K0 R1, R2 -, Q0 L1, K1 U1, U2 -"
        g = self.partial_check(43, set(), crossed, steady=True, high=("B",))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_t, .8)
        self.key(pg.K_1)
        self.key(pg.K_2)
        self.assertEqual(g.bits, {"A": 1, "B": 0, "Q1": 1, "Q0": 0})
        before = g.snapshot(), g.bits.copy(), g.stage, g.hints
        self.key(pg.K_RETURN, .02)
        self.key(pg.K_p)
        self.key(pg.K_F2)
        labels = self.guide_labels()
        start = labels.index("Saved")
        self.assertEqual(labels[start + 1:start + 5], ["Q1", "1", "Q0", "0"])
        self.assertEqual(self.read(0), ["OFF", "ON"])
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), before)

    def test_flash_can_be_on_with_zero_saved_and_does_not_reveal_the_next_value(self):
        self.partial_check(46, set(), BUILDS[46], steady=True, high=("A",))
        self.key(pg.K_F2)
        labels = self.guide_labels()
        start = labels.index("Saved")
        self.assertEqual(labels[start + 1:start + 4], ["Q0", "0", "Will Q0 change on the next Tick?"])
        self.assertEqual(self.read(0), ["ON"])

    def test_open_memory_input_explains_the_fault_next_to_saved_bits(self):
        g = self.partial_check(43, set(), BUILDS[43].replace("B D1, ", ""), high=("A",))
        self.key(pg.K_F2)
        key = replay_key(g)
        self.assertEqual((key.title, key.message), ("Tick paused", "No signal at D1. Saved Q stays at 00."))
        labels = self.guide_labels()
        start = labels.index("Saved")
        self.assertEqual(labels[start + 1:start + 6],
                         ["Q1", "0", "Q0", "0", "Tick waits until each D input has a signal."])

    def test_single_light_uses_the_spare_width_without_increasing_board_overlap(self):
        self.begin(7, wired=True)
        self.key(pg.K_RETURN, .02)
        with (patch.object(workspace, "trace_lamp_strip", wraps=workspace.trace_lamp_strip) as cards,
              patch.object(board_text, "show", wraps=board_text.show) as labels):
            self.app.draw()
        rect = cards.call_args.args[2]
        self.assertGreaterEqual(rect.top, workspace.LARGE.bottom)
        self.assertEqual(rect.size, (905, 48))
        tags = {call.args[2]: pg.Rect(call.args[1]) for call in labels.call_args_list}
        self.assertTrue(rect.contains(tags["Pin L"]) and rect.contains(tags["Board 1"]))
        self.assertFalse(tags["Pin L"].colliderect(tags["Board 1"]))
