"""Check the elephant's sprite orientations, walking space and contact gestures."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, Console
from battery_quest.island import island_elephant as elephant


class ElephantChecks(unittest.TestCase):
    """Measure the actual rendered guide on a transparent game canvas."""

    @classmethod
    def setUpClass(cls):
        """Provide a display format for the atlas and an offscreen drawing canvas."""
        pg.init()
        cls.addClassCleanup(pg.quit)
        pg.display.set_mode(SIZE)
        cls.canvas = pg.Surface(SIZE, pg.SRCALPHA)

    def setUp(self):
        """Isolate each scene's pixel bounds from previous frames."""
        self.canvas.fill(0)
        self.c = Console(self.canvas)

    def test_each_pose_mirrors_and_preserves_height(self):
        """Compare both directions and confirm each action has distinct artwork."""
        images = set()
        for pose in (elephant.IDLE, elephant.POINT, elephant.LEAP, elephant.STEP):
            right = elephant.sprite(pose, 150)
            left = elephant.sprite(pose, 150, False)
            self.assertEqual(right.get_height(), 150)
            mirror = pg.transform.flip(left, True, False)
            self.assertEqual(pg.image.tobytes(right, "RGBA"), pg.image.tobytes(mirror, "RGBA"))
            images.add(pg.image.tobytes(right, "RGBA"))
        self.assertEqual(len(images), 4)

    def test_hint_steps_stay_clear_of_the_breadboard(self):
        """Keep all walking, speaking and resting frames in the hint lane."""
        steps = set()
        for distance in range(0, 297, 8):
            for walking, talking in ((True, False), (False, True), (False, False)):
                for right in (False, True):
                    frame, lift = elephant.hint_pose(1.5, distance, walking, right, talking)
                    self.assertLessEqual(frame.get_width(), 235)
                    self.assertLessEqual(frame.get_height(), 150)
                    self.assertGreater(761 - lift - frame.get_height(), 608)
                    if walking:
                        steps.add(lift)
        self.assertGreater(len(steps), 1)

    def test_story_stays_inside_canvas_and_clear_of_dialogue(self):
        """Keep the trunk beside the speech bubble on each side of the pier."""
        for stop in (248, 281, 314):
            for right in (False, True):
                for walking, talking in ((True, False), (False, True), (False, False)):
                    self.canvas.fill(0)
                    x = stop if right else SIZE[0] - stop
                    elephant.entrance(self.c, x, 2, stop + 118, walking, right, talking)
                    bounds = self.canvas.get_bounding_rect(128)
                    self.assertLessEqual(bounds.w, 415)
                    if right:
                        self.assertGreater(bounds.left, 0)
                        self.assertLess(bounds.right, 470)
                    else:
                        self.assertLess(bounds.right, SIZE[0])
                        self.assertGreater(bounds.left, 810)

    def test_trunk_points_at_ring_and_steps_aside(self):
        """Leave each pin unobstructed and hide the guide when the cursor reaches it."""
        for x in (45, 880):
            self.canvas.fill(0)
            elephant.point_at(self.c, (x, 350), 0, (-1, -1))
            rect = self.canvas.get_bounding_rect(128)
            self.assertGreater(rect.w, 150)
            gap = rect.left - x if x < 470 else x - rect.right
            self.assertTrue(23 <= gap <= 33)
            tip = rect.left + 5 if x < 470 else rect.right - 5
            self.assertGreater(self.canvas.get_at((tip, 350)).a, 127)
            self.canvas.fill(0)
            elephant.point_at(self.c, (x, 350), 0, rect.center)
            self.assertEqual(self.canvas.get_bounding_rect().width, 0)

    def test_reduced_motion_freezes_portrait_and_star_jump(self):
        """Honor reduced motion while retaining a visible guide at both sizes."""
        self.c.reduced_motion = True
        frames = []
        for t in (0, 1):
            self.canvas.fill(0)
            elephant.portrait(self.c, 1113, 263, 162, t, right=False)
            self.assertTrue(160 <= self.canvas.get_bounding_rect().width <= 240)
            elephant.celebrate(self.c, 49 * t)
            frames.append(pg.image.tobytes(self.canvas, "RGBA"))
        self.assertEqual(*frames)
