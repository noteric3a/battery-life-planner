"""Check both crossed Mooring repair harnesses through the real circuit and controls."""

import json
import unittest
from unittest.mock import patch

from battery_quest.common.wiring import hole, normalized_wire, strip
from battery_quest.island import mooring_harness
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_editor import MOVE_MARKED
from battery_quest.island.island_labs import ALL_LEVELS, MOORING_REPAIR
from battery_quest.island.island_route import STORY, next_stop
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


LEVEL = mooring_harness.STOP
NEXT = next_stop(LEVEL)


class MooringHarnessChecks(unittest.TestCase):
    def test_real_crossed_rows_follow_the_rope_and_only_one_lead_is_markable(self):
        lesson = ALL_LEVELS[LEVEL]
        pins = pin_holes(lesson, MOORING_REPAIR.slots)
        for source_index, source in enumerate(("A", "B")):
            with self.subTest(source=source), patch.object(mooring_harness, "choice", return_value=source):
                wires, tied = mooring_harness.starter(lesson)
                self.assertEqual(tied, source)
                circuit = Circuit(lesson, pins, wires)
                self.assertEqual(len(wires), 14)
                self.assertFalse(circuit.short or circuit.bare_leds)
                self.assertEqual(circuit.signal_source(circuit.nodes["N1"]), source)
                for row in circuit.rows:
                    warning = int(row.inputs != "11")
                    signal = int(row.inputs[source_index])
                    self.assertEqual((row.actual, row.target), (f"{warning}{1 - signal}", f"{warning}{1 - warning}"))
                    reading = mooring_harness.trace(circuit, row)
                    self.assertEqual((reading.warning, reading.ramp_input, reading.agrees),
                                     (warning, signal, warning == signal))
                    self.assertEqual(strip(reading.loose), strip(pins[source]))
                    self.assertEqual(set(map(strip, reading.wire)), {strip(pins[source]), strip(pins["N1"])})
                self.assertIsNone(mooring_harness.trace(circuit, None))


class MooringHarnessPlay(BoardWindowFixture):
    def check_wiring(self):
        self.key(pg.K_RETURN)
        self.frame(12)

    def finish_repaired_runner(self):
        g = self.g
        for stage, pattern in enumerate(("11", "10"), 1):
            for index, name in enumerate(("A", "B")):
                if g.bits[name] != int(pattern[index]):
                    self.key(pg.K_1 + index)
            self.check_wiring()
            self.assertEqual((g.mode, g.stage), ("play", stage))
            self.assertNotIn(LEVEL, g.best)
        self.check_wiring()
        self.assertEqual((g.mode, g.best[LEVEL]), ("win", 3))
        self.assertTrue(g.unlocked(NEXT))
        self.assertEqual(json.loads(g.path.read_text())[str(LEVEL)], 3)

    def open_crossed(self, source):
        g = self.g
        g.best.update({key: 3 if key else 0 for key in STORY[:STORY.index(LEVEL)]})
        g.visit(1, stop=LEVEL)
        self.frame()
        with patch.object(mooring_harness, "choice", return_value=source):
            self.player.click_stop(LEVEL)
        self.player.skip_intro()
        self.frame()
        self.assertEqual((g.mode, len(g.wires), g.live.inputs), ("play", 14, "10" if source == "A" else "01"))
        self.assertFalse(g.unlocked(NEXT))

    def test_live_tests_and_physical_repairs_for_both_crossed_ropes(self):
        for index, source in enumerate(("A", "B")):
            with self.subTest(source=source):
                if index:
                    self.setUp()
                g = self.g
                self.app.settings["reduced_motion"] = g.c.reduced_motion = bool(index)
                self.open_crossed(source)
                self.check_wiring()
                self.assertTrue(g.mooring_reading.agrees)
                self.assertEqual((g.live.actual, g.stage), ("10", 0))
                self.assertIsNone(g.wire_marker)
                self.assertNotIn(LEVEL, g.best)

                self.key(pg.K_1 + index)
                self.assertIsNone(g.mooring_reading)
                self.check_wiring()
                reading = g.mooring_reading
                self.assertFalse(reading.agrees)
                self.assertEqual((g.live.actual, g.stage, g.wire_marker, g.marked_end),
                                 ("11", 0, reading.wire, reading.loose))
                self.key(pg.K_1 + index)
                self.assertEqual(g.live.actual, "10")
                self.assertIsNone(g.mooring_reading)
                self.assertIsNone(g.wire_marker)
                self.key(pg.K_1 + index)

                for pin in ("P", "N1"):
                    self.use(board.point(g.pins[pin]))
                old_copy = normalized_wire(g.pins["P"], g.pins["N1"])
                self.assertIn(old_copy, g.wires)
                self.check_wiring()
                self.assertTrue(g.circuit.error)
                self.assertEqual((g.mode, g.stage), ("play", 0))
                self.assertNotIn(LEVEL, g.best)
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertNotIn(old_copy, g.wires)

                self.check_wiring()
                reading = g.mooring_reading
                self.assertFalse(reading.agrees)
                before = g.wires.copy()
                self.use(MOVE_MARKED[reading.wire.index(reading.loose)].center)
                fixed = next(h for h in reading.wire if h != reading.loose)
                self.assertEqual((g.moving_wire, g.start), (reading.wire, fixed))
                self.assertEqual(strip(g.start), strip(g.pins["N1"]))
                self.assertEqual(g.wires, before)
                bits = g.bits.copy()
                self.key(pg.K_1 + index)
                self.assertEqual((g.bits, g.moving_wire, g.start), (bits, reading.wire, fixed))
                destination = g.pins["P"]
                if index:
                    _, page, column, row = destination
                    free = hole(page, column, 0 if row < 5 else 9)
                    self.assertNotIn(free, set(g.pins.values()) | {h for wire in g.wires for h in wire})
                    destination = free
                self.use(board.point(destination))
                self.assertIn(normalized_wire(fixed, destination), g.wires)
                self.assertNotIn(reading.wire, g.wires)
                self.assertEqual([row.actual for row in g.circuit.rows], ["10", "10", "10", "01"])
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual(g.wires, before)
                self.assertTrue(g.circuit.failed_cases)
                self.key(pg.K_y, mod=pg.KMOD_CTRL)
                self.assertFalse(g.circuit.error)
                self.finish_repaired_runner()

    def test_legacy_open_harness_resumes_without_reseeding_and_can_score(self):
        g = self.g
        earlier = {key: 3 if key else 0 for key in STORY[:STORY.index(LEVEL)]}
        g.path.write_text(json.dumps(earlier))
        g.best.update(earlier)
        g.begin(LEVEL)
        g.seed_mooring(crossed=False)
        self.frame()
        self.assertEqual((len(g.wires), g.live.actual), (13, "1?"))
        g.show_map()
        draft = g.drafts.boards[LEVEL]
        self.g = g = self.player.reopen_island()
        self.app = self.player.app
        self.app.attach_window()
        self.ui = self.app.workspace
        self.frame()
        self.player.click_stop(LEVEL)
        self.frame()
        self.assertEqual((g.mode, len(g.wires), g.live.actual), ("play", 13, "1?"))
        self.assertEqual(g.drafts.boards[LEVEL], draft)
        self.check_wiring()
        self.assertIsNone(g.mooring_reading)
        self.assertIn("separate", g.indication[2])
        self.key(pg.K_ESCAPE)
        for pin in ("P", "N1"):
            self.use(board.point(g.pins[pin]))
        self.assertFalse(g.circuit.error)
        self.finish_repaired_runner()
