"""Carry the chosen world and readable stop controls through the entry wipe."""

import unittest
from unittest.mock import patch

from battery_quest.island import island_entry as entry
from battery_quest.island.island_route import STORY
from tests.island import test_level_entry as play

pg = play.play.pg


class ArrivalPostcards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.EntryFlow.setUpClass()
        cls.addClassCleanup(play.EntryFlow.doClassCleanups)

    def setUp(self):
        self.route = play.EntryFlow()
        self.addCleanup(self.route.doCleanups)
        self.route.setUp()
        self.app, self.g = self.route.app, self.route.g
        self.click, self.key = self.route.click, self.route.key
        self.g.arrivals = {1, 2, 3, 4}

    def select_stop(self, world, stop):
        self.g.best = {n: 3 for n in STORY if world == 3 or n != stop}
        self.g.visit(world, stop=stop)
        self.key(pg.K_RETURN)
        self.app.draw()
        result = self.g.entry
        self.assertIsNotNone(result)
        self.assertEqual((result.world, result.verb), (world, "Play"))
        return result

    def test_every_landmark_keeps_its_aspect_ratio(self):
        entry.postcard_landmark.cache_clear()
        for coast in (*entry.scenery.WORLD_COASTS, entry.scenery.POINT):
            scene = entry.scenery.landscape(coast)
            with (
                patch.object(entry.scenery, "landscape", return_value=scene),
                patch.object(pg.transform, "scale", wraps=pg.transform.scale) as resize,
            ):
                picture = entry.postcard_landmark(coast)
            crop = resize.call_args.args[0].get_rect()
            self.assertAlmostEqual(crop.w / crop.h, picture.width / picture.height, delta=.01)

    def test_two_worlds_show_their_own_landmarks_and_keep_skip_in_the_wipe(self):
        landmark_pixels = []
        for world, number in ((0, 1), (4, 47)):
            with self.subTest(world=world):
                destination = self.select_stop(world, number)
                self.click(entry.ENTER.center)
                self.assertIsNone(self.g.c.press_point)
                self.app.advance(entry.DURATION * .24)
                with (
                    patch.object(entry, "postcard_landmark", wraps=entry.postcard_landmark) as land,
                    patch.object(entry.board_text, "show", wraps=entry.board_text.show) as words,
                ):
                    self.app.draw()
                land.assert_called_once_with(destination.coast)
                labels = [call.args[2] for call in words.call_args_list]
                self.assertIn(f"{destination.coast.name}  ·  {destination.label}", labels)
                self.assertIn(destination.title, labels)
                self.assertIn("Click or Esc to skip", labels)
                self.assertFalse(self.g.c.targets)
                self.assertEqual(self.g.mode, "map")
                landmark_pixels.append(pg.image.tobytes(entry.postcard_landmark(destination.coast), "RGB"))

                if world == 0:
                    self.key(pg.K_ESCAPE)
                else:
                    self.click(entry.POSTCARD.center)
                self.assertIsNone(self.g.entry)
                self.assertEqual((self.g.mode, self.g.number), ("story", number))
                with patch.object(entry, "postcard_landmark", wraps=entry.postcard_landmark) as land:
                    self.app.draw()
                land.assert_not_called()
                self.assertTrue(any(rect == self.g.story.bubble for rect, _ in self.g.c.targets))
                self.g.show_map()
        self.assertNotEqual(*landmark_pixels)

    def test_steady_entry_shows_the_first_bay_screen_without_postcard(self):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = True
        destination = self.select_stop(3, 1)
        with patch.object(entry, "postcard_landmark", wraps=entry.postcard_landmark) as land:
            self.click(entry.ENTER.center)
            self.app.draw()
        land.assert_not_called()
        self.assertEqual(destination.elapsed, entry.DURATION)
        self.assertIsNone(self.g.entry)
        self.assertEqual((self.g.mode, self.g.bay.number), ("bay", 1))
