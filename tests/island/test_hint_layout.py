"""Keep guides and controls clear of campaign hints and meter dialogue."""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, Console, font
from battery_quest.island.island_art import GUIDE
from battery_quest.island.island_board import BOARD
from battery_quest.island.island_dancer import NAME
from battery_quest.island.island_elephant import NAME as ELEPHANT
from battery_quest.island.island_hint import ENTER, GUIDE_SLOT, TEXT_BOX, TIP_X, HintVisit, guide_pose
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.meter_bay import triple_t
from battery_quest.meter_bay.bench_lessons import DMM_LESSONS, LABS
from battery_quest.meter_bay.bench_session import Experiment


class HintLayoutTests(unittest.TestCase):
    """Use the game's actual fonts and character sprites for layout checks."""

    @classmethod
    def setUpClass(cls):
        """Create the logical game canvas, including a display for sprite conversions."""
        pg.init()
        font.cache_clear()
        cls.screen = pg.display.set_mode(SIZE)

    @classmethod
    def tearDownClass(cls):
        """Release display-dependent fonts before the next test suite."""
        font.cache_clear()
        pg.quit()

    def test_dialogue_leaves_room_for_the_whole_guide_and_board(self):
        """Drawing the bubble must not overwrite either guide or any board contacts."""
        for guide in (GUIDE, NAME, triple_t.NAME):
            with self.subTest(guide=guide):
                visit = HintVisit(Console(self.screen), guide, "Hint 1", ["Look at the top rail."])
                visit.advance(1)
                with patch.object(visit, "dialogue"):
                    visit.draw()
                protected = (BOARD, GUIDE_SLOT)
                before = [pg.image.tobytes(self.screen.subsurface(r), "RGB") for r in protected]
                visit.dialogue()
                for rect, pixels in zip(protected, before):
                    self.assertEqual(pixels, pg.image.tobytes(self.screen.subsurface(rect), "RGB"))
                self.assertLess(GUIDE_SLOT.right, TIP_X - 6)
                self.assertTrue(all(rect.top > TEXT_BOX.bottom for rect, _ in visit.c.targets))

    def test_each_guide_has_distinct_speaking_and_reaction_frames(self):
        """Make sure the short reactions change the character art in both directions."""
        for guide in (GUIDE, NAME, ELEPHANT, triple_t.NAME):
            for right in (False, True):
                with self.subTest(guide=guide, right=right):
                    frames = [
                        guide_pose(guide, 1.1, 0, False, right, True, expression=expression)[0]
                        for expression in (None, "ponder", "pleased")
                    ]
                    self.assertEqual(len({pg.image.tobytes(frame, "RGBA") for frame in frames}), 3)

    def test_spoken_hint_types_over_a_dimmed_board(self):
        """Check a partial line, the completed line, and the reduced-motion fallback."""
        c = Console(self.screen)
        self.screen.fill("#8acbd2")
        words = "I follow the red jumper to the top rail."
        visit = HintVisit(c, GUIDE, "Hint", (words,))
        visit.advance(ENTER + 0.19)
        with patch.object(c, "text", wraps=c.text) as draw:
            visit.draw()
            prefix = draw.call_args.args[0]
            self.assertTrue(prefix and words.startswith(prefix))
            self.assertNotEqual(prefix, words)
        self.assertLess(self.screen.get_at((600, 200)).r, visit.board.get_at((600, 200)).r)

        visit.advance(2)
        with patch.object(c, "text", wraps=c.text) as draw:
            visit.draw()
            self.assertEqual(draw.call_args.args[0], words)
        c.reduced_motion = True
        visit = HintVisit(c, GUIDE, "Hint", (words,))
        with patch.object(c, "text", wraps=c.text) as draw:
            visit.draw()
            self.assertEqual(draw.call_args.args[0], words)

    def test_each_hint_fits_between_the_name_and_controls(self):
        """Check every hint and meter dialogue line at its rendered font size."""
        pages = [page for level in ALL_LEVELS[1:] for hint in level.hints for page in hint.splitlines()]
        pages.extend(line for lesson in DMM_LESSONS.values() for line in lesson)
        for number, lab in enumerate(LABS, 1):
            pages.append(lab.intro)
            if lab.question:
                pages.append(lab.question.clue)
            for index in range(len(lab.tasks)):
                session = Experiment(number)
                session.index = index
                session.hint()
                pages.extend((session.message, session.task.takeaway))

        c = Console(self.screen)
        c.reduced_motion = True
        visit = HintVisit(c, GUIDE, "Hint", pages)
        for visit.page, line in enumerate(pages):
            with self.subTest(line=line), patch.object(c, "text", wraps=c.text) as draw:
                c.targets.clear()
                visit.dialogue()
                self.assertTrue(draw.called)
                self.assertEqual(" ".join(call.args[0] for call in draw.call_args_list), line)
                for call in draw.call_args_list:
                    text, x, y, size = call.args[:4]
                    bounds = pg.Rect((x, y), font(size).size(text))
                    self.assertTrue(TEXT_BOX.contains(bounds), bounds)
