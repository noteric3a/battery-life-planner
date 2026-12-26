"""Pair a measured zero and a missing LED reading, using the board under test."""

from types import SimpleNamespace
import unittest

from battery_quest.island import pair_hint
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_parts import ordered_lamps
from tests.island import test_lamp_hint as visit
from tests.island.test_island import LESSONS, BUILDS, build
from tests.island.test_lagoon_levels import ALTERNATES


pg = visit.pg


def circuit_for(number, plan, spare=False):
    level = LESSONS[number]
    pins = pin_holes(level, range(len(level.modules)))
    return Circuit(level, pins, build(pins, plan, alternate=spare))


def inspect(circuit, row):
    game = SimpleNamespace(circuit=circuit, live=row, marked_case=None, level=circuit.lesson)
    return pair_hint.pair_at(game, circuit.fault_hole)


class LampReadings(unittest.TestCase):
    def test_every_dual_indicator_uses_both_actual_columns_and_keeps_the_live_row_first(self):
        for n, level in enumerate(LESSONS):
            lamps = ordered_lamps(level)
            if len(lamps) != 2 or not level.table:
                continue
            for pin in ("R2", "U2"):
                with self.subTest(n=n, pin=pin):
                    c = circuit_for(n, BUILDS[n].replace(f", {pin} -", ""))
                    self.assertEqual(c.fault_hole, c.pins[pin])
                    for row in c.rows:
                        ex = inspect(c, row)
                        self.assertEqual(ex.pin, pin)
                        self.assertIs(ex.readings[0], row)
                        self.assertIn(ex.readings[1], c.rows)
                        for index, lamp in enumerate(lamps):
                            key = lamp.pins[0]
                            states = [r.actual[level.outputs.index(key)] for r in ex.readings]
                            self.assertEqual([pair[index] for pair in ex.values], states)
                            self.assertEqual(set(states), {"?"} if key == ex.open else {"0", "1"})
                        self.assertIn("return", ex.summary)
                        self.assertIn(ex.leg, ex.lines[-1])

    def test_same_resistor_pin_can_be_on_either_side_of_the_lamp(self):
        for spare in (False, True):
            signal = ALTERNATES[35].replace("N R1, R2 L0", "R1 L0")
            for plan, leg, direction in ((signal, "L0", "signal"),
                                         (BUILDS[35].replace(", R2 -", ""), "K0", "return")):
                c = circuit_for(35, plan, spare)
                ex = inspect(c, c.rows[0])
                self.assertEqual((ex.pin, ex.leg, ex.open, ex.other), ("R2", leg, "L0", "L1"))
                self.assertIn(direction, ex.lines[0])
                self.assertIn("R2", ex.lines[2])

    def test_never_imply_a_known_light_or_hide_a_different_diagnosis(self):
        for old, new in (("K0 R1", "K0 -"), ("K1 U1", "K1 K0"), ("N L0, K0 R1", "N K0, L0 R1"),
                         ("A L1 N1, N L0", "A N1"), ("N L0", "N L0, + -"),
                         ("N L0", "N L0, A K0"), ("A L1 N1, N L0", "A L0 N1, N L1")):
            c = circuit_for(35, BUILDS[35].replace(old, new))
            self.assertTrue(c.error or c.bare_leds)
            for row in c.rows or [None]:
                self.assertIsNone(inspect(c, row))


class PairVisit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        visit.LampHintPlay.setUpClass()
        cls.addClassCleanup(visit.LampHintPlay.doClassCleanups)

    def test_read_only_preview_survives_back_then_the_player_repairs_the_actual_board(self):
        for n, cut, pin, spare in ((35, ", N L0", "L0", False), (43, ", K0 R1", "K0", True)):
            with self.subTest(n=n):
                lab = visit.LampHintPlay()
                self.addCleanup(lab.doCleanups)
                lab.setUp()
                lab.start_level(n, BUILDS[n].replace(cut, ""), spare=spare, steady=spare)
                g = lab.game
                self.assertEqual(lab.check(), g.pins[pin])
                baseline = lab.state()
                original = g.drafts.path.read_bytes()
                lab.key(pg.K_h)
                lab.frame(.8)
                hint = g.hint_visit
                self.assertIsInstance(hint.illustration, pair_hint.PairReadings)
                self.assertEqual(hint.target, g.pins[pin])
                self.assertEqual(g.logic_check.summary, hint.illustration.summary)
                lab.key(pg.K_RETURN)
                lab.queued_click(pair_hint.ROWS[1].center)
                self.assertEqual(hint.illustration.selection, 0)
                lab.frame()
                lab.key(pg.K_2, repeat=True)
                lab.key(pg.K_2, mod=pg.KMOD_CTRL)
                self.assertEqual(hint.illustration.selection, 0)
                lab.queued_click(pair_hint.ROWS[1].center)
                self.assertEqual(hint.illustration.selection, 1)
                self.assertIn("lights up", hint.current_line)
                lab.key(pg.K_KP1)
                self.assertIn("reads 0", hint.current_line)
                lab.key(pg.K_RETURN)
                lab.frame()
                self.assertEqual(hint.page, 2)
                lab.key(pg.K_LEFT)
                lab.frame()
                self.assertEqual(hint.page, 1)
                lab.dismiss(baseline)
                self.assertEqual(g.drafts.path.read_bytes(), original)
                lab.repair(BUILDS[n], spare=spare)
                self.assertTrue(all(row.passed for row in g.circuit.rows))
                self.assertIsNone(g.logic_check)
