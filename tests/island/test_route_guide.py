"""Exercise the route lesson through the same controls as the player's copy."""

import unittest

import pygame as pg

from battery_quest.island import lesson_zoom, route_guide
from tests.island import test_campaign as play


class RouteGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.app = self.player.app
        self.game = self.player.g

    def start(self, still):
        self.app.settings["reduced_motion"] = self.game.c.reduced_motion = still
        self.game.begin(14)
        self.app.draw()
        self.game.teach()
        self.frame(.7)
        return self.game.example

    def frame(self, seconds):
        self.app.advance(seconds)
        self.app.draw()

    def key(self, key, *, repeat=False, after=.3):
        for kind in (pg.KEYDOWN, pg.KEYUP):
            self.app.event(pg.event.Event(kind, key=key, mod=0, repeat=repeat))
        self.frame(after)

    def click(self, rect):
        self.player.click(lesson_zoom.point(self.game.example, rect.center))
        self.frame(.3)

    def test_steps_compare_both_routes_then_the_ignored_input(self):
        g = self.game
        demo = self.start(False)
        before = g.snapshot(), g.bits.copy(), g.best.copy(), g.hints, len(g.past)
        self.assertEqual("Turn A on", demo.next_setting())
        self.key(pg.K_1)
        self.assertEqual(demo.result["L"], 1)
        self.key(pg.K_RETURN)
        self.assertEqual("Turn C on", demo.next_setting())
        self.key(pg.K_KP3)
        self.assertEqual(demo.result["L"], 0)
        self.assertEqual("C picks B", demo.next_setting())
        self.key(pg.K_RETURN)
        self.assertEqual(demo.step, demo.last_step)
        self.click(route_guide.CONTROLS["B"])
        self.assertEqual(demo.result["L"], 1)
        self.click(route_guide.CONTROLS["A"])
        self.assertEqual(demo.result["L"], 1)
        self.assertIn("changing A", demo.coach(""))
        self.key(pg.K_BACKSPACE)
        self.assertEqual(demo.bits, dict(A=1, B=0, C=0))
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.bits, g.best, g.hints, len(g.past)), before)

    def test_both_selected_routes_copy_the_input_even_when_it_is_off(self):
        for still in (False, True):
            demo = self.start(still)
            for zoom in (False, True):
                if zoom:
                    self.key(pg.K_z)
                for pattern in ("000", "100", "110", "010", "011", "111", "101", "001"):
                    with self.subTest(reduced_motion=still, zoom=zoom, pattern=pattern):
                        a, b, select = map(int, pattern)
                        for name, target in zip("ABC", (a, b, select), strict=True):
                            if demo.bits[name] != target:
                                self.click(route_guide.CONTROLS[name])
                        self.assertEqual(demo.bits, dict(A=a, B=b, C=select))
                        self.assertEqual(demo.result["L"], (a, b)[select])
                        for pin, y in (("A", 365), ("B", 445)):
                            point = lesson_zoom.point(demo, (751, y))
                            gold = self.game.c.screen.get_at(point) == pg.Color(route_guide.GOLD)
                            self.assertEqual(gold, pin == "AB"[select])
                        self.key(pg.K_e)
                        self.assertTrue(demo.powered)
                        self.assertEqual(demo.result["L"], (a, b)[select])

    def test_equal_signals_change_path_and_only_animate_with_motion(self):
        for still in (False, True):
            with self.subTest(reduced_motion=still):
                demo = self.start(still)
                self.key(pg.K_1)
                self.key(pg.K_2)
                self.frame(.6)
                self.key(pg.K_KP3, after=.01)
                self.assertTrue(demo.bits["C"])
                self.assertEqual(demo.result["L"], 1)
                area = pg.Rect(720, 338, 277, 136)
                active = pg.image.tobytes(self.game.c.screen.subsurface(area), "RGB")
                self.frame(.51)
                settled = pg.image.tobytes(self.game.c.screen.subsurface(area), "RGB")
                self.assertEqual(active == settled, still)
