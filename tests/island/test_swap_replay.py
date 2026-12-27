"""The Swap replay reads one completed Tick without advancing the station or its badges."""

import unittest
from unittest.mock import patch

from battery_quest.island import signal_deck, swap_replay as replay, workshop, workshop_swap as swap
from tests.island import test_fpga_entry as entry

pg = entry.pg


class ReplayJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entry.FPGAEntry.setUpClass()
        cls.addClassCleanup(entry.FPGAEntry.doClassCleanups)

    def setUp(self):
        r = self.r = entry.FPGAEntry()
        self.addCleanup(r.doCleanups)
        r.setUp()
        self.key, self.click, self.frame = r.key, r.click, r.frame
        self.frame(.5)
        for code in (pg.K_f, pg.K_w, pg.K_1):
            self.key(code)
            self.frame(.5)
        self.yard = r.game.deck.workshop
        self.station = self.yard.board

    def state(self):
        y, b = self.yard, self.station
        return (b.saved, b.prediction, b.last, b.action, b.correct_starts.copy(), y.started,
                y.clue, y.revealed, y.reward_at, y.badges.copy(), y.unsaved,
                y.path.read_bytes() if y.path.exists() else None, self.r.map_state())

    def test_only_a_visible_capture_can_open_and_queued_input_stays_with_its_page(self):
        y, b = self.yard, self.station
        self.key(pg.K_v)
        self.assertIsNone(y.replay)
        for guess in (pg.K_1, pg.K_4):
            self.key(guess)
            self.key(pg.K_t)
            self.key(pg.K_v)
            self.click(replay.REPLAY.center)
            self.assertIsNone(y.replay)
            self.frame(.4)
        self.assertEqual(b.last, swap.Capture(2, 1, 3))
        self.key(pg.K_3)
        self.key(pg.K_h)
        self.key(pg.K_SPACE)
        self.frame(.4)
        before = self.state()
        self.click(replay.REPLAY.center)
        self.key(pg.K_RIGHT)
        self.key(pg.K_ESCAPE)
        self.click(swap.TICK.center)
        self.frame(.04)
        self.assertEqual(self.r.app.transition.scene, ("fpga", "fpga.swap-replay"))
        self.assertIs(y.replay.capture, b.last)
        self.assertEqual(y.replay.step, 0)
        self.key(pg.K_RIGHT, repeat=True)
        self.key(pg.K_RIGHT, mod=pg.KMOD_CTRL)
        self.assertEqual(y.replay.step, 0)
        for code in (pg.K_t, pg.K_r, pg.K_4):
            self.key(code)
        self.assertFalse(replay.CLOSE.colliderect(signal_deck.RESET))
        point = replay.CLOSE.center
        self.click(point)
        # Interleaved presses on stale controls can't cancel double-click protection.
        self.click(swap.TICK.center)
        self.key(pg.K_t)
        self.key(pg.K_ESCAPE)
        self.frame(.04)
        self.click(point)
        self.assertIsNone(y.replay)
        self.assertIs(y.board, b)
        self.assertEqual(self.state(), before)
        self.key(pg.K_t)
        self.assertEqual(b.last, swap.Capture(1, 2, 2))

    def test_each_rendered_step_uses_the_recorded_word_for_either_start_and_every_guess(self):
        c = self.r.game.c
        self.r.app.settings["reduced_motion"] = c.reduced_motion = True
        for guess in range(4):
            for old, sampled in ((1, 2), (2, 1)):
                self.key(pg.K_1 + guess)
                self.key(pg.K_t)
                self.frame()
                self.key(pg.K_v)
                self.frame()
                page = self.yard.replay
                self.assertEqual(page.capture, swap.Capture(old, sampled, guess))
                before = self.state()
                for step in range(3):
                    with self.subTest(step=step, old=old, guess=guess):
                        self.assertEqual(page.step, step)
                        with patch.object(replay, "center", wraps=replay.center) as labels:
                            self.frame()
                        drawn = {args[2]: args[1] for args, _ in labels.call_args_list}
                        for i, chip in replay.CHIPS.items():
                            x = chip.right - 56 if i else chip.left + 56
                            self.assertEqual(drawn[x, 326], (old if step < 2 else sampled) >> i & 1)
                            if step < 2:
                                self.assertEqual(drawn[x, 427], old >> (1 - i) & 1)
                            else:
                                self.assertNotIn((x, 427), drawn)
                        self.key(pg.K_RIGHT)
                self.assertEqual((page.step, self.state()), (0, before))
                self.key(pg.K_ESCAPE)
                self.frame()

    def test_focus_works_with_mouse_and_keys_and_pending_guess_survives_a_win(self):
        y = self.yard
        for action in (pg.K_3, pg.K_t, pg.K_2, pg.K_t, pg.K_4):
            self.key(action)
        self.frame(.5)
        self.assertTrue(y.path.exists())
        before = self.state()
        self.key(pg.K_v)
        self.frame(.5)
        page = y.replay
        for rect, source, code, _ in replay.ROUTES:
            self.click(rect.center)
            self.assertEqual(page.focus, source)
            if source is not None:
                self.assertIn(f"Q{source} held {source}", page.explain())
            self.click(replay.STEPS[1].center)
            self.key(code)
            if source is not None:
                self.assertIn(f"D{1-source} gets {source}", page.explain())
            self.key(pg.K_SPACE)
            self.assertTrue(page.revealed)
            self.key(pg.K_KP_ENTER)
            self.assertEqual(page.step, 2)
            self.assertFalse(page.revealed)
            self.key(pg.K_LEFT)
            self.assertEqual(page.step, 1)
            self.frame()
            self.click(replay.PREV.center)
            self.frame()
        self.key(pg.K_v)
        self.click(workshop.GO.center)
        self.frame(.5)
        self.assertIs(y.board, self.station)
        self.assertEqual(self.state(), before)
        self.key(pg.K_r)
        self.frame()
        self.key(pg.K_v)
        self.assertIsNone(y.replay)
        self.assertIsNone(y.board.last)
        self.assertEqual(workshop.read_badges(y.path), {"fpga.swap-edge"})

    def test_live_route_survives_replay_and_disabled_back_keeps_the_first_clue(self):
        y, b = self.yard, self.station
        self.click(swap.CHIPS[1].center)
        self.assertEqual((b.focus, b.saved, b.prediction), (0, 1, None))
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.frame(.5)
        self.assertEqual(b.last, swap.Capture(1, 2, 0))
        self.click(swap.CHIPS[0].center)
        self.key(pg.K_2)
        self.key(pg.K_b, repeat=True)
        self.key(pg.K_c, mod=pg.KMOD_CTRL)
        self.assertEqual((b.focus, b.saved, b.prediction), (1, 2, 1))
        self.key(pg.K_h)
        self.key(pg.K_SPACE)
        self.frame(.5)
        before = self.state()
        self.key(pg.K_v)
        self.frame(.5)
        page = y.replay
        self.key(pg.K_b)
        self.key(pg.K_SPACE)
        since = page.since
        self.frame(.5)
        self.click(replay.PREV.center)
        self.key(pg.K_LEFT)
        self.assertEqual((page.step, page.focus, page.since, page.revealed), (0, 0, since, True))
        self.key(pg.K_ESCAPE)
        self.frame(.5)
        self.assertEqual((b.focus, self.state()), (1, before))
        self.click(swap.BOTH.center)
        self.assertIsNone(b.focus)
        self.key(pg.K_t)
        self.assertEqual((b.last, b.correct_starts), (swap.Capture(2, 1, 1), {2}))

    def test_motion_changes_only_the_drawing_and_freezes_in_reduced_motion(self):
        for key in (pg.K_1, pg.K_t):
            self.key(key)
        self.frame(.6)
        self.key(pg.K_v)
        self.frame(.6)
        before = self.state()
        c = self.r.game.c

        def pixels(delay):
            self.frame(delay)
            return pg.image.tobytes(c.screen.subsurface((75, 258, 1130, 480)), "RGB")

        for steady in (False, True):
            self.r.app.settings["reduced_motion"] = c.reduced_motion = steady
            for button in replay.STEPS:
                self.click(button.center)
                self.key(pg.K_SPACE)
                self.assertEqual(pixels(.14) == pixels(.75), steady)
        self.assertEqual(self.state(), before)
