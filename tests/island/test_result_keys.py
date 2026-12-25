"""The keys beneath a result work on the first click, even as the score appears."""

from battery_quest.island.island_results import RESULT_KEYS
from battery_quest.island.island_victory import SCORE_TIME, score_visible
from tests.island.test_board_workspace import BoardWindowFixture, pg


class ResultKeys(BoardWindowFixture):
    def result(self, bay=False):
        if bay:
            g = self.g.bay
            g.choose(1)
            self.frame()
            self.key(pg.K_ESCAPE)
            self.assertFalse(self.g.hint_visit or g.pending_dialogue)
            g.win()
        else:
            g = self.g
            g.begin(0)
            g.complete()
        self.frame(.12)
        return g

    def test_arrows_act_during_the_reveal_and_enter_opens_only_the_selected_preview(self):
        self.app.settings["confirm_entry"] = True
        g = self.result()
        self.assertFalse(score_visible(g))
        self.click(RESULT_KEYS[pg.K_LEFT].center, .01)
        self.assertEqual(g.victory.focus, 1)
        self.assertTrue(score_visible(g))
        self.click(RESULT_KEYS[pg.K_TAB].center, .01)
        self.assertEqual(g.victory.focus, 2)
        self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
        self.assertEqual(g.victory.focus, 1)
        self.click(RESULT_KEYS[pg.K_RIGHT].center)
        self.click(RESULT_KEYS[pg.K_RETURN].center)
        self.assertEqual(g.entry.label, "Level 1")

    def test_skip_uses_the_rendered_label_and_does_not_accept_a_double_click(self):
        self.app.settings["confirm_entry"] = True
        g = self.result()
        self.frame(SCORE_TIME - .15)
        self.assertFalse(score_visible(g))
        self.app.advance(.07)  # The next display update would say Select.
        self.assertTrue(score_visible(g))
        pt = RESULT_KEYS[pg.K_RETURN].center
        self.press(pt)
        self.release(pt)
        self.frame(.05)
        self.click(pt, .05)
        self.assertEqual(g.mode, "win")
        self.assertIsNone(g.entry)
        self.frame(.25)
        self.click(pt)
        self.assertEqual(g.entry.label, "Level 1")

    def test_select_is_immediate_after_a_deliberate_route_change(self):
        self.app.settings["confirm_entry"] = True
        select = RESULT_KEYS[pg.K_RETURN].center
        for pointer, direction in ((False, pg.K_LEFT), (True, pg.K_RIGHT)):
            with self.subTest(pointer=pointer):
                g = self.result()
                self.click(select, .01)
                skipped = g.victory.skipped_at
                self.assertTrue(score_visible(g))
                self.click(RESULT_KEYS[pg.K_UP].center, .01)  # The tutorial has one row.
                self.assertEqual(g.victory.focus, 2)
                self.click(select, .01)
                self.assertEqual(g.mode, "win")
                self.assertIsNone(g.entry)
                if pointer:
                    self.click(RESULT_KEYS[direction].center, .01)
                else:
                    self.key(direction, delay=.01)
                self.key(pg.K_RETURN, delay=.01, repeat=True)
                self.assertEqual(g.mode, "win")
                self.assertIsNone(g.entry)
                self.assertLess(g.c.animation_time - skipped, .25)
                self.press(select)
                self.release(select)
                if direction == pg.K_LEFT:
                    self.assertIsNotNone(g.entry)
                    self.assertEqual((g.entry.label, g.entry.verb), ("Tutorial", "Replay"))
                    self.key(pg.K_ESCAPE)
                    self.assertIsNone(g.entry)
                else:
                    self.assertEqual((g.mode, g.focus), ("map", 1))
                    self.assertIsNone(g.entry)

    def test_single_row_end_feedback_and_esc_are_available_in_both_motion_settings(self):
        for still in (False, True):
            self.app.canvas.reduced_motion = still
            g = self.result()
            rect = RESULT_KEYS[pg.K_UP]
            self.click(rect.center, .01)
            self.assertEqual((g.victory.focus, g.victory.keys.notice), (2, "1 row"))
            frames = set()
            for _ in range(9):
                frames.add(pg.image.tobytes(g.c.screen.subsurface(rect), "RGB"))
                self.frame(.03)
            if still:
                self.assertEqual(len(frames), 1)
            else:
                self.assertGreater(len(frames), 3)
            self.click(RESULT_KEYS[pg.K_ESCAPE].center)
            self.assertEqual(g.mode, "map")

    def test_meter_bay_returns_to_the_same_column_and_protects_the_new_map(self):
        g = self.result(bay=True)
        self.click(RESULT_KEYS[pg.K_LEFT].center)
        self.click(RESULT_KEYS[pg.K_DOWN].center)
        self.assertEqual(g.victory.focus, 3)
        self.click(RESULT_KEYS[pg.K_UP].center)
        self.assertEqual(g.victory.focus, 1)
        self.key(pg.K_RIGHT, repeat=True)
        self.key(pg.K_RETURN, mod=pg.KMOD_CTRL)
        self.assertEqual(g.victory.focus, 1)
        pt = RESULT_KEYS[pg.K_ESCAPE].center
        self.click(pt, .01)
        self.click(pt, .01)
        self.assertEqual((self.g.mode, self.g.world), ("map", 3))
        self.assertIsNone(self.g.entry)
