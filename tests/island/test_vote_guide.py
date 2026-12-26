"""Validate the crew's choices independently of the guided default pattern."""

from itertools import permutations, product

from battery_quest.island import crew_vote, lesson_zoom
from battery_quest.island.island_guide import Example
from battery_quest.island.island_labs import ALL_LEVELS
from tests.island.test_board_workspace import BoardWindowFixture, pg


class VoteGuideTests(BoardWindowFixture):
    def test_every_first_vote_and_every_pair_can_lead(self):
        for a, b, c in permutations("ABC"):
            with self.subTest(first=a, second=b):
                demo = Example(ALL_LEVELS[37], 37)
                for step, pin in enumerate((a, b, c, a)):
                    self.assertIsNone(demo.next_input)
                    demo.toggle(pin)
                    self.assertTrue(demo.step_matched)
                    expected = demo.bits.copy()
                    demo.go_to(step + 1)
                    self.assertEqual(demo.bits, expected)
                self.assertEqual(demo.vote.tried, {"".join(sorted(pair)) for pair in (a + b, b + c)})
                demo.go_to(3)
                demo.toggle(a)
                demo.toggle(c)
                self.assertFalse(demo.step_matched)
                self.assertIn("Swap", demo.coach(""))
                demo.go_to(4)
                self.assertNotEqual(crew_vote.voters(demo.bits), "".join(sorted(a+b)))

    def test_show_me_never_awards_a_stamp_and_back_recovers_the_attempt(self):
        demo = Example(ALL_LEVELS[37], 37)
        for step, (target, _) in enumerate(crew_vote.STEPS, 1):
            demo.go_to(step)
            self.assertEqual("".join(map(str, demo.bits.values())), target)
            self.assertFalse(demo.vote.tried)
        demo.go_to(3)
        self.assertEqual(crew_vote.voters(demo.bits), "ABC")
        demo.go_to(2)
        demo.go_to(1)
        demo.go_to(0)
        self.assertFalse(any(demo.bits.values()))
        demo.toggle("B")
        demo.go_to(1)
        demo.go_to(2)
        self.assertEqual(crew_vote.voters(demo.bits), "BC")
        self.assertFalse(demo.vote.tried)
        demo.go_to(1)
        self.assertEqual(crew_vote.voters(demo.bits), "B")

    def test_all_eight_rows_on_each_page_use_the_same_lamp(self):
        demo = Example(ALL_LEVELS[37], 37)
        for step in range(demo.last_step + 1):
            demo.go_to(step)
            for bits in product((0, 1), repeat=3):
                demo.set_inputs(bits)
                self.assertEqual(demo.result, {"L": int(sum(bits) >= 2)})
                self.assertIsNone(demo.next_input)
                self.assertTrue(demo.coach(""))
                self.assertTrue(demo.next_setting())
                self.assertFalse(demo.vote.tried)

    def test_click_birds_zoom_and_reopen_the_datasheet_without_changing_the_board(self):
        g = self.g
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            g.begin(37)
            self.frame()
            before = g.snapshot(), g.bits.copy(), g.hints, g.stage, g.past.copy(), g.best.copy()
            g.teach()
            self.frame()
            demo = g.example
            self.assertFalse(demo.vote.tried)
            self.click((769, 409), delay=.01)
            self.assertIn("B alone", demo.coach(""))
            wing = pg.Rect(742, 385, 54, 48)
            initial = pg.image.tobytes(g.c.screen.subsurface(wing), "RGB")
            self.frame(.37)
            self.assertEqual(initial == pg.image.tobytes(g.c.screen.subsurface(wing), "RGB"), steady)
            self.key(pg.K_RETURN)
            self.key(pg.K_z)
            self.click(lesson_zoom.point(demo, (769, 461)))
            self.assertEqual(demo.vote.tried, {"BC"})
            self.click(demo.controls.next.center)
            self.click(demo.controls.sheet.center)
            self.assertEqual(g.mode, "sheet")
            self.key(pg.K_ESCAPE)
            self.assertIs(g.example, demo)
            self.assertEqual(crew_vote.voters(demo.bits), "BC")
            self.key(pg.K_KP1)
            self.assertTrue(demo.step_matched)
            self.key(pg.K_RETURN)
            self.assertIn("You tried B + C", demo.coach(""))
            self.key(pg.K_1)
            self.assertFalse(demo.step_matched)
            self.key(pg.K_1)
            self.key(pg.K_2)
            self.assertTrue(demo.step_matched)
            self.key(pg.K_RETURN)
            self.key(pg.K_2)
            self.key(pg.K_3)
            self.assertEqual(demo.vote.tried, set(crew_vote.PAIRS))
            self.assertTrue(demo.step_matched)
            self.assertIn("every pair", demo.coach(""))
            self.key(pg.K_RETURN)
            self.assertEqual(g.mode, "play")
            self.assertEqual((g.snapshot(), g.bits, g.hints, g.stage, g.past, g.best), before)
