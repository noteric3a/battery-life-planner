"""Follow one real T edge, then try a prediction without touching the active lap."""

from itertools import product
import unittest

from battery_quest.island import tower_replay as replay, workshop, workshop_tower as tower
from tests.island import test_fpga_entry as entry


pg = entry.pg


class TowerReplayChecks(unittest.TestCase):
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
        for key in (pg.K_f, pg.K_w, pg.K_5):
            self.key(key)
            self.frame(.6)
        self.yard = r.game.deck.workshop
        self.board = self.yard.board

    def live(self):
        b, y = self.board, self.yard
        return (b.q, b.t0, b.t1, tuple(b.route), b.last, b.miss, b.reading, b.restarted, b.done,
                y.started, y.clue, y.revealed, y.badges.copy(), y.reward_at, y.unsaved,
                y.path.read_bytes() if y.path.exists() else None, self.r.map_state())

    def test_new_edges_and_rule_changes_must_be_visible_first(self):
        y = self.yard
        self.key(pg.K_v)
        self.assertIsNone(y.replay)
        self.key(pg.K_t)
        self.frame(.6)
        old = y.shown_capture
        self.key(pg.K_t)
        self.assertEqual(old, self.board.reading)
        self.assertIsNot(old, self.board.reading)
        self.click(workshop.REPLAY.center)
        self.assertIsNone(y.replay)
        self.frame()
        self.key(pg.K_a)
        self.key(pg.K_v)
        self.assertIsNone(y.replay)
        self.frame()
        self.key(pg.K_v)
        self.key(pg.K_ESCAPE)
        self.click(tower.TICK.center)
        self.frame(.6)
        p = y.replay
        self.assertEqual(self.r.app.transition.scene, ("fpga", p.scene))
        self.assertEqual((p.step, p.recorded, p.upcoming), (0, tower.Edge(0, 0, 0), tower.Edge(0, 1, 1)))
        self.click(replay.STEPS[2].center)
        self.key(pg.K_1)
        self.click(replay.NEXT.center)
        self.assertEqual((p.step, p.guess), (2, None))
        self.assertIs(y.replay, p)
        self.frame()
        self.click(replay.STEPS[1].center)
        self.click(replay.MARKS[0].center)
        self.click(replay.PREV.center)
        self.assertEqual((p.step, p.guess), (1, None))
        self.frame()
        self.key(pg.K_ESCAPE)
        self.key(pg.K_t)
        self.assertEqual(self.board.q, 0)
        self.frame()
        self.key(pg.K_r)
        self.frame()
        self.key(pg.K_v)
        self.assertIsNone(y.board.reading)
        self.assertIsNone(y.replay)

    def test_last_tick_strip_keeps_the_same_miss_through_all_clues_and_replay(self):
        for code, miss in ((None, "hold"), (pg.K_b, "skip"), (pg.K_a, "reverse")):
            if code:
                self.key(code)
            self.key(pg.K_t)
            if miss == "reverse":
                self.key(pg.K_t)
            self.frame(.6)
            self.assertEqual(self.board.miss, miss)
            previous = self.board.reading
            for clue in range(3):
                self.assertEqual(self.yard.clue, clue)
                self.assertIs(self.board.reading, previous)
                before = self.live()
                self.click(tower.LAST.center)
                self.key(pg.K_t)
                self.frame(.6)
                self.assertIs(self.yard.replay.recorded, previous.edge)
                self.key(pg.K_ESCAPE)
                self.key(pg.K_t)
                self.frame(.6)
                self.assertEqual(self.live(), before)
                self.key(pg.K_h)
                self.frame(.6)

    def test_click_on_old_strip_cannot_open_an_unseen_recording_or_rule(self):
        self.key(pg.K_t)
        self.frame()
        self.key(pg.K_t)
        self.click(tower.LAST.center)
        self.assertIsNone(self.yard.replay)
        self.frame()
        self.key(pg.K_a)
        self.click(tower.LAST.center)
        self.assertIsNone(self.yard.replay)
        self.frame()
        self.assertNotIn(tower.LAST, [rect for rect, _ in self.r.game.c.targets])
        self.key(pg.K_v)
        self.assertEqual(self.yard.replay.recorded, tower.Edge(0, 0, 0))
        self.assertEqual(self.yard.replay.upcoming, tower.Edge(0, 1, 1))

    def test_rule_edit_preserves_real_old_source_but_predicts_with_current_rule(self):
        b, y = self.board, self.yard
        for key in "abbbtbbb":
            self.key(ord(key))
        self.key(pg.K_h)
        self.key(pg.K_SPACE)
        self.frame(.6)
        self.assertEqual((b.q, b.route, b.last), (3, [3], None))
        before = self.live()
        self.click(workshop.REPLAY.center)
        self.frame(.6)
        p = y.replay
        self.assertEqual((p.recorded, p.source), (tower.Edge(0, 3, 3), 3))
        self.assertIn("NOT Q0", p.explain()[1])
        self.click(replay.NEXT.center)
        self.frame(.6)
        self.assertIn("Both flipped", p.explain()[1])
        self.key(pg.K_RETURN)
        self.frame(.6)
        self.assertEqual((p.upcoming, p.next_source), (tower.Edge(3, 3, 0), 2))
        self.assertIn("changed the rules", p.explain()[1])
        for key in "tabhr":
            self.key(ord(key))
        self.key(pg.K_3, repeat=True)
        self.key(pg.K_3, mod=pg.KMOD_CTRL)
        self.assertIsNone(p.guess)
        for mark in (3, 2, 1):
            self.click(replay.MARKS[mark].center)
            self.frame(.2)
            self.assertEqual(p.explain()[0], "oops")
            self.assertIn("Q0" if mark & 1 else "Q1", p.explain()[1])
        self.key(pg.K_KP0)
        self.frame(.6)
        self.assertEqual(p.explain()[0], "cheer")
        self.assertEqual(self.live(), before)
        self.click(replay.NEXT.center)
        self.frame(.6)
        self.assertIsNone(y.replay)
        self.assertEqual(self.live(), before)
        self.key(pg.K_t)
        self.assertEqual(b.last, p.upcoming)

    def test_predicted_fourth_move_never_earns_the_badge(self):
        for source in (2, 3):
            self.key(pg.K_r)
            self.frame(.6)
            b, y = self.yard.board, self.yard
            for key in "a" + "b" * source + "ttt":
                self.key(ord(key))
            self.frame()
            before = b.q, b.route.copy(), y.badges.copy(), y.path.exists()
            self.key(pg.K_v)
            self.frame()
            self.click(replay.STEPS[2].center)
            self.frame()
            self.key(pg.K_0)
            self.frame()
            self.assertEqual(y.replay.explain()[0], "cheer")
            self.key(pg.K_v)
            self.frame()
            self.assertEqual(before, (b.q, b.route, y.badges, y.path.exists()))
            self.assertFalse(b.done)
            self.key(pg.K_t)
            self.assertTrue(b.done)
            self.frame()
            self.assertEqual(workshop.read_badges(y.path), {y.page})

    def test_flip_tiles_move_together_and_settle_like_reduced_motion(self):
        c = self.r.game.c
        for key in "abbbt":
            self.key(ord(key))
        self.frame(.6)
        self.key(pg.K_v)
        self.frame(.6)

        def pixels():
            return tuple(pg.image.tobytes(c.screen.subsurface((1060, y - 33, 104, 66)), "RGB")
                         for y in (272, 359))

        settled = []
        for steady in (False, True):
            self.r.app.settings["reduced_motion"] = c.reduced_motion = steady
            self.click(replay.STEPS[1].center)
            self.frame(.1)
            mid = pixels()
            self.frame(.6)
            settled.append(pixels())
            for start, end in zip(mid, settled[-1], strict=True):
                self.assertEqual(start == end, steady)
        self.assertEqual(*settled)

    def test_predictions_follow_all_32_starting_cases_and_all_eight_rule_changes(self):
        for q, low, high in product(range(4), range(2), range(4)):
            b = tower.Tower()
            b.q, b.t0, b.t1 = q, low, high
            b.tick()
            recorded = b.last
            for new_low, new_high in product(range(2), range(4)):
                b.t0, b.t1 = new_low, new_high
                b.edit()
                preview = b.reading
                self.assertEqual((preview.edge, preview.source), (recorded, high))
                self.assertEqual(preview.next_source, new_high)
                old = recorded.after
                toggle = (0, 1, old % 2, 1 - old % 2)[new_high]
                expected = ((old // 2 + toggle) % 2) * 2 + (old + new_low) % 2
                self.assertEqual(preview.upcoming, tower.Edge(old, 2 * toggle + new_low, expected))
                self.assertEqual((b.q, b.route), (old, [old]))
