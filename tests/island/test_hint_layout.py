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
from battery_quest.island.island_hint import GUIDE_SLOT, TEXT_BOX, TIP_X, WIDE_TEXT, HintVisit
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
                for rect, _ in visit.c.targets:
                    self.assertTrue(visit.bubble.contains(rect))
                    self.assertGreater(rect.left, TEXT_BOX.right)
                    self.assertGreaterEqual(rect.height, 50)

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
        visit = HintVisit(c, GUIDE, "Hint", pages)
        for box in (TEXT_BOX, WIDE_TEXT):
            visit.wide = box is WIDE_TEXT
            self.assertTrue(all(not rect.colliderect(box) for rect in visit.controls))
            for visit.page, line in enumerate(pages):
                with self.subTest(line=line, wide=visit.wide), patch.object(c, "text", wraps=c.text) as draw:
                    c.targets.clear()
                    visit.dialogue()
                    self.assertTrue(draw.called)
                    self.assertEqual(" ".join(call.args[0] for call in draw.call_args_list), line)
                    for call in draw.call_args_list:
                        text, x, y, size = call.args[:4]
                        bounds = pg.Rect((x, y), font(size).size(text))
                        self.assertTrue(box.contains(bounds), bounds)

    def test_two_lines_keep_a_full_question_and_voltage_together(self):
        c = Console(self.screen)
        first = "There is a gap in the path to this button."
        second = "Can you follow the power wire from the 5 V label?"
        line = f"{first} {second}"
        visit = HintVisit(c, GUIDE, "Try it", [line])
        for box, size in ((TEXT_BOX, 22), (WIDE_TEXT, 20)):
            with self.subTest(box=box), patch.object(c, "text", wraps=c.text) as draw:
                visit.page_text(box, size)
                self.assertEqual([call.args[0] for call in draw.call_args_list], [first, second])

    def test_a_long_hint_does_not_strand_a_word_or_split_a_quantity(self):
        c = Console(self.screen)
        line = "Watch the current change as you add another 220 Ω resistor to the same loop in series with the lamp."
        visit = HintVisit(c, GUIDE, "Look", [line])
        for box, size in ((TEXT_BOX, 22), (WIDE_TEXT, 20)):
            with self.subTest(box=box), patch.object(c, "text", wraps=c.text) as draw:
                visit.page_text(box, size)
                rows = [call.args[0] for call in draw.call_args_list]
                self.assertEqual(" ".join(rows), line)
                self.assertEqual(len(rows), 2)
                self.assertTrue(any("220 Ω" in row for row in rows))
                self.assertGreaterEqual(min(len(row.split()) for row in rows), 5)

    def test_page_turn_moves_only_the_words_and_settles_immediately_in_steady_mode(self):
        for reduced in (False, True):
            c = Console(self.screen)
            c.reduced_motion = reduced
            visit = HintVisit(c, GUIDE, "Hint 2", ["Wire both leads.", "Check the lamp."])
            visit.wide = visit.paused = True
            visit.advance(1)

            def sample():
                visit.draw()
                return pg.image.tobytes(self.screen.subsurface(WIDE_TEXT), "RGB")

            first = sample()
            visit.step()
            visit.advance(.06)
            midway = sample()
            visit.advance(.3)
            final = sample()
            self.assertNotEqual(first, midway)
            self.assertEqual(midway == final, reduced)
            visit.step(-1)
            visit.advance(.3)
            self.assertEqual(first, sample())

    def test_leaving_guide_covers_its_raised_pose_at_the_docked_board_edge(self):
        visit = HintVisit(Console(self.screen), triple_t.NAME, "Hint", ("Touch the black probe to C.",))
        visit.advance(.8)
        visit.leave()
        overlap = None
        for _ in range(16):
            visit.advance(.03)
            visit.draw()
            overlap = visit.exit_sprite.clip((0, 0, SIZE[0], visit.floor_top))
            if overlap:
                break
        self.assertTrue(overlap)
        covered = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=overlap.center, button=1)
        visible = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(825, overlap.centery), button=1)
        self.assertTrue(visit.consumes_exit_input(covered))
        self.assertFalse(visit.consumes_exit_input(visible))
