"""Compare a routing symbol with the gates behind it through real lesson events."""

import unittest

import pygame as pg

from battery_quest.island import channel_guide as channel, lesson_zoom
from battery_quest.island.island_signals import CHANNEL_ENABLE
from tests.island import test_campaign as play


class ChannelGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.app, self.g = self.player.app, self.player.g
        self.g.begin(36)
        self.player.click((1171, 44))
        self.frame()
        self.player.click(self.g.input_rect(1).center)
        self.assertEqual(self.g.bits, dict(A=0, B=1))

    def frame(self, delay=.6):
        self.app.advance(delay)
        self.app.draw()

    def start(self, still=False):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = still
        self.g.teach()
        self.frame()
        return self.g.example

    def key(self, key, repeat=False):
        for kind in (pg.KEYDOWN, pg.KEYUP):
            self.app.event(pg.event.Event(kind, key=key, mod=0, repeat=repeat))

    def click(self, rect):
        self.player.click(lesson_zoom.point(self.g.example, rect.center))
        self.frame()

    def test_selector_marks_the_chosen_lamp_even_when_both_are_dark(self):
        for still in (False, True):
            demo = self.start(still)
            for zoom in (False, True):
                if zoom:
                    self.key(pg.K_z)
                    self.frame()
                for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    for pin, value in zip("AB", (a, b), strict=True):
                        if demo.bits[pin] != value:
                            self.click(channel.CONTROLS[pin])
                    self.assertEqual(demo.result, {"L1": a & b, "L0": a & (1 - b)})
                    for index, y in enumerate((472, 368)):
                        point = lesson_zoom.point(demo, (958, y))
                        self.assertEqual(self.g.c.screen.get_at(point) == pg.Color(channel.GOLD), index == b)
                    self.click(channel.VIEW)
                    self.assertTrue(demo.channel_gates)
                    self.assertEqual(demo.bits, dict(A=a, B=b))
                    self.click(channel.VIEW)
                    self.assertFalse(demo.channel_gates)
            self.key(pg.K_ESCAPE)
            self.frame()

    def test_open_enable_does_not_become_a_zero_when_changing_views(self):
        demo = self.start()
        self.key(pg.K_g, repeat=True)
        self.assertFalse(demo.channel_gates)
        self.key(pg.K_1)
        self.frame()
        self.key(pg.K_e)
        self.assertTrue(demo.channel_gates)
        self.assertFalse(self.g.c.targets)
        self.frame()
        self.key(pg.K_g)
        self.assertFalse(self.g.c.targets)
        self.frame()
        self.assertFalse(demo.channel_gates)
        self.assertIn("reconnect EN", demo.coach(""))
        self.assertEqual(demo.result, dict(L1=0, L0=None))
        self.key(pg.K_KP2)
        self.key(pg.K_z)
        self.frame()
        self.assertEqual(demo.result, dict(L1=1, L0=None))
        self.click(channel.VIEW)
        self.click(CHANNEL_ENABLE)
        self.assertEqual(demo.result, dict(L1=1, L0=0))
        self.key(pg.K_d)
        self.frame()
        self.assertEqual(self.g.mode, "sheet")
        self.key(pg.K_ESCAPE)
        self.frame()
        self.assertIs(self.g.example, demo)
        self.assertTrue(demo.channel_gates)
        self.assertIs(demo.controls, lesson_zoom.LARGE)

    def test_changing_the_selected_dock_after_stopping_the_call(self):
        demo = self.start()
        for _ in range(2):
            self.key(pg.K_RETURN)
            self.frame()
        self.click(channel.CONTROLS["A"])
        self.click(channel.CONTROLS["B"])
        self.assertEqual(demo.bits, dict(A=0, B=0))
        self.assertEqual(demo.next_setting(), "Turn B on")
        self.assertIn("A is off", demo.coach(""))
        self.click(channel.CONTROLS["B"])
        self.assertEqual(demo.result, dict(L1=0, L0=0))

    def test_walkthrough_keeps_the_players_switches_and_draft(self):
        g = self.g

        def state():
            return g.snapshot(), g.bits.copy(), g.hints, g.best.copy(), len(g.past), g.drafts.path.read_bytes()

        before = state()
        demo = self.start()
        for pin, chosen in (("A", "L0"), ("B", "L1"), ("A", "L1")):
            self.assertEqual(demo.next_input[0], pin)
            self.click(channel.CONTROLS[pin])
            self.assertEqual(demo.next_setting(), f"B picks {chosen}")
            self.key(pg.K_RETURN)
            self.frame()
        self.assertEqual(demo.step, demo.last_step)
        self.assertIn("both lamps stay off", demo.coach(""))
        self.key(pg.K_RETURN)
        self.frame()
        self.assertEqual(g.mode, "play")
        self.assertEqual(state(), before)
