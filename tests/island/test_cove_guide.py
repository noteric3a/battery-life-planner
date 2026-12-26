"""Guard the guide handoff when changing islands or crossing into Memory Point."""

import os
import tempfile
import unittest
from functools import cache
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, Console, font
from battery_quest.common.wiring import hole
from battery_quest.island import island_dancer
from battery_quest.island import island_scenery as scenery
from battery_quest.island.campaign import Campaign
from battery_quest.island.island_hint import LEAVE_HELP
from battery_quest.island.island_route import COVE, LAGOON, MEMORY, PIER_LABS

BALLERINA = "Ballerina Coppachina"
SHARK = "Tralalero Tralala"
ELEPHANT = "Strawberry Elephant"
TRIPLE_T = "Triple T"
NAMES = {
    word.casefold() for name in (BALLERINA, SHARK, ELEPHANT, TRIPLE_T) for word in (name, *name.split())
}


class CoveGuideChecks(unittest.TestCase):
    """Verify which guide appears as the player crosses regions."""

    @classmethod
    def setUpClass(cls):
        """Initialize the shared display and drop fonts from earlier Pygame sessions."""
        pg.init()
        font.cache_clear()
        cls.screen = pg.display.set_mode(SIZE)

    @classmethod
    def tearDownClass(cls):
        """Release cached fonts before shutting down the test display."""
        font.cache_clear()
        pg.quit()

    def setUp(self):
        """Start an isolated campaign with still frames for repeatable comparisons."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.game = Campaign(Console(self.screen), temp.name, lambda: None)
        self.game.c.reduced_motion = True

    def assert_guide(self, expected):
        """Check that the visible name belongs only to the expected island guide."""
        # Capture the rendered strings, including centered labels and split names.
        labels = []

        @cache
        def record_font(size, pixel=False):
            """Wrap the real typeface to observe names without changing text rendering."""
            face = font(size, pixel)

            def render(text, *args):
                """Collect guide names as they are painted and return the original text image."""
                if str(text).casefold() in NAMES:
                    labels.append(text.casefold())
                return face.render(text, *args)

            return Mock(wraps=face, render=render)

        with (
            patch("battery_quest.common.console.font", record_font),
            patch("battery_quest.island.island_art.font", record_font),
            patch.object(island_dancer, "sprite", wraps=island_dancer.sprite) as dancer,
        ):
            self.game.draw()
        self.assertEqual(dancer.called, expected == BALLERINA, self.game.mode)
        if self.game.mode == "play" and self.game.indication and expected == BALLERINA:
            self.assertIn(island_dancer.POINT, [call.args[0] for call in dancer.call_args_list])
        # The nameplate must follow the level even if the player browsed another island.
        self.assertEqual(set(" ".join(labels).split()), set(expected.casefold().split()), self.game.mode)

    def test_map_guide_tracks_the_selected_island(self):
        """Switch islands repeatedly to catch a stale guide on the map."""
        g = self.game
        for island, name in ((0, SHARK), (2, BALLERINA), (1, ELEPHANT), (2, BALLERINA), (3, TRIPLE_T)):
            with self.subTest(island=island):
                g.visit(island)
                self.assert_guide(name)

    def test_datasheet_tick_reads_latest_input_even_before_redraw(self):
        """Change data and clock it in one frame without affecting the player's circuit."""
        g = self.game
        g.begin(20)
        g.teach()
        g.datasheet()

        def click(x, y):
            """Send a press without redrawing so input order can be tested within a frame."""
            g.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(x, y), button=1))

        g.draw()
        click(240, 384)  # Select the first flip-flop.
        self.assertEqual(g.sheet_module.pins, ("D0", "Q0"))
        for expected in (1, 0, 1):
            g.draw()
            click(633, 497)  # Toggle D and Tick in the same frame.
            self.assertEqual(g.pin_stored, 1 - expected)
            click(504, 497)
            self.assertEqual((g.pin_setting, g.pin_stored), (expected, expected))

        g.draw()
        click(240, 456)  # Old controls must not act on the second flip-flop.
        click(633, 497)
        click(504, 497)
        self.assertEqual(g.sheet_module.pins, ("D1", "Q1"))
        self.assertEqual((g.pin_setting, g.pin_stored), (0, 0))
        self.assertFalse(any(g.example.bits.values()) or any(g.bits.values()))

    def test_lighthouse_wiring_pages_share_one_hint_and_can_be_reviewed_after_restart(self):
        """Review a multi-page hint after resuming and charge only for newly opened hints."""
        g = self.game
        g.begin(20)

        def click(x, y):
            """Refresh the current dialogue targets before pressing one of its controls."""
            g.draw()
            g.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(x, y), button=1))

        click(1080, 484)
        self.assertEqual(len(g.hint_visit.lines), 1)
        first = g.hint_visit
        self.assertTrue(first.paused)
        click(1140, 50)  # Studying the board with reduced motion keeps the hint open.
        self.assertIs(g.hint_visit, first)
        click(*first.controls[2].center)  # Done
        self.assertIsNone(g.hint_visit)
        click(1080, 484)
        pages = g.hint_visit.lines
        self.assertEqual(len(pages), 5)
        self.assertEqual(pages[0], "Connect PWR and each gate + to red. Connect each gate − to blue.")
        for i in range(len(pages)):
            self.assertEqual(g.hint_visit.page, i)
            click(1118, 720)
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.speech(), pages[0])
        self.assertEqual((g.hints, g.rating), (2, 1))

        g = Campaign(Console(self.screen), g.path.parent, lambda: None)
        g.begin(20)
        self.assertTrue(g.drafts.restore(g))
        for text in pages:
            self.assertEqual(g.speech(), text)
            click(893, 747)
        self.assertEqual(g.speech(), g.level.dialogue)
        click(41, 747)
        self.assertEqual(g.speech(), pages[-1])
        g = Campaign(Console(self.screen), g.path.parent, lambda: None)
        g.begin(20)
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual(g.speech(), pages[-1])
        click(1080, 484)
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.hint_visit.lines, pages)
        click(1140, 50)  # The new console has motion on. Finish the entrance.
        self.assertEqual(g.hint_visit.lines, pages)
        click(*LEAVE_HELP.center)
        g.advance(1)
        self.assertIsNone(g.hint_visit)
        self.assertEqual((g.hints, g.rating), (2, 1))

    def test_lesson_scenery_follows_the_stop_and_respects_reduced_motion(self):
        """Check the lesson backdrop against the stop and freeze it under reduced motion."""
        g = self.game
        g.visit(3)
        for level, coast in (
            (0, scenery.PIER),
            (8, scenery.LAGOON),
            (15, scenery.COVE),
            (18, scenery.POINT),
            (25, scenery.PIER),
            (37, scenery.LAGOON),
            (38, scenery.COVE),
            (45, scenery.POINT),
        ):
            with self.subTest(level=level):
                g.begin(level)
                g.teach()
                g.draw()
                self.assertEqual(g.coast, coast)
                self.assertEqual(self.screen.get_at((30, 30)), scenery.seascape(coast).get_at((30, 30)))
                before = hash(pg.image.tobytes(self.screen, "RGB"))
                g.advance(1.2)
                g.draw()
                self.assertEqual(hash(pg.image.tobytes(self.screen, "RGB")), before)

    def test_guide_follows_level_even_when_entered_from_another_map(self):
        """Enter levels from a different island and check that the local guide appears."""
        g = self.game
        for level in (*LAGOON, *COVE, *MEMORY, PIER_LABS[0]):
            with self.subTest(level=level):
                expected = BALLERINA if level in COVE + MEMORY else ELEPHANT if level in LAGOON else SHARK
                g.begin(level)
                self.assert_guide(expected)
                g.tell()
                self.assert_guide(expected)
                g.teach()
                self.assert_guide(expected)
                g.back()
                g.hint()
                self.assert_guide(expected)
                g.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE))
                if level == 20:
                    g.tell(kind="finale")
                    self.assert_guide(BALLERINA)

    def test_pointer_and_victory_art_change_at_chip_cove(self):
        """Compare guide artwork in fault and victory scenes across chapter boundaries."""
        g = self.game

        def victory():
            """Fingerprint the mascot area without including the rest of the results screen."""
            # Compare the same area of the pier after the stars have landed.
            return hash(pg.image.tobytes(self.screen.subsurface((10, 365, 300, 290)), "RGB"))

        def portraits(level):
            """Exercise both the fault pointer and the victory portrait for a given stop."""
            g.begin(level)
            g.indicate(hole(0, 5, 3), "Here")
            self.assert_guide(
                BALLERINA if level in COVE + MEMORY else ELEPHANT if level in LAGOON else SHARK
            )
            g.draw_win()
            return victory()

        lagoon = portraits(14)
        cove = portraits(15)
        self.assertNotEqual(lagoon, cove)
        self.assertEqual(cove, portraits(20))
        self.assertEqual(lagoon, portraits(37))
        self.assertEqual(cove, portraits(45))
        # Meter Bay also has a level 15 and shares the victory renderer.
        g.bay.best = dict.fromkeys(range(1, 15), 3)
        g.bay.choose(15)
        self.assert_guide(TRIPLE_T)
        g.bay.draw_win()
        self.assertNotIn(victory(), (lagoon, cove, portraits(1)))

    def test_pointer_reverses_direction_and_leaves_the_contact_clear(self):
        """Keep the highlighted socket unobstructed when the guide switches sides."""
        c = self.game.c
        for x, side in ((215, 1), (780, -1)):
            with self.subTest(x=x):
                c.screen.fill("black")
                island_dancer.point_at(c, (x, 300), 0, (-1, -1))
                area = pg.Rect(x if side == 1 else x - 150, 200, 150, 220)
                drawn = pg.image.tobytes(c.screen.subsurface(area), "RGB")
                self.assertTrue(any(drawn))
                self.assertEqual(c.screen.get_at((x, 300)), pg.Color("black"))
                c.screen.fill("black")
                island_dancer.point_at(c, (x, 300), 0, (x + 70 * side, 300))
                self.assertFalse(any(pg.image.tobytes(c.screen.subsurface(area), "RGB")))

    def test_dance_respects_reduced_motion(self):
        """Compare timed frames and pose selections with and without reduced motion."""
        g = self.game
        g.begin(15)
        g.tell()

        def scene(seconds):
            """Capture the rendered scene at a specified point in the dance."""
            g.time = seconds
            g.draw()
            return pg.image.tobytes(self.screen, "RGB")

        self.assertEqual(scene(0.7), scene(1.6))
        g.c.reduced_motion = False
        with patch.object(island_dancer, "sprite", wraps=island_dancer.sprite) as poses:
            self.assertNotEqual(scene(0.7), scene(1.6))
            self.assertEqual(
                [call.args[0] for call in poses.call_args_list], [island_dancer.LEAP, island_dancer.POINT]
            )
