"""Read all six stop signs without opening a station or losing a draft."""

import unittest
from unittest.mock import patch

from battery_quest.common.console import font
from battery_quest.island import workshop, workshop_yard as yard, yard_preview as preview
from tests.island import test_fpga_entry as entry


pg = entry.pg


class YardSigns(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entry.FPGAEntry.setUpClass()
        cls.addClassCleanup(entry.FPGAEntry.doClassCleanups)

    def setUp(self):
        run = self.run_game = entry.FPGAEntry()
        self.addCleanup(run.doCleanups)
        run.setUp()
        self.frame, self.key, self.click = run.frame, run.key, run.click
        self.frame(.5)
        self.key(pg.K_f)
        self.frame(.5)
        self.key(pg.K_w)
        self.frame(.5)
        self.y = run.game.deck.workshop
        self.c = run.game.c

    def move(self, pos):
        self.run_game.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(1, 1), buttons=(0, 0, 0)))

    def test_crossing_to_help_and_visit_preserves_the_chosen_station(self):
        for button in (workshop.HELP, workshop.GO):
            for step in range(1, 21):
                point = pg.Vector2(yard.HOUSES[0].center).lerp(button.center, step / 20)
                self.move(tuple(point))
                self.frame(.025)
            self.frame(.2)
            self.assertEqual(self.y.focus, 0)
            self.click(button.center)
            if button == workshop.HELP:
                self.assertEqual(self.y.clue, 1)
        self.assertIsInstance(self.y.board, workshop.Swap)

    def test_dwell_uses_the_right_title_and_keyboard_and_click_can_preempt_it(self):
        self.move(yard.STOPS[5].center)
        self.frame(.07)
        self.key(pg.K_RIGHT)
        self.frame(.25)
        self.assertEqual(self.y.focus, 1)
        self.move(yard.HOUSES[2].center)
        with patch.object(preview, "draw", wraps=preview.draw) as painted:
            self.frame(.16)
        self.assertEqual(painted.call_args.args[1:4], (2, "Fix the display", 0))
        self.move(yard.HOUSES[3].center)
        self.click(yard.STOPS[4].center)
        self.frame(.3)
        self.assertIsInstance(self.y.board, workshop.Tower)
        self.key(pg.K_ESCAPE)
        self.frame(.3)
        self.assertEqual(self.y.focus, 4)

    def test_an_interrupted_hover_cannot_take_over_the_next_visit(self):
        app = self.run_game.app
        self.key(pg.K_h)
        for reason in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST, pg.K_F10):
            with self.subTest(reason=reason):
                self.move(yard.HOUSES[4].center)
                self.frame(.07)
                if reason == pg.K_F10:
                    self.key(pg.K_F10)
                    self.assertTrue(app.settings_open)
                    self.move(workshop.GO.center)
                    self.frame(.3)
                    self.key(pg.K_ESCAPE)
                    self.assertFalse(app.settings_open)
                else:
                    app.event(pg.event.Event(reason))
                self.frame(.3)
                self.assertEqual((self.y.focus, self.y.clue), (0, 1))
        self.key(pg.K_RETURN)
        self.assertIsInstance(self.y.board, workshop.Swap)
        self.frame()
        self.key(pg.K_ESCAPE)
        self.frame()
        self.move(yard.HOUSES[4].center)
        self.frame(.2)
        self.assertEqual(self.y.focus, 4)

    def test_larger_names_and_clues_fit_at_full_size_including_after_all_badges(self):
        for i, (station, sign) in enumerate(zip(workshop.STATIONS, yard.STOPS, strict=True)):
            if i:
                self.assertGreaterEqual(sign.left - yard.STOPS[i - 1].right, 16)
            with patch.object(yard, "center", wraps=yard.center) as center:
                yard._sign_button(self.c, sign, i, station.title, True, lambda: None)
            key, *lines = center.call_args_list
            self.assertEqual(key.args[1], i + 1)
            self.assertEqual(" ".join(call.args[1] for call in lines), station.title)
            for call in lines:
                text, pos, size = call.args[1:4]
                self.assertGreaterEqual(size, 25)
                width = font(size).size(text)[0]
                self.assertGreaterEqual(pos[0] - width / 2, sign.left + 50)
                self.assertLessEqual(pos[0] + width / 2, sign.right - 8)
            for complete in (False, True):
                for page, line in enumerate(yard.guide(i, complete)[1]):
                    with patch.object(self.c, "text", wraps=self.c.text) as letters:
                        preview.draw(self.c, i, station.title, page, line, 2, True, self.y.reveal)
                    rows = [a.args for a in letters.call_args_list if a.args[2] >= preview.BODY.top]
                    self.assertEqual(" ".join(row[0] for row in rows), line)
                    for text, x, y, size, *_ in rows:
                        self.assertGreaterEqual(size, 25)
                        self.assertTrue(preview.BODY.contains(pg.Rect((x, y), font(size).size(text))))

    def test_all_previews_are_unscored_and_motion_is_optional(self):
        self.key(pg.K_2)
        self.frame()
        self.key(pg.K_2)
        board = self.y.board
        original = board.draft, board.active, tuple(board.route)
        self.key(pg.K_ESCAPE)
        self.frame(.4)
        self.key(pg.K_LEFT)
        self.frame(.03)
        self.click(preview.PANEL.center)
        self.assertTrue(self.y.revealed)
        self.key(pg.K_h)
        self.frame(.03)
        self.key(pg.K_SPACE)
        self.assertTrue(self.y.revealed)
        self.key(pg.K_h)
        self.key(pg.K_h)

        def picture(delay):
            self.frame(delay)
            return pg.image.tobytes(self.c.screen.subsurface(preview.PANEL), "RGB")

        for steady in (False, True):
            self.run_game.app.settings["reduced_motion"] = self.c.reduced_motion = steady
            scenes = set()
            for i in range(6):
                for page in range(3):
                    self.assertEqual((self.y.focus, self.y.clue), (i, page))
                    early = picture(.37)
                    later = picture(1.8)
                    scenes.add(later)
                    if steady:
                        self.assertEqual(early, later)
                        self.assertNotIn(preview.BUBBLE, [r for r, _ in self.c.targets])
                    elif page == 0:
                        self.assertNotEqual(early, later)
                    self.click(workshop.HELP.center)
                self.key(pg.K_RIGHT)
            self.assertGreaterEqual(len(scenes), 15)
        self.assertEqual(self.y.boards, {workshop.STATIONS[1].key: board})
        self.assertEqual((board.draft, board.active, tuple(board.route)), original)
        self.assertTrue(board.dirty)
        self.assertFalse(self.y.path.exists())
