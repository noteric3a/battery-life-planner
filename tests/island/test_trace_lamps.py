"""The guide's lamps distinguish a signal in flight from a real zero."""

from unittest.mock import patch

from battery_quest.island import island_check as check
from battery_quest.island.island_binary import CARGO_COUNT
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
                self.assertEqual(self.read(self.g.flow.stages), ["OFF", status])
                self.g.stop_check()
                self.frame()
                self.key(pg.K_F2)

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
