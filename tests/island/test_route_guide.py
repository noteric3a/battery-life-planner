"""Exercise the route lesson through the same controls as the player's copy."""

import unittest

import pygame as pg

from battery_quest.island import lesson_zoom
from battery_quest.island.island_signals import ROUTE_ENABLE, practice_button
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
        self.assertIn("Turn A on", demo.coach(""))
        self.key(pg.K_1)
        self.assertEqual(demo.result["L"], 1)
        self.key(pg.K_RETURN)
        self.assertIn("Turn C on", demo.coach(""))
        self.key(pg.K_KP3)
        self.assertEqual(demo.result["L"], 0)
        self.assertIn("C picks B", demo.coach(""))
        self.key(pg.K_RETURN)
        self.click(practice_button(demo.buttons, "B"))
        self.assertEqual(demo.result["L"], 1)
        self.key(pg.K_RETURN)
        self.assertIn("Will the lamp change", demo.coach(""))
        self.click(practice_button(demo.buttons, "A"))
        self.assertEqual(demo.result["L"], 1)
        self.assertIn("still shows 1", demo.coach(""))
        self.key(pg.K_RETURN)
        self.assertEqual(demo.step, demo.last_step)
        self.key(pg.K_BACKSPACE)
        self.assertTrue(demo.bits["A"])
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.bits, g.best, g.hints, len(g.past)), before)

    def test_lit_selected_input_is_distinct_from_open_enable_and_steady(self):
        for still in (False, True):
            with self.subTest(reduced_motion=still):
                demo = self.start(still)
                self.key(pg.K_1)
                self.key(pg.K_2)
                self.assertEqual(demo.result["L"], 1)
                self.key(pg.K_KP3, after=.01)
                self.assertTrue(demo.bits["C"])
                self.assertEqual(demo.result["L"], 1)  # Both inputs agree, but the route switches.
                area = pg.Rect(255, 439, 129, 85)
                active = pg.image.tobytes(self.game.c.screen.subsurface(area), "RGB")
                self.frame(.51)
                settled = pg.image.tobytes(self.game.c.screen.subsurface(area), "RGB")
                self.assertEqual(active == settled, still)
                self.key(pg.K_z)
                self.assertIs(demo.controls, lesson_zoom.LARGE)
                self.click(ROUTE_ENABLE)
                self.assertIsNone(demo.result["L"])
                self.assertIn("EN is open", demo.coach(""))
                self.key(pg.K_1)
                self.assertIsNone(demo.result["L"])
                self.key(pg.K_e, repeat=True)
                self.assertFalse(demo.powered)
                self.key(pg.K_e)
                self.assertEqual(demo.result["L"], 1)
                self.click(practice_button(demo.buttons, "C"))
                self.assertEqual(demo.result["L"], 0)
