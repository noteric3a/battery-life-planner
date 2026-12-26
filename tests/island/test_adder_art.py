"""Check Cargo Count's output lamps, crate motion and the guide's reserved space."""

from itertools import product
from unittest.mock import patch

from battery_quest.common.console import Console, SIZE
from battery_quest.island import island_binary as cargo, lesson_zoom
from battery_quest.island.island_guide import Example
from battery_quest.island.island_labs import ALL_LEVELS
from tests.island.test_board_workspace import BoardWindowFixture, pg


class AdderArt(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.demo = Example(ALL_LEVELS[cargo.CARGO_COUNT], cargo.CARGO_COUNT)
        self.demo.counting.complete = True
        self.c = Console(pg.Surface(SIZE, pg.SRCALPHA))
        self.time = 0

    def draw(self, now, large=False):
        c = self.c
        c.animation_time = self.time + now
        c.menu.begin()
        c.screen.fill((0, 0, 0, 0))
        before = self.demo.bits.copy()
        with patch.object(cargo, "_loose_crate", wraps=cargo._loose_crate) as crate:
            cargo.adder_tray(c, self.demo)
        self.assertTrue(lesson_zoom.DIAGRAM.contains(c.screen.get_bounding_rect()))
        spots = [call.args[1:] for call in crate.call_args_list]
        self.assertEqual(len(spots), sum(before.values()))
        if len(spots) == 2:
            self.assertGreaterEqual(abs(spots[0][0] - spots[1][0]), 26)
        cargo.adder_guide(c, self.demo, large=large)
        self.assertFalse(c.targets)
        self.assertEqual(before, self.demo.bits)
        if large:
            for rect in lesson_zoom.LARGE:
                if rect != lesson_zoom.LARGE.retry:  # Only clock lessons have Retry.
                    self.assertFalse(c.screen.subsurface(rect).get_bounding_rect())
        return spots

    def test_each_button_can_deliver_the_second_crate_and_reverse_mid_slide(self):
        for first in "AB":
            self.time += 3
            other = "B" if first == "A" else "A"
            self.demo.set_inputs((0, 0))
            self.draw(0)
            self.demo.toggle(first)
            self.draw(.01)
            self.assertEqual(self.draw(.6), [(1059, 550)])
            self.demo.toggle(other)
            self.draw(.7)
            digits = pg.Rect(854, 506, 270, 28)
            reading = pg.image.tobytes(self.c.screen.subsurface(digits), "RGB")
            moving = self.draw(.8, large=True)
            self.assertLess(moving[1][0], 1059)
            self.assertEqual(reading, pg.image.tobytes(self.c.screen.subsurface(digits), "RGB"))
            self.demo.toggle(first)
            self.draw(.82)
            self.demo.toggle(first)
            self.draw(.85)
            self.assertEqual(self.draw(1.5), [(904, 550), (934, 550)])
            self.demo.toggle(other)
            self.draw(1.6)
            self.assertEqual(self.draw(2.1), [(1059, 550)])

    def test_reduced_motion_shows_final_positions_and_the_actual_ordered_lamps(self):
        self.c.reduced_motion = True
        for a, b in product((0, 1), repeat=2):
            self.demo.set_inputs((a, b))
            for large in (False, True):
                self.time += 1
                with patch.object(cargo, "pixel_part", wraps=cargo.pixel_part) as render:
                    positions = self.draw(.025, large)
                if not large:
                    lamps = [(call.args[0].pins[0], call.args[1][0]) for call in render.call_args_list]
                    self.assertEqual(lamps, [("L1", a & b), ("L0", a ^ b)])
                self.assertEqual(positions, ([], [(1059, 550)], [(904, 550), (934, 550)])[a + b])
                pixels = pg.image.tobytes(self.c.screen, "RGB")
                self.draw(.85, large)
                self.assertEqual(pixels, pg.image.tobytes(self.c.screen, "RGB"))
