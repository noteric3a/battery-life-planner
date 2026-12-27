"""The guide's lamps distinguish a signal in flight from a real zero."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.island import board_pages
from battery_quest.island import island_check as check
from battery_quest.island.island_binary import CARGO_COUNT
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
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.page, g.snapshot()), before)
