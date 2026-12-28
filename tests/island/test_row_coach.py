"""Compare two observations without changing the circuit or revealing a wire."""

from itertools import product
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from battery_quest.island import island_table as table, row_coach
from tests.island.test_board_workspace import BoardWindowFixture, board, pg
from tests.island.test_island import BUILDS, build
from tests.island.test_lagoon_levels import ALTERNATES


class PairChoice(TestCase):
    def test_every_mix_of_known_pass_and_fail_finds_one_switch(self):
        for results in product((False, True), repeat=8):
            rows = [SimpleNamespace(passed=passed, actual="0", target=int(i.bit_count() >= 2))
                    for i, passed in enumerate(results)]
            for live in range(8):
                pair = row_coach.comparison(rows, live)
                if all(results) or not any(results):
                    self.assertIsNone(pair)
                    continue
                missed, match, pin = pair
                self.assertFalse(results[missed])
                self.assertTrue(results[match])
                self.assertEqual(missed ^ match, {"A": 4, "B": 2, "C": 1}[pin])
                if not results[live] and any(results[live ^ m] for m in (4, 2, 1)):
                    self.assertEqual(missed, live)

    def test_unknown_or_unprotected_is_not_a_one_switch_comparison(self):
        for value in ("?", "!"):
            rows = [SimpleNamespace(actual="0") for _ in range(8)]
            rows[3].actual = value
            self.assertIsNone(row_coach.comparison(rows, 3))


class RowCoach(BoardWindowFixture):
    def enter(self, n, plan, steady):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
        self.begin(n)
        for wire in build(self.g.pins, plan, alternate=True):
            for end in wire:
                self.use(board.point(end))
            self.assertIn(wire, self.g.wires)
        self.key(pg.K_F2)
        self.use(table.TABLE_BUTTON.center)
        self.assertEqual(self.g.mode, "table")
        self.rows = table.table_layout(8)[2]

    def preview(self, i):
        self.move(self.rows[i].center)
        with (patch.object(row_coach, "wrap", wraps=row_coach.wrap) as bubble,
              patch.object(table, "wrap", wraps=table.wrap) as footer):
            self.frame(.03)
        self.assertEqual(self.g.mode, "table")
        line = bubble.call_args.args[1]
        self.assertFalse(any(rect.colliderect((0, 0, 230, 784))
                             for rect, _ in self.g.c.targets))
        return line, footer.call_args.args[1]

    def test_hover_and_keys_keep_both_markers_and_only_enter_sets_the_switches(self):
        g = self.g
        cases = ((37, ALTERNATES[37].replace("A T1", "C T1"), 1, 3, "B", "One vote"),
                 (14, BUILDS[14].replace("O L", "T L"), 4, 0, "A", "C picks A"))
        for n, plan, miss, match, pin, clue in cases:
            with self.subTest(level=n):
                self.enter(n, plan, steady=n == 14)
                before = g.snapshot(), g.bits.copy(), g.hints, g.stage, g.past.copy(), g.best.copy()
                self.assertEqual(row_coach.comparison(g.circuit.rows, 0), (miss, match, pin))
                line, note = self.preview(miss)
                self.assertIn(clue, line)
                self.assertIn(f"row {match:03b}", note)
                self.assertNotIn("bypassed", note)
                line, note = self.preview(match)
                self.assertIn(f"Only {pin}", line)
                self.assertIn("your lamp", note)
                self.key(pg.K_DOWN)
                self.assertEqual(g.test_focus, match + 1)
                self.assertEqual((g.snapshot(), g.bits, g.hints, g.stage, g.past, g.best), before)
                self.key(pg.K_UP)
                self.key(pg.K_RETURN)
                self.assertEqual((g.mode, g.live.inputs), ("table", f"{match:03b}"))
                self.key(pg.K_ESCAPE)
                self.key(pg.K_F2)

    def test_no_coaching_during_the_sweep_or_on_an_already_working_board(self):
        for plan in (BUILDS[14], BUILDS[14].replace("O L", "T L")):
            self.enter(14, plan, False)
            with patch.object(row_coach, "guide", wraps=row_coach.guide) as visit:
                self.key(pg.K_SPACE, delay=.1)
                self.assertTrue(self.g.testing)
                visit.assert_not_called()
                self.frame(3)
                self.assertEqual(visit.called, plan != BUILDS[14])
            self.key(pg.K_ESCAPE)
            self.key(pg.K_F2)
