"""Keep revised lamp housings inside the placement and wiring envelope."""

import unittest

import pygame as pg

from battery_quest.island import island_board as board
from battery_quest.island.fixtures import FIXTURE_SPRITE, ICE
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_levels import led
from battery_quest.island.island_parts import pixel_part


class FixtureLightcase(unittest.TestCase):
    def test_reworked_cases_keep_their_original_compact_footprints(self):
        for level, fixture, top, height in (
            (None, "post", 0, 36), (30, "hydrophone", 2, 34), (40, "camera", 2, 34),
            (44, "inspection_tag", 10, 26), (44, "recheck_gate", 4, 30),
        ):
            with self.subTest(fixture=fixture):
                lamp = (led("L K", fixture=fixture) if level is None
                        else next(m for m in ALL_LEVELS[level].modules if m.fixture == fixture))
                bounds = pixel_part(lamp, scale=2).get_bounding_rect()
                self.assertEqual(bounds, pg.Rect(28, top, 54, height))
                for row in (1, 3, 6, 8):
                    anchor = 1, 23, row
                    body, *pads = board.footprint(lamp, anchor)
                    art = board.fixture_areas(((lamp, anchor),)).get((lamp, anchor))
                    self.assertEqual(body.size, (55, height))
                    self.assertFalse(body.collidelist(pads) >= 0)
                    if 3 <= row <= 6:
                        self.assertEqual(art.size, (69, 46))
                        self.assertEqual(art.collidelist(pads), -1)
                    else:
                        self.assertIsNone(art)

    def test_lamp_post_sweep_finishes_inside_the_housing_sprite(self):
        # The post still appears in explicit fixture examples, independent of Quiet water.
        lamp = led("L K", fixture="post")

        def reflection(frame):
            art = pixel_part(lamp, (True, frame)).subsurface(FIXTURE_SPRITE)
            return [x for x in range(art.get_width()) if art.get_at((x, 14)) == pg.Color(ICE)]

        self.assertEqual(reflection(1), [2, 3, 4, 5])
        self.assertEqual(reflection(6), [22, 23, 24, 25])

    def test_hydrophone_indicator_frames_stay_inside_the_case(self):
        recorder = next(m for m in ALL_LEVELS[30].modules if m.fixture == "hydrophone")
        idle = pixel_part(recorder, (False,))
        frames = [pixel_part(recorder, (True, frame)) for frame in range(7)]
        self.assertEqual(len({pg.image.tobytes(art, "RGBA") for art in frames}), 7)
        for art in frames:
            self.assertEqual(art.get_bounding_rect(), idle.get_bounding_rect())

    def test_inspection_fixtures_keep_the_lower_right_pad_area_clear(self):
        for lamp in (m for m in ALL_LEVELS[44].modules if m.led):
            states = ((False,), (False, 0, 0), (False, 0, None, True), *((True, frame) for frame in range(7)))
            for state in states:
                with self.subTest(fixture=lamp.fixture, state=state):
                    art = pixel_part(lamp, state).subsurface(FIXTURE_SPRITE)
                    self.assertFalse(any(art.get_at((x, y)).a for x in range(18, 27) for y in range(15, 18)))
