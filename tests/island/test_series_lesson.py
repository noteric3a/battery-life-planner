"""Compare the real series lesson values with mouse, keyboard and reduced motion."""

from unittest.mock import patch

from battery_quest.common.console import MINT
from battery_quest.island import lesson_zoom, pier_practice, series_lesson
from battery_quest.island.island_art import SUN
from tests.island.test_board_workspace import BoardWindowFixture, pg


class SeriesLesson(BoardWindowFixture):
    def lesson(self, steady=False):
        c = self.g.c
        self.app.settings["reduced_motion"] = c.reduced_motion = steady
        self.begin(2, wired=True)
        self.g.teach()
        self.frame(.46)
        return self.g.example

    def labels(self):
        with patch.object(series_lesson, "center", wraps=series_lesson.center) as drawn:
            self.frame()
        return {args[1]: args[4] for args, _ in drawn.call_args_list}

    def pixels(self, rect):
        return pg.image.tobytes(self.g.c.screen.subsurface(rect), "RGB")

    def test_space_changes_the_current_example_and_mouse_undoes_only_that_example(self):
        d = self.lesson()
        g = self.g
        build = g.snapshot(), g.past[:], g.best.copy(), g.hints
        common = ["5 V supply", "Resistors 3.1 V", "LED 1.9 V", "31 mA", "9.69 mA"]
        opening = self.labels()
        self.assertTrue(all(label in opening for label in common))
        self.assertIn("3.1 V ÷ 100 Ω", opening)
        self.assertEqual((opening["Above target"], opening["On target"]), (series_lesson.LAMP, MINT))
        budget = self.pixels(series_lesson.VOLTAGES)

        self.key(pg.K_SPACE, repeat=True)
        self.assertFalse(d.alternate)
        self.key(pg.K_SPACE)
        self.assertTrue(d.alternate)
        added = self.labels()
        self.assertIn("3.1 V ÷ 320 Ω", added)
        self.assertTrue(all(label in added for label in common))
        self.assertEqual((added["Above target"], added["On target"]), (series_lesson.LAMP, MINT))
        self.assertEqual(self.pixels(series_lesson.VOLTAGES), budget)

        self.key(pg.K_z)
        self.click(lesson_zoom.point(d, pier_practice.ACTION.center))
        self.assertFalse(d.alternate)
        self.assertIn("3.1 V ÷ 100 Ω", self.labels())
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.past, g.best, g.hints), build)

    def test_current_selection_settles_or_moves_immediately_with_reduced_motion(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                d = self.lesson(steady)
                self.key(pg.K_SPACE, delay=.016)
                self.assertTrue(d.alternate)
                screen = self.g.c.screen
                self.assertEqual(screen.get_at((811, 526)), pg.Color(SUN))
                self.assertNotEqual(screen.get_at((811, 489)), pg.Color(SUN))
                initial = self.pixels(series_lesson.COMPARISON)
                self.frame(.30)
                self.assertEqual(initial == self.pixels(series_lesson.COMPARISON), steady)
                self.key(pg.K_SPACE, delay=.016)
                self.assertFalse(d.alternate)
                self.assertIn("3.1 V ÷ 100 Ω", self.labels())
