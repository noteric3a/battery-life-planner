"""Check the response of a live LED sprite to power and motion settings."""

import unittest

import pygame as pg

from battery_quest.common.console import Console
from battery_quest.island.island_levels import led
from battery_quest.island.island_parts import draw_live_part


class LedFlameChecks(unittest.TestCase):
    """Render two moments of the same demonstration with different settings."""

    def frame(self, time, lit, *, reduced_motion=False):
        """Draw one isolated LED on a clean background."""
        screen = pg.Surface((124, 104))
        screen.fill("#113349")
        canvas = Console(screen)
        canvas.reduced_motion = reduced_motion
        canvas.advance(time)
        draw_live_part(canvas, led("L K"), (62, 56), (lit,))
        return pg.image.tobytes(screen, "RGB")

    def test_led_moves_only_while_powered(self):
        """The flame changes shape while on and vanishes when the LED turns off."""
        self.assertNotEqual(self.frame(0, True), self.frame(0.23, True))
        self.assertEqual(self.frame(0, False), self.frame(0.23, False))

    def test_reduced_motion_keeps_steady_light(self):
        """Reduced motion freezes the flame while preserving the lit state."""
        still = self.frame(0, True, reduced_motion=True)
        self.assertEqual(still, self.frame(0.23, True, reduced_motion=True))
        self.assertNotEqual(still, self.frame(0, False, reduced_motion=True))
