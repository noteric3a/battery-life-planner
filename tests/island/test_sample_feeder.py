"""Check the real feeder outcome in a correct and miswired level 21."""

from battery_quest.island import feeder_station, island_check
from battery_quest.island.island_parts import ordered_lamps
from tests.island.test_board_workspace import BUILDS, BoardWindowFixture, board, build, pg


class SampleFeeder(BoardWindowFixture):
    def build_feeder(self, plan, *, alternate=False):
        self.begin(feeder_station.STOP)
        for wire in build(self.g.pins, plan, alternate=alternate):
            for end in wire:
                self.use(board.point(end))

    def test_either_request_runs_but_full_tray_stops_both(self):
        plan = BUILDS[feeder_station.STOP].replace("P L, K R1, R2 -", "P R2, R1 L, K -")
        self.build_feeder(plan, alternate=True)
        g = self.g
        self.assertFalse(g.circuit.error)
        self.assertEqual([row.actual for row in g.circuit.rows], list("00101010"))
        self.key(pg.K_2)
        self.assertEqual(feeder_station.command(g.circuit, g.live), "1")
        self.key(pg.K_1)
        self.assertEqual(feeder_station.command(g.circuit, g.live), "1")
        self.key(pg.K_3)
        self.assertEqual(g.live.levels["C"], 1)
        self.assertEqual(feeder_station.command(g.circuit, g.live), "0")
        lamp, = ordered_lamps(g.level)
        self.assertEqual(island_check.trace_device_outcome(g, lamp, "OFF"), "Stopped")

    def test_bypassing_the_cutoff_runs_even_if_the_tray_is_full(self):
        plan = BUILDS[feeder_station.STOP].replace("P L", "O L")
        self.build_feeder(plan)
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_3)
        lamp, = ordered_lamps(g.level)
        self.assertEqual(g.live.levels["C"], 1)
        self.assertEqual(g.circuit.unused_output, "P")
        self.assertEqual(feeder_station.command(g.circuit, g.live), "1")
        self.assertEqual(island_check.trace_device_outcome(g, lamp, "Tracing"), "Tracing")
        self.assertEqual(island_check.trace_device_outcome(g, lamp, "ON"), "Running full")
        for pin in ("O", "L"):
            self.use(board.point(g.pins[pin]))
        self.key(pg.K_DELETE)
        self.assertEqual(feeder_station.command(g.circuit, g.live), "?")
        self.assertEqual(feeder_station.status("?", 1), "No signal")
