"""Replay real shared-edge transfers without clocking or dispatching the live parcels."""

import unittest
from unittest.mock import patch

from battery_quest.island import parcel_replay as replay, workshop, workshop_shift as shift
from tests.island import test_fpga_entry as entry

pg = entry.pg


class ParcelJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entry.FPGAEntry.setUpClass()
        cls.addClassCleanup(entry.FPGAEntry.doClassCleanups)

    def setUp(self):
        r = self.r = entry.FPGAEntry()
        self.addCleanup(r.doCleanups)
        r.setUp()
        self.key, self.click, self.frame = r.key, r.click, r.frame
        self.frame(.6)
        for key in (pg.K_f, pg.K_w, pg.K_4):
            self.key(key)
            self.frame(.6)
        self.yard = r.game.deck.workshop
        self.board = self.yard.board

    def live(self):
        b, y = self.board, self.yard
        return (b.serial, b.saved, b.ferry, b.history, b.ticks, b.last_send, b.sent.copy(), b.finished_in,
                b.action, y.started, y.clue, y.revealed, y.badges.copy(), y.reward_at, y.unsaved,
                y.path.read_bytes() if y.path.exists() else None, self.r.map_state())

    def test_hidden_edges_repeated_values_and_queued_clicks(self):
        b, y = self.board, self.yard
        self.key(pg.K_v)
        self.assertIsNone(y.replay)
        self.key(pg.K_1)
        for _ in range(7):
            self.key(pg.K_t)
        self.frame(.5)
        shown = y.shown_capture
        self.key(pg.K_t)
        self.assertEqual(b.last_tick, shown)
        self.assertIsNot(b.last_tick, shown)
        self.key(pg.K_v)
        self.click(workshop.REPLAY.center)
        self.assertIsNone(y.replay)

        self.key(pg.K_0)
        self.key(pg.K_h)
        self.key(pg.K_SPACE)
        self.frame(.5)
        before = self.live()
        self.click(workshop.REPLAY.center)
        p = y.replay
        self.key(pg.K_ESCAPE)
        self.key(pg.K_LEFT)
        self.click(shift.SEND.center)
        self.frame(.5)
        self.assertEqual(self.r.app.transition.scene, ("fpga", replay.ParcelReplay.scene))
        self.assertEqual((p.first, p.step, p.edge.serial, b.serial), (5, 3, 1, 0))
        self.assertEqual(p.history, (shift.Transfer(1, 7, 7),) * 4)
        self.key(pg.K_LEFT, repeat=True)
        self.key(pg.K_LEFT, mod=pg.KMOD_CTRL)
        self.assertEqual(p.step, 3)
        self.click(replay.TABS[0].center)
        self.click(replay.BEFORE[0].center)
        self.click(replay.AFTER[2].center)
        self.assertEqual((p.step, p.tag), (0, None))
        self.frame()
        self.click(replay.AFTER[0].center)
        for i in range(4):
            self.frame()
            self.assertEqual((p.step, p.source, p.tag), (i, i, 0))
            self.assertIs(p.edge, p.history[i])
            self.assertIn(replay.SLOTS[i], p.explain()[1])
            self.key(pg.K_RIGHT)
        self.assertEqual(p.step, 3)
        self.click(replay.BEFORE[0].center)
        self.key(pg.K_LEFT)
        self.assertLess(p.source, 0)
        self.assertIn("hasn't arrived", p.explain()[1])
        self.frame()
        self.click(replay.AFTER[3].center)
        self.key(pg.K_RIGHT)
        self.assertIn("already left", p.explain()[1])
        self.key(pg.K_TAB)
        self.assertEqual(p.source, 0)
        self.key(pg.K_c)
        self.assertIsNone(p.tag)
        for code in (pg.K_r, pg.K_t, pg.K_1, pg.K_b, pg.K_p, pg.K_SPACE):
            self.key(code)
        self.assertTrue(p.revealed)
        self.assertEqual(self.live(), before)
        self.key(pg.K_v)
        self.click(shift.TICK.center)
        self.key(pg.K_t)
        self.frame(.5)
        self.assertIsNone(y.replay)
        self.assertEqual(self.live(), before)
        self.key(pg.K_t)
        self.assertEqual((b.saved, b.ticks), (3, 9))

    def test_relative_buttons_stay_with_their_painted_tick_after_a_tab_jump(self):
        for _ in range(5):
            self.key(pg.K_t)
        self.frame()
        self.key(pg.K_v)
        self.frame(.5)
        p = self.yard.replay
        self.assertEqual((p.first, p.step), (2, 3))
        for step, stale in ((0, replay.PREV), (3, replay.NEXT), (1, replay.AGAIN)):
            self.click(replay.TABS[step].center)
            self.key(pg.K_SPACE)
            self.click(stale.center)
            self.assertEqual((p.step, p.revealed), (step, True))
            self.frame(.25)
        self.click(replay.NEXT.center)
        self.assertEqual((p.step, p.revealed), (2, False))
        self.key(pg.K_LEFT)
        self.key(pg.K_LEFT)
        self.assertEqual(p.step, 0)

    def test_every_rendered_snapshot_uses_the_recorded_bits_and_exit(self):
        b = self.board
        for old in range(8):
            for serial in (0, 1):
                for bit in (*reversed(shift.bits(old)), serial):
                    self.key(pg.K_0 + bit)
                    self.key(pg.K_t)
                self.key(pg.K_1 - serial)
                self.frame()
                self.key(pg.K_v)
                self.frame()
                page = self.yard.replay
                self.assertEqual((page.edge.before, page.edge.serial), (old, serial))
                with patch.object(replay, "dock", wraps=replay.dock) as dock:
                    self.frame()
                boxes = {args[1].center: args[3] for args, _ in dock.call_args_list}
                expected = (serial, *shift.bits(old))
                for row in (replay.BEFORE, replay.AFTER):
                    self.assertEqual(tuple(boxes[r.center] for r in row), expected)
                self.assertEqual(b.saved, serial * 4 + old // 2)
                self.key(pg.K_ESCAPE)
                self.frame()

    def test_replay_motion_is_optional_and_again_never_reissues_a_tick(self):
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.frame(.6)
        before = self.live()
        self.key(pg.K_v)
        self.frame(.6)
        c, p = self.r.game.c, self.yard.replay
        for rect in (replay.PREV, replay.NEXT, *replay.TABS[1:]):
            self.assertFalse(any(box.colliderect(rect) for box, _ in c.targets))
        for steady in (False, True):
            self.r.app.settings["reduced_motion"] = c.reduced_motion = steady
            self.click(replay.BEFORE[1].center)
            self.key(pg.K_SPACE)
            self.frame(.6)
            since = p.since
            self.click(replay.PREV.center)
            self.click(replay.NEXT.center)
            self.assertEqual((p.since, p.revealed), (since, True))
            self.click(replay.AGAIN.center)
            self.assertEqual((p.source, p.revealed), (1, False))

            def pixels(dt):
                self.frame(dt)
                return pg.image.tobytes(c.screen.subsurface((80, 310, 1120, 122)), "RGB")

            self.assertEqual(pixels(.13) == pixels(.65), steady)
            self.assertEqual(self.live(), before)
