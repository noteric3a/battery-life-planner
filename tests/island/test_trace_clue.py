"""First show the failed test. Reveal the repair only after choosing a wire."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.island import island_table
from battery_quest.island.island_route import STORY
from tests.island.test_board_workspace import BUILDS, BoardWindowFixture, board, build, pg


class FirstClue(BoardWindowFixture):
    def read_screen(self):
        """Include the footer behind the test table and the projected board header."""
        c = self.g.c
        with (patch.object(c, "text", wraps=c.text) as drawn,
              patch.object(board_text, "show", wraps=board_text.show) as fitted,
              patch.object(island_table, "wrap", wraps=island_table.wrap) as wrapped):
            self.frame(.65)
        words = [call.args[0] for call in drawn.call_args_list]
        words += [call.args[2] for call in fitted.call_args_list]
        words += [call.args[1] for call in wrapped.call_args_list]
        return " ".join(" ".join(map(str, words)).split())

    def wire(self, n, plan):
        self.begin(n)
        for wire in build(self.g.pins, plan, alternate=True):
            for h in wire:
                self.use(board.point(h), delay=.09)
            self.assertIn(wire, self.g.wires)

    def test_board_testbench_and_resume_keep_the_diagnosis_until_the_player_selects_a_wire(self):
        g = self.g
        g.best = {i: 3 for i in STORY[:STORY.index(30)]}
        self.wire(30, BUILDS[30].replace("C P2", "B P2"))
        self.key(pg.K_RETURN, .85)
        if g.mode == "flow":
            self.key(pg.K_SPACE, .85)
        case = g.marked_case
        self.assertEqual((case.inputs, g.live.inputs), ("001", "000"))
        self.assertIn("Move its B end to C", case.advice)
        self.assertIn("P2 read 0", case.clue)
        before = g.snapshot(), g.bits.copy(), g.hints, g.past[:]
        for docked in (False, True):
            if docked:
                self.key(pg.K_F2, .85)
            self.assertEqual(self.ui.panels, docked)
            visible = self.read_screen()
            self.assertIn("Live row passes", visible)
            self.assertIn(case.clue, visible)
            self.assertNotIn("Move its B end", visible)
        self.use(island_table.TABLE_BUTTON.center)
        self.assertEqual(g.mode, "table")
        for point in ((67, 65), island_table.table_layout(8)[2][1].center):
            self.move(point)
            self.assertNotIn("Move its B end", self.read_screen())
        self.key(pg.K_ESCAPE, .85)
        self.use(g.case_wire_button.center)
        self.assertIn("Move its B end to C", self.read_screen())
        self.key(pg.K_ESCAPE, .85)
        self.assertNotIn("Move its B end", self.read_screen())
        self.assertEqual(before, (g.snapshot(), g.bits, g.hints, g.past))
        self.use((67, 36), delay=.85)
        self.key(pg.K_RETURN, .85)
        self.assertEqual(g.entry.verb, "Resume")
        self.assertEqual(g.entry.goal, case.clue)
        self.assertIn("L was 0, needs 1", g.entry.held)

    def test_saved_inputs_in_a_test_are_not_the_live_bits_after_tick(self):
        g = self.g
        self.wire(49, "Q0 D0 L0, Q1 N1 L1, N D1, K0 R1, R2 -, K1 U1, U2 -")
        self.key(pg.K_F2)
        self.use(board.point(g.pins["-"]))
        self.use(island_table.TABLE_BUTTON.center)
        self.move(island_table.table_layout(4)[2][0].center)
        self.assertNotIn("Switch the wires", self.read_screen())
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_t, .85)
        self.assertEqual((g.missed_tick.inputs, g.live.inputs), ("00", "10"))
        case = g.circuit.failed_cases["00"]
        self.assertIn("Switch the wires", case.advice)
        self.assertEqual((g.missed_tick.levels["D1"], g.live.levels["D1"]), (1, 0))
        self.use(island_table.TABLE_BUTTON.center)
        self.move((67, 65))
        captions = self.read_screen()
        self.assertIn("D1 read 1", captions)
        self.assertNotIn("Switch the wires", captions)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.indication[0], board.point(g.pins["D1"]))
        self.assertNotIn("Switch the wires", self.read_screen())
