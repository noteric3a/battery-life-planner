"""Practice active-low enable at the exact fault selected by Check."""

import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.wiring import LOWER_MINUS, TOP_MINUS, hole, normalized_wire, strip
from battery_quest.island import enable_hint, island_board as board, island_table, power_hint
from battery_quest.island.gate_display import gate_values
from battery_quest.island.island_editor import WIRE_ENDS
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
        self.assertIsNone(visit.part_map)
        self.assertEqual(strip(visit.target), strip(g.pins["N-"]))
        self.assertIn(visit.target, g.circuit.fault_wire)
        self.assertEqual(g.wire_marker, g.circuit.fault_wire)
        self.assertIsNotNone(g.rail_move)
        self.assertIn("Separate N- from red +", g.message)
        self.assertIn("Separate N- from red +", g.indication[2])
        self.assertNotIn("blue −", g.message + g.indication[2])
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
        wire = g.wire_marker
        for end in (next(h for h in wire if h != visit.target), visit.target):
            play.player.click(WIRE_ENDS[wire.index(end)].center)
            self.assertEqual(g.marked_end, end)
            self.assertIn("Separate N- from red +", g.indication[2])
            self.assertNotIn("then click", g.indication[2])

    def test_zoom_compares_direct_enable_with_the_live_switch_position(self):
        for lead, live in (("+ N-", 1), ("A N-", 0)):
            with self.subTest(lead=lead):
                self.start()
                play, g = self.play, self.game
                play.connect(lead)
                visit, practice, baseline = self.lesson()
                self.assertEqual((visit.target, practice.en), (g.pins["N-"], 1))
                self.assertEqual(g.live.levels["N-"], live)
                play.frame(.8)
                play.key(pg.K_RETURN)
                play.frame()
                play.key(pg.K_1)  # Only the example enables the NOT.
                play.key(pg.K_RETURN)
                play.frame()
                play.key(pg.K_z)
                play.frame()
                self.assertEqual(visit.zoomed, live == 1)
                if live:
                    self.assertEqual(visit.part_map.pins, ("N1", "N+", "N", "N-"))
                    self.assertEqual(visit.part_map.readings, {"N1": 0, "N+": 1, "N": None, "N-": 1})
                play.key(pg.K_ESCAPE)
                play.frame(.8)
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
        self.assertIsNone(visit.part_map)  # The real enabled gate is not the failed test row.
        play.key(pg.K_ESCAPE)
        play.frame(.73)
        self.assertEqual(play.state(), baseline)
        self.assertEqual(gate_values(g, gate), ((0, 1), (True, True)))

    def test_move_existing_enable_wire_keeps_the_score_and_cancels_cleanly(self):
        for reverse in (False, True):
            with self.subTest(reverse=reverse):
                self.start(steady=reverse)
                play, g = self.play, self.game
                pin = g.pins["N-"]
                end = hole(0, pin[2], 0) if reverse else pin
                landed = hole(0, 3, 8) if reverse else hole(0, 29, 0)
                first, second = (landed, end) if reverse else (end, landed)
                for h in first, second:
                    play.player.click(board.point(h))
                wire = normalized_wire(first, second)
                self.assertEqual(wire.index(landed), 0 if reverse else 1)

                play.player.check_circuit()
                play.frame()
                lead = g.checked_repair_lead
                self.assertEqual((lead.hole, lead.fixed, lead.wire), (end, landed, wire))
                self.assertIsNone(g.repair_socket)
                baseline = g.snapshot(), g.past[:], g.stage, g.hints
                for lift, cancel in ((end, True), (landed, True), (landed, False)):
                    if reverse:
                        play.key(pg.K_s)
                    else:
                        play.click(g.case_wire_button.center)
                    self.assertEqual(g.selected, wire)
                    play.frame()
                    if reverse:
                        play.key((pg.K_LEFT, pg.K_RIGHT)[wire.index(lift)])
                    else:
                        play.click(WIRE_ENDS[wire.index(lift)].center)
                    self.assertEqual((g.moving_wire, g.moving_end), (wire, lift))
                    self.assertIsNone(g.move_destination)
                    self.assertEqual((g.snapshot(), g.past, g.stage, g.hints), baseline)
                    if cancel:
                        play.key(pg.K_ESCAPE)
                        play.frame()
                        self.assertEqual(g.checked_repair_lead, lead)
                        self.assertIn("Follow the marked N-", g.indication[2])

                play.player.click(board.point(hole(0, 12, TOP_MINUS)))
                self.assertNotIn(wire, g.wires)
                self.assertEqual(len(g.wires), len(baseline[0][0]))
                self.assertTrue(g.is_lit("L"))
                for _ in range(2):
                    play.key(pg.K_1)
                    play.player.check_circuit()
                play.player.check_circuit()
                self.assertEqual((g.mode, g.best[7]), ("win", 3))

    def test_open_enable_with_two_leads_keeps_the_trace_without_guessing_an_end(self):
        self.start()
        play, g = self.play, self.game
        for h in (hole(0, 29, 0), hole(0, 3, 8)):
            for contact in (g.pins["N-"], h):
                play.player.click(board.point(contact))
        play.player.check_circuit()
        self.assertIn("Follow the marked N-", g.indication[2])
        self.assertIsNone(g.repair_socket)
        self.assertIsNone(g.checked_repair_lead)

    def test_enable_on_an_isolated_rail_keeps_the_rail_repair(self):
        self.start()
        play, g = self.play, self.game
        landed = hole(0, 8, LOWER_MINUS)
        for h in (g.pins["N-"], landed):
            play.player.click(board.point(h))
        play.player.check_circuit()
        self.assertEqual(g.circuit.missing_feed, "-")
        self.assertEqual(strip(g.repair_socket), strip(landed))
        self.assertIsNone(g.checked_repair_lead)

    def test_check_diagnoses_open_enable_without_giving_the_rail(self):
        self.start(steady=True)
        play, g = self.play, self.game
        play.player.check_circuit()
        self.assertIn("No signal at N- (EN)", g.circuit.error)
        self.assertNotIn("B1 top −", g.circuit.error)
        self.assertIn("No signal at N- (EN)", g.message)
        self.assertIn("Start a wire at N-", g.indication[2])
        self.assertNotIn("0 V", g.indication[2])
        self.assertEqual(g.repair_socket, g.pins["N-"])
        with patch.object(g.c, "text", wraps=g.c.text) as text:
            play.frame()
        shelf = [call.args[0] for call in text.call_args_list if call.args[1:3] == (955, 559)]
        self.assertTrue(any("No signal at N- (EN)" in line for line in shelf))
        self.assertFalse(any("Wire N- (EN) to" in line for line in shelf))
        before = play.state()
        play.key(pg.K_h)
        self.assertIsInstance(g.hint_visit.illustration, enable_hint.EnablePractice)
        self.assertEqual(g.hint_visit.target, g.repair_socket)
        self.assertIn("No wire reaches N- (EN)", g.hint_visit.lines[0])
        self.assertIn("start a wire at N-", g.hint_visit.lines[2])
        self.assertNotIn("0 V", g.hint_visit.lines[2])
        self.assertEqual(play.state(), before)

    def test_open_enable_with_a_jumper_keeps_the_trace_directions(self):
        self.start()
        play, g = self.play, self.game
        landed = hole(0, 29, 0)
        for h in (g.pins["N-"], landed):
            play.player.click(board.point(h))
        self.assertEqual(g.circuit.probe(landed), ["N-"])
        self.assertEqual(g.circuit.pin_counts[g.circuit.nodes["N-"]], 1)
        visit, practice, baseline = self.lesson()
        self.assertIsNone(practice.en)
        self.assertIn("No signal at N- (EN)", g.message)
        self.assertIn("Follow the marked N-", g.indication[2])
        self.assertIn("has no signal at the marked connection", visit.lines[0])
        self.assertIn("follow N- from the marker", visit.lines[2])
        play.key(pg.K_ESCAPE)
        play.frame(.73)
        self.assertEqual(play.state(), baseline)
        self.assertIsNone(g.repair_socket)
        self.assertEqual(g.checked_repair_lead.fixed, landed)

    def test_unchecked_shelf_and_table_report_the_problem_without_naming_a_rail(self):
        self.start()
        play, g = self.play, self.game
        with patch.object(g.c, "text", wraps=g.c.text) as text:
            play.frame()
        shelf = [call.args[0] for call in text.call_args_list if call.args[1:3] == (955, 559)]
        self.assertIn("No signal at N- (EN). Output unknown.", shelf)
        play.click(island_table.TABLE_BUTTON.center)
        self.assertEqual(g.mode, "table")
        with patch.object(island_table, "wrap", wraps=island_table.wrap) as words:
            play.frame()
        note = words.call_args.args[1]
        self.assertIn("No signal at N- (EN)", note)
        self.assertNotIn("top −", note)
        self.assertNotIn("Follow the marked", note)
        play.key(pg.K_ESCAPE)
        play.frame()
        play.connect("N- -", alternate=True)
        self.assertIsNone(g.enable_clue)

    def test_missing_power_precedes_enable_and_missing_data_keeps_its_own_coaching(self):
        play, g = self.play, self.game
        self.start()
        self.remove_feed("N+")
        visit, _ = play.open_visit()
        self.assertEqual(visit.target, g.pins["N+"])
        self.assertIsInstance(visit.illustration, power_hint.PowerPractice)
        self.assertEqual(visit.illustration.links, [False, False])
        play.key(pg.K_ESCAPE)
        play.frame(.73)

        play.start(7, "N L, K R1, R2 -")
        play.remove_supply("N-")
        visit, _ = play.open_visit()
        self.assertEqual(visit.target, g.pins["N-"])
        self.assertIsNone(visit.illustration)
        self.assertIn("No signal at N- (EN)", g.message)
        self.assertNotIn("top −", g.message)
        self.assertIn("No wire reaches N- (EN)", visit.lines[0])
        self.assertIn("Start a wire at N-", visit.lines[2])
        play.key(pg.K_ESCAPE)
        play.frame(.73)
        play.connect("+ N-", alternate=True)
        visit, _ = play.open_visit()
        self.assertIsNone(visit.illustration)
        self.assertIn("Separate N- from red +", g.message)
        self.assertNotIn("blue −", g.message)
        play.key(pg.K_ESCAPE)
        play.frame(.73)
        for pin in ("A", "N1"):
            play.player.click(board.point(g.pins[pin]))
        self.assertFalse(g.circuit.short)
        _, practice, _ = self.lesson()
        self.assertEqual((practice.en, practice.data), (1, 0))
