"""Check that the harbor follows the live circuit without revealing its draft."""

from copy import deepcopy
from itertools import permutations
import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.console import Console, font
from battery_quest.island import ferry_harbor as harbor
from battery_quest.island.workshop_counter import Counter


class FerryHarbor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.font.init()
        font.cache_clear()
        cls.addClassCleanup(pg.font.quit)
        cls.addClassCleanup(font.cache_clear)

    def setUp(self):
        self.surface = pg.Surface((1280, 784), pg.SRCALPHA)
        self.c = Console(self.surface)

    def render(self, counter, age):
        self.surface.fill((0, 0, 0, 0))
        harbor.draw(self.c, counter, age, tuple(dict.fromkeys(counter.route)))
        return pg.image.tobytes(self.surface.subsurface(harbor.AREA), "RGB")

    def test_each_real_crossing_arrives_by_the_frame_deadline(self):
        for old, new in permutations(range(4), 2):
            with self.subTest(old=old, new=new):
                counter = Counter(old)
                for column, bit in enumerate((2, 1)):
                    if new & bit:
                        counter.edit(old, column)
                counter.load()
                counter.tick()
                self.assertEqual(harbor._last_leg(counter), (old, new))
                self.assertEqual(harbor._ferry_position(new, (old, new), 0),
                                 (harbor.BERTHS[old], 0.0))
                halfway, progress = harbor._ferry_position(new, (old, new), .23)
                self.assertNotIn(halfway, (harbor.BERTHS[old], harbor.BERTHS[new]))
                self.assertAlmostEqual(progress, .5)
                for arrived in (None, .46, 1):
                    self.assertEqual(harbor._ferry_position(new, (old, new), arrived),
                                     (harbor.BERTHS[new], 1.0))

    def test_no_route_is_painted_on_a_draft_load_or_repeated_stop(self):
        counter = Counter()
        counter.edit(0, 0)
        with patch.object(harbor, "_wake", wraps=harbor._wake) as wake:
            self.render(counter, .22)
            counter.load()
            self.render(counter, .22)
            wake.assert_not_called()
            counter.tick()
            self.render(counter, .22)
            wake.assert_called_once()
            self.assertEqual(wake.call_args.args[1:3], (harbor.BERTHS[0], harbor.BERTHS[2]))
            wake.reset_mock()
            counter.edit(2, 0)
            counter.load()
            counter.tick()
            self.assertEqual(counter.last_tick, (2, 2))
            self.render(counter, .22)
            wake.assert_not_called()

    def test_all_live_labels_fit_and_drawing_keeps_model_and_buttons_untouched(self):
        counter = Counter()
        counter.edit(0, 1)
        counter.load()
        counter.tick()
        before = deepcopy(vars(counter))
        with (patch.object(harbor, "center", wraps=harbor.center) as captions,
              patch.object(harbor, "_label", wraps=harbor._label) as markers):
            rest = self.render(counter, None)
        self.assertEqual(self.surface.get_bounding_rect(), harbor.AREA)
        self.assertEqual(self.c.targets, [])
        self.assertEqual(vars(counter), before)
        self.assertEqual([call.args[3:] for call in markers.call_args_list],
                         [(False, True), (True, True), (False, False), (False, False)])
        self.assertEqual([call.args[1] for call in captions.call_args_list], ["00", "01", "10", "11"])
        for call, rect in zip(captions.call_args_list, harbor.LABELS, strict=True):
            _, text, position, size, _, pixel = call.args
            self.assertGreaterEqual(size, 24)
            glyphs = font(size, pixel).render(text, True, "white")
            self.assertTrue(rect.inflate(-32, 0).contains(glyphs.get_rect(center=position)))
        self.assertNotEqual(self.render(counter, .10), self.render(counter, .31))
        self.c.reduced_motion = True
        self.assertEqual(self.render(counter, .10), rest)
        self.assertEqual(self.render(counter, .31), rest)
