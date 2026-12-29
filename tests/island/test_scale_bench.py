import unittest

from battery_quest.common.wiring import hole, normalized_wire
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.scale_bench import BACK, CARGO, CHOOSE, CLEAR, PRIMARY, REPLACEMENTS
from battery_quest.island.scale_circuit import BALANCE_BRIDGE, LINKS, ScaleCircuit, ScaleReadings
from tests.island.test_board_workspace import BoardWindowFixture, pg
from tests.island.test_island import build


class ScaleCircuitChecks(unittest.TestCase):
    def test_all_accepted_bridges_respond_to_cargo_and_keep_the_spare_open(self):
        lesson = ALL_LEVELS[BALANCE_BRIDGE]
        pins = pin_holes(lesson, range(len(lesson.modules)))
        # Deliberately power the hole previously used as the prototype's spare.
        occupied = normalized_wire(pins["+"], hole(0, 29, 4))
        gap = 5 * 10000 / (1000 + 10000) - 2.5
        source_resistance = 1000 * 10000 / (1000 + 10000) + 5000
        bridged = gap * 330 / (source_resistance + 330)
        for groups in lesson.networks:
            wires = (*build(pins, ", ".join(" ".join(group) for group in groups), True), occupied)
            source = Circuit(lesson, pins, wires)
            self.assertFalse(source.error)
            scale = ScaleCircuit(source)
            for link, difference in zip(LINKS, (bridged, 0, gap), strict=True):
                with self.subTest(groups=groups, link=link):
                    reading = ScaleReadings(scale, link)
                    self.assertAlmostEqual(reading.value(False, 0, 1), 0)
                    self.assertAlmostEqual(reading.value(True, 0, 1), difference)
                    self.assertAlmostEqual(reading.value(True, 1, 0), -difference)
                    self.assertIsNone(reading.value(True, 3, 0))
                    self.assertEqual(reading.passes, link == LINKS[0])
            self.assertEqual(source.wires, wires)

    def test_two_ground_readings_and_reversed_probes_measure_the_same_difference(self):
        lesson = ALL_LEVELS[BALANCE_BRIDGE]
        pins = pin_holes(lesson, range(len(lesson.modules)))
        groups = lesson.networks[0]
        source = Circuit(lesson, pins, build(pins, ", ".join(" ".join(group) for group in groups)))
        reading = ScaleReadings(ScaleCircuit(source), LINKS[0])
        reading.loaded = True
        for tips in ([None, 1], [1, 1], [3, 0]):
            reading.tips[:] = tips
            self.assertFalse(reading.log())
        self.assertIsNone(reading.difference(True))
        reading.tips[:] = [2, 1]
        self.assertTrue(reading.log())
        self.assertIsNone(reading.difference(True))
        reading.tips[:] = [0, 2]
        self.assertTrue(reading.log())
        ground_difference = reading.difference(True)
        reading.tips[:] = [1, 0]
        self.assertLess(reading.reading, 0)
        self.assertTrue(reading.log())
        self.assertAlmostEqual(reading.difference(True), ground_difference)


class ScaleBenchChecks(BoardWindowFixture):
    def win_bridge(self):
        self.begin(BALANCE_BRIDGE, wired=True)
        self.key(pg.K_RETURN, 1)
        self.player.wait_for_check()
        self.key(pg.K_v)
        self.assertEqual(self.g.measured, 1)
        self.key(pg.K_RETURN, 1)
        self.player.wait_for_check()
        self.frame(4)
        self.assertEqual((self.g.mode, self.g.best[BALANCE_BRIDGE]), ("win", 3))

    def original(self):
        g = self.g
        return g.snapshot(), g.best.copy(), g.path.read_bytes(), g.drafts.path.read_bytes()

    def test_both_work_orders_require_cargo_evidence_and_keep_the_board(self):
        self.win_bridge()
        before = self.original()
        self.key(pg.K_b, .7)
        g = self.g
        self.assertEqual(g.mode, "scale_bench")
        stage = g.scale_bench
        self.key(pg.K_7)
        self.assertEqual(stage.phase, "measure")
        self.click(stage.post_rect(3).center)
        self.click(stage.post_rect(0).center)
        self.click(PRIMARY.center)
        self.assertIn("OPEN", stage.feedback)
        self.assertFalse(stage.bench.logged)

        for order in range(2):
            reference = stage.scale.reference_dock ^ order
            faulty = 1 - reference
            for dock in range(2):
                self.key(pg.K_1 + dock)
                self.click(CLEAR.center)
                self.click(stage.post_rect(0).center)
                self.click(stage.post_rect(1).center)
                self.key(pg.K_RETURN)
                self.assertAlmostEqual(stage.bench.difference(False), 0)
            self.click(CHOOSE[faulty].center)
            self.assertEqual(stage.phase, "measure")
            self.assertIn("tell the scales apart", stage.feedback)

            for dock in range(2):
                self.key(pg.K_1 + dock)
                self.click(CARGO.center)
                self.click(CLEAR.center)
                if order:
                    # Both taps can be measured relative to ground instead.
                    for tap in (1, 0):
                        self.click(stage.post_rect(2).center)
                        self.click(stage.post_rect(tap).center)
                        self.click(PRIMARY.center)
                else:
                    for post in (1, 0):
                        while stage.focus != post:
                            self.key(pg.K_RIGHT)
                        self.key(pg.K_SPACE)
                    self.key(pg.K_RETURN)
                self.assertIsNotNone(stage.bench.difference(True))

            self.key(pg.K_7 + reference)
            self.assertEqual(stage.phase, "measure")
            self.assertIn("meets the cargo target", stage.feedback)
            self.key(pg.K_7 + faulty)
            self.assertEqual(stage.phase, "repair")
            self.assertIsNone(stage.replacement)
            self.click(REPLACEMENTS[2 - order].center)
            self.key(pg.K_RETURN)
            self.assertEqual(stage.phase, "repair")
            failed = stage.receipt
            self.assertAlmostEqual(failed[0], 0)
            self.key(pg.K_e)
            self.assertEqual(stage.receipt, failed)
            self.click(REPLACEMENTS[0].center)
            self.assertIsNone(stage.receipt)
            self.click(PRIMARY.center)
            self.assertEqual(stage.phase, "passed")
            self.assertAlmostEqual(stage.receipt[0], 0)
            self.assertAlmostEqual(abs(stage.receipt[1]), .11, places=2)
            self.key(pg.K_RETURN, .7)

        self.assertEqual(g.mode, "win")
        self.assertEqual(self.original(), before)

    def test_optional_bench_can_be_left_or_skipped_with_the_same_next_level(self):
        self.app.canvas.reduced_motion = True
        self.win_bridge()
        before = self.original()
        self.key(pg.K_b, repeat=True)
        self.assertEqual(self.g.mode, "win")
        button = next(b for b in self.g.victory.buttons() if "scale bench" in b.label)
        self.click(button.rect.center)
        self.assertEqual(self.g.mode, "scale_bench")
        self.click(BACK.center)
        self.assertEqual(self.g.mode, "win")
        self.assertEqual(self.original(), before)
        self.key(pg.K_b)
        self.assertEqual((self.g.mode, self.g.scale_bench.job), ("scale_bench", 0))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_RETURN, .7)
        self.assertEqual(self.g.number, BALANCE_BRIDGE + 1)
