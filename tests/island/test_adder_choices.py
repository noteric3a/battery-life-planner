"""The adder counts crates, regardless of which of its two inputs supplied one."""

from itertools import product

from battery_quest.island import lesson_zoom
from battery_quest.island.island_binary import CARGO_COUNT
from battery_quest.island.island_guide import Example, GATE_STEPS
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_signals import practice_button
from tests.island.test_board_workspace import BoardWindowFixture, pg


class AdderChoices(BoardWindowFixture):
    def test_each_goal_accepts_every_input_with_the_right_count(self):
        d = Example(ALL_LEVELS[CARGO_COUNT], CARGO_COUNT)
        d.counting.complete = True
        for step, goal in enumerate((1, 2, 1, None)):
            d.go_to(step)
            for a, b in product((0, 1), repeat=2):
                with self.subTest(step=step, a=a, b=b):
                    d.set_inputs((a, b))
                    self.assertEqual(d.step_matched, a + b == goal)
                    self.assertIsNone(d.next_input)
                    self.assertEqual(d.result, {"L1": a & b, "L0": a ^ b})
                    self.assertNotIn("A=", d.coach(""))
                    if a + b == goal:
                        self.assertIn("AND" if goal == 2 else "XOR", d.coach(""))

    def test_b_first_saved_through_next_sheet_and_back_in_both_views(self):
        for large in (False, True):
            self.begin(CARGO_COUNT, wired=True)
            g = self.g
            g.toggle("A")
            before = g.snapshot(), g.bits.copy(), g.past[:], g.stage, g.hints, g.best.copy()
            g.teach()
            d = g.example
            for key in (pg.K_RETURN,) * 4 + (pg.K_LEFT, pg.K_RETURN, pg.K_RETURN):
                self.key(key)
            if large:
                self.key(pg.K_z)
            self.click(lesson_zoom.point(d, practice_button(d.buttons, "B").center))
            self.assertTrue(d.step_matched)
            self.assertIn("B", d.coach(""))
            self.click(d.controls.next.center)
            self.assertEqual(d.bits, {"A": 0, "B": 1})
            self.assertFalse(d.step_matched)
            self.key(pg.K_d)
            self.key(pg.K_ESCAPE)
            self.assertEqual(d.bits, {"A": 0, "B": 1})
            self.key(pg.K_BACKSPACE)
            self.assertTrue(d.step_matched)
            self.assertEqual(d.bits, {"A": 0, "B": 1})
            self.key(pg.K_RETURN)
            self.key(pg.K_1)
            self.assertTrue(d.step_matched)
            self.key(pg.K_RETURN)
            self.key(pg.K_2)
            self.assertTrue(d.step_matched)
            self.key(pg.K_RETURN)
            self.assertEqual(d.bits, {"A": 1, "B": 0})
            self.key(pg.K_BACKSPACE)
            self.assertEqual(d.bits, {"A": 1, "B": 0})
            self.key(pg.K_RETURN)
            self.click(d.controls.next.center)
            self.assertEqual(g.mode, "play")
            self.assertEqual(before, (g.snapshot(), g.bits, g.past, g.stage, g.hints, g.best))

    def test_show_me_demonstrates_one_route_and_cannot_change_the_next_lesson(self):
        d = Example(ALL_LEVELS[CARGO_COUNT], CARGO_COUNT)
        d.counting.complete = True
        d.toggle("B")
        d.go_to(1)
        d = Example(d.level, CARGO_COUNT)
        d.counting.complete = True
        for step, (pattern, _) in enumerate(GATE_STEPS[CARGO_COUNT], 1):
            d.go_to(step)
            self.assertEqual("".join(map(str, d.bits.values())), pattern)
