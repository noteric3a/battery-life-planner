"""The Cargo Count primer gives comparative clues and draws a real carry."""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, Console, font
from battery_quest.island import island_binary
from battery_quest.island.island_labs import ALL_LEVELS


class CargoPair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        font.cache_clear()

    @classmethod
    def tearDownClass(cls):
        font.cache_clear()
        pg.quit()

    def setUp(self):
        self.canvas = Console(pg.Surface(SIZE))

    def render(self, guide, time, steady=False):
        c = self.canvas
        c.reduced_motion = steady
        c.animation_time = time
        c.menu.begin()
        c.targets.clear()
        with patch.object(island_binary, "pixel_part", wraps=island_binary.pixel_part) as sprites:
            island_binary.draw_counting(c, guide, ALL_LEVELS[island_binary.CARGO_COUNT])
        strip = c.screen.subsurface((579, 480, 538, 55))
        return tuple(call.args[1][0] for call in sprites.call_args_list), pg.image.tobytes(strip, "RGB")

    def test_each_miss_reports_the_actual_choice_without_filling_the_answer(self):
        guide = island_binary.CountingGuide()
        self.assertTrue(guide.can_skip)
        for _ in range(4):
            guide.advance()
        self.assertFalse(guide.can_skip)
        for answer, clue in ((0, "Both places are dark"), (1, "one short"), (3, "one extra")):
            for bit in (2, 1):
                if (guide.answer ^ answer) & bit:
                    guide.flip(bit)
            guide.advance()
            self.assertTrue(guide.checked)
            self.assertFalse(guide.solved)
            self.assertIn(f"{answer:02b} shows {island_binary.crate_count(answer)}", guide.prompt)
            self.assertIn(clue, guide.prompt)
            self.assertNotIn("10", guide.prompt)
            self.assertEqual(guide.answer, answer)
            with patch.object(island_binary, "_loose_crate", wraps=island_binary._loose_crate) as crates:
                self.render(guide, 1.0)
            positions = [call.args[1] for call in crates.call_args_list]
            self.assertEqual(sum(x < 840 for x in positions), answer)
            self.assertEqual(sum(x > 840 for x in positions), 2)
            guide.advance()
            self.assertFalse(guide.complete)

        guide.flip(1)
        self.assertFalse(guide.checked)
        guide.advance()
        self.assertTrue(guide.solved)
        guide.advance()
        self.assertTrue(guide.complete)
        guide.back()
        self.assertTrue(guide.solved)
        self.assertFalse(guide.complete)

    def test_the_carry_animates_only_forward_and_keeps_the_new_lamp_bits(self):
        guide = island_binary.CountingGuide()
        guide.advance()
        self.assertEqual(self.render(guide, 1)[0], (0, 1))
        guide.advance()
        early = self.render(guide, 1.3)
        moving = self.render(guide, 1.65)
        settled = self.render(guide, 2.1)
        self.assertEqual([bits for bits, _ in (early, moving, settled)], [(1, 0)] * 3)
        self.assertEqual(len({early[1], moving[1], settled[1]}), 3)
        self.assertEqual(self.render(guide, 2.15, steady=True), settled)

        guide.advance()
        self.assertEqual(self.render(guide, 2.3)[0], (1, 1))
        guide.back()
        self.assertEqual(self.render(guide, 2.4), settled)
        guide.back()
        guide.advance()
        self.assertEqual(self.render(guide, 2.5), early)


if __name__ == "__main__":
    unittest.main()
