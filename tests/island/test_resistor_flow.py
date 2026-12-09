"""Exercise the shared slow-motion effect on off-screen Pygame surfaces."""

import unittest

import pygame as pg

from battery_quest.island.island_pulse import CYAN, PURPLE, YELLOW, pulse, resistor_body


class ResistorFlowTests(unittest.TestCase):
    """Inspect the current and heat animation across resistor bodies."""

    path = ((10, 35), *resistor_body(100, 35), (190, 35))

    def frame(self, phase, *, reverse=False, color=YELLOW, steady=False, spans=((1, 2),)):
        """Render a single current pulse on a transparent surface for pixel checks."""
        surface = pg.Surface((201, 70), pg.SRCALPHA)
        path = self.path[::-1] if reverse else self.path
        pulse(surface, path, phase, color, resistors=spans, steady=steady)
        return surface

    def test_hot_trace_advances_from_the_entry_in_either_direction(self):
        """Start the glow at the incoming resistor lead and clear it after traversal."""
        for reverse in (False, True):
            entry, exit_x = (138, 62) if reverse else (62, 138)
            early = self.frame(0.43, reverse=reverse)
            self.assertTrue(early.get_at((entry, 35)).a)
            self.assertFalse(early.get_at((exit_x, 35)).a)
            # Once the spark is clear, the hot trail remains on the part briefly.
            hot = self.frame(0.75, reverse=reverse)
            self.assertTrue(hot.get_at((entry, 35)).a)
            self.assertTrue(hot.get_at((exit_x, 35)).a)
            self.assertFalse(self.frame(1, reverse=reverse).get_at((100, 35)).a)

    def test_wire_markers_keep_their_position_and_color_outside_the_resistor(self):
        """Preserve ordinary wire pulses before and after the resistor in every color."""
        for color in (YELLOW, CYAN, PURPLE):
            for phase in (0.2, 0.98):
                plain = self.frame(phase, color=color, spans=())
                heated = self.frame(phase, color=color)
                self.assertEqual(pg.image.tobytes(heated, "RGBA"), pg.image.tobytes(plain, "RGBA"))

    def test_series_symbols_heat_in_order_without_lighting_the_straight_run(self):
        """Illuminate series resistors in sequence while leaving the wire between them cool."""
        path = ((10, 35), (30, 35), (50, 28), (70, 35), (130, 35), (150, 28), (170, 35), (190, 35))
        for phase, active, inactive in ((0.3, 50, 150), (0.8, 150, 50)):
            surface = pg.Surface((201, 70), pg.SRCALPHA)
            pulse(surface, path, phase, resistors=((1, 3), (4, 6)))
            self.assertTrue(surface.get_at((active, 28)).a)
            self.assertFalse(surface.get_at((inactive, 28)).a)
            self.assertFalse(surface.get_at((100, 35)).a)

    def test_reduced_motion_keeps_the_original_still_arrow(self):
        """Preserve the same static direction cue throughout reduced-motion playback."""
        plain = self.frame(0.5, steady=True, spans=())
        for phase in (-1, 0.45, 1.05):
            still = self.frame(phase, steady=True)
            self.assertEqual(pg.image.tobytes(still, "RGBA"), pg.image.tobytes(plain, "RGBA"))
