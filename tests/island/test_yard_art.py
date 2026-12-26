"""Preserve the animated shop signs' footprints and still poses."""

import unittest

import pygame as pg

from battery_quest.island.yard_art import shop_sign


def paint(index, age=None):
    scene = pg.Surface((376, 136), pg.SRCALPHA)
    shop_sign(scene, 116, index, age)
    return scene


class YardArt(unittest.TestCase):
    def test_each_sign_has_a_distinct_still_pose_above_the_door(self):
        stills = set()
        for i in range(4):
            with self.subTest(sign=i):
                face = paint(i)
                self.assertEqual(face.get_bounding_rect(), pg.Rect(103, 29, 27, 29))
                still = pg.image.tobytes(face, "RGBA")
                self.assertEqual(still, pg.image.tobytes(paint(i), "RGBA"))
                stills.add(still)
        self.assertEqual(len(stills), 4)

    def test_motion_changes_the_sign_without_moving_its_frame(self):
        for i in range(4):
            with self.subTest(sign=i):
                first, later = paint(i, 0), paint(i, .72)
                self.assertEqual(first.get_bounding_rect(), later.get_bounding_rect())
                self.assertNotEqual(pg.image.tobytes(first, "RGBA"), pg.image.tobytes(later, "RGBA"))

    def test_seven_segment_display_cycles_four_distinct_digits(self):
        cycle = [pg.image.tobytes(paint(2, digit * .58 + .05), "RGBA") for digit in range(5)]
        self.assertEqual(len(set(cycle[:4])), 4)
        self.assertEqual(cycle[4], cycle[0])
