"""Practice active-low enable at the exact fault selected by Check."""

import unittest

import pygame as pg

from battery_quest.common.wiring import strip
from battery_quest.island import enable_hint, island_board as board
from battery_quest.island.gate_display import gate_values
from battery_quest.island.island_pulse import along, arc_lengths
from tests.island import test_open_hint as open_play


class EnableHintPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        open_play.OpenHintPlay.setUpClass()
        cls.addClassCleanup(open_play.OpenHintPlay.doClassCleanups)

    def setUp(self):
        self.play = open_play.OpenHintPlay()
        self.addCleanup(self.play.doCleanups)
        self.play.setUp()
        self.game = self.play.game

    def start(self, *, steady=False):
        gate = self.play.start(7, "A N1, N L, K R1, R2 -", steady=steady, alternate=True)
        self.remove_feed("N-")
        return gate

    def remove_feed(self, pin):
        g = self.game
        rail = strip(g.pins[pin])
        wire = next(w for w in g.wires if any(strip(end) == rail for end in w))
        path = board.paths(g)[wire]
        lengths = arc_lengths(path)
        for distance in range(8, int(lengths[-1]) - 8, 3):
            _, spot = along(path, lengths, distance)
            if board.target_at(g, spot) == (None, wire):
                self.play.player.click(spot, button=3)
                break
        self.assertNotIn(wire, g.wires)

    def lesson(self):
        visit, baseline = self.play.open_visit()
        self.assertIsInstance(visit.illustration, enable_hint.EnablePractice)
        self.assertEqual(visit.target, self.game.circuit.fault_hole)
        return visit, visit.illustration, baseline

    def test_open_enable_compares_driven_and_disconnected_outputs_then_repairs(self):
        gate = self.start()
        play, g = self.play, self.game
        self.assertEqual(gate_values(g, gate), ((0, None), (True, False)))
        visit, practice, baseline = self.lesson()
        self.assertEqual((visit.target, practice.en, practice.data), (g.pins["N-"], None, 0))
        play.frame(.8)
        play.key(pg.K_RETURN)
        play.key(pg.K_KP1)
        play.click(enable_hint.SOURCES[1].center)
        self.assertIsNone(practice.en)

        play.frame(.01)
        play.click(enable_hint.SOURCES[0].center)
        self.assertEqual((practice.en, practice.output, visit.reaction.mark), (0, 1, "bulb"))
        play.key(pg.K_KP3)
        self.assertEqual((practice.data, practice.output), (1, 0))
        self.assertIn("0 V", visit.reaction.line)
        play.key(pg.K_KP2)
        self.assertEqual((practice.en, practice.output, visit.reaction.mark), (1, None, "!"))
        self.assertIn("disconnected", visit.reaction.line)
        play.key(pg.K_1, mod=pg.KMOD_CTRL)
        play.key(pg.K_3, repeat=True)
        self.assertEqual((practice.en, practice.data), (1, 1))

        play.frame()
        play.key(pg.K_RETURN)
        play.frame()
        self.assertIsNone(visit.reaction)
        play.key(pg.K_ESCAPE)
        play.key(pg.K_z, mod=pg.KMOD_CTRL)
        play.frame(.73)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(play.state(), baseline)
        self.assertEqual(gate_values(g, gate), ((0, None), (True, False)))
        play.connect("N- -", alternate=True)
        self.assertEqual(gate_values(g, gate), ((0, 1), (True, True)))
        self.assertTrue(g.is_lit("L"))
        play.key(pg.K_ESCAPE)  # Release the newly selected jumper before toggling A.
        play.frame()
        play.key(pg.K_1)
        self.assertEqual(gate_values(g, gate), ((1, 0), (True, True)))
        self.assertFalse(g.is_lit("L"))
        play.player.check_circuit()
        self.assertFalse(g.circuit.error)
        self.assertEqual(g.stage, 1)
        play.frame()
        play.key(pg.K_1)
        play.player.check_circuit()
        self.assertEqual(g.stage, 2)
        play.player.check_circuit()
        self.assertEqual(g.mode, "win", (g.message, g.ready, len(g.wires), g.circuit.effective_par))
        self.assertEqual(g.best[7], 3)

    def test_high_enable_keeps_the_spare_jumper_marker_in_steady_motion(self):
        self.start(steady=True)
        play, g = self.play, self.game
        play.connect("+ N-", alternate=True)
        visit, practice, baseline = self.lesson()
        self.assertNotEqual(visit.target, g.pins["N-"])
        self.assertEqual(strip(visit.target), strip(g.pins["N-"]))
        self.assertIn(visit.target, g.circuit.fault_wire)
        self.assertEqual((practice.en, practice.output), (1, None))
        play.frame()
        play.player.click(visit.controls[2].center)
        play.frame(0)
        play.click(enable_hint.SOURCES[2].center)
        self.assertEqual((practice.data, practice.output), (1, None))
        play.key(pg.K_1)
        self.assertEqual((practice.en, practice.output), (0, 0))
        play.frame(.1)
        area = pg.Rect(109, 75, 1062, 489)
        first = pg.image.tobytes(g.c.screen.subsurface(area), "RGB")
        play.frame(.67)
        self.assertEqual(pg.image.tobytes(g.c.screen.subsurface(area), "RGB"), first)
        play.key(pg.K_ESCAPE)
        play.frame()
        self.assertEqual(play.state(), baseline)

    def test_check_can_mark_an_enable_branch_while_its_live_row_is_enabled(self):
        gate = self.start()
        play, g = self.play, self.game
        play.connect("A N-", alternate=True)
        self.assertEqual(gate_values(g, gate), ((0, 1), (True, True)))
        visit, practice, baseline = self.lesson()
        self.assertEqual(g.circuit.enable_fault, ("N-", "A"))
        self.assertIn(visit.target, g.circuit.fault_wire)
        self.assertEqual((practice.en, practice.data, practice.output), (1, 1, None))
        self.assertIn("in a test", visit.lines[0])
        self.assertIn("A=1", visit.lines[0])
        play.key(pg.K_ESCAPE)
        play.frame(.73)
        self.assertEqual(play.state(), baseline)
        self.assertEqual(gate_values(g, gate), ((0, 1), (True, True)))

    def test_missing_power_and_missing_data_keep_their_existing_coaching(self):
        play, g = self.play, self.game
        self.start()
        self.remove_feed("N+")
        visit, _ = play.open_visit()
        self.assertEqual(visit.target, g.pins["N+"])
        self.assertIsNone(visit.illustration)
        play.key(pg.K_ESCAPE)
        play.frame(.73)

        play.start(7, "N L, K R1, R2 -")
        play.remove_supply("N-")
        visit, _ = play.open_visit()
        self.assertEqual(visit.target, g.pins["N-"])
        self.assertIsNone(visit.illustration)
