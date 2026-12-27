"""The guide owns its buttons until the board is visible again."""

from unittest.mock import patch

from battery_quest.common.wiring import TOP_PLUS, hole
from battery_quest.island import guide_buttons
from battery_quest.island.island_hint import EXPLAIN_KEYS, HELP_KEYS, LEAVE_HELP, STRIP_DONE, STRIP_ZOOM, TURN_HELP
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui


class GuideButtons(BoardWindowFixture):
    def help(self):
        self.key(pg.K_F4)
        self.use(ui.HELP_BUTTON.center, delay=.85)
        self.assertIsNotNone(self.g.hint_visit)
        return self.g.hint_visit

    def saved(self):
        g = self.g
        return g.snapshot(), g.start, g.view.crop.copy(), g.hints, g.past[:], g.future[:], g.drafts.path.read_bytes()

    def test_larger_actions_stay_inside_a_single_fixed_target(self):
        c = self.g.c
        for close, back, forward in (EXPLAIN_KEYS, HELP_KEYS, (*HELP_KEYS[:2], TURN_HELP)):
            keys = ((back, "Back"), (forward, "Next"), (forward, "Done"))
            if close == EXPLAIN_KEYS[0]:
                keys += ((close, "Close"), (STRIP_ZOOM, "Zoom"), (STRIP_ZOOM, "Board"), (STRIP_DONE, "Done"))
            else:
                keys += ((close, "Pause"), (close, "Resume"), (LEAVE_HELP, "Close"))
            for rect, label in keys:
                with self.subTest(label=label, rect=rect):
                    images = guide_buttons.artwork(label, rect.w)
                    action = images[0] if len(images) == 1 else images[1]
                    self.assertGreaterEqual(action.get_bounding_rect().h, 28 if rect.w >= 260 else 21)
                    for steady in (False, True):
                        c.reduced_motion = steady
                        c.targets.clear()
                        c.screen.fill("#e800e8")
                        c.press_point, c.press_age = rect.center, .03
                        guide_buttons.draw(c, rect, label, self.fail)
                        self.assertEqual(c.targets, [(rect, self.fail)])
                        # No labels or press flashes may cross a bevel into a neighbour.
                        for point in (rect.midright, rect.midbottom, (rect.left - 1, rect.centery),
                                      (rect.centerx, rect.top - 1)):
                            self.assertEqual(c.screen.get_at(point), pg.Color("#e800e8"))

    def test_manual_progress_tracks_forward_and_back_with_no_timer(self):
        self.begin(1, wired=True)
        g = self.g
        for pin in ("+", "-"):
            self.use(board.point(g.pins[pin]))
        self.key(pg.K_RETURN)
        self.key(pg.K_h, .84)
        visit = g.hint_visit
        before = self.saved()

        def marker():
            with patch.object(guide_buttons, "steps", wraps=guide_buttons.steps) as draw:
                self.frame(0)
            _, track, count, position = draw.call_args.args
            self.assertEqual(count, 3)
            self.assertTrue(visit.bubble.contains(track))
            self.assertLess(track.bottom, visit.explain_text.top)
            return position

        self.assertEqual(marker(), 0)
        self.key(pg.K_RETURN, delay=.06)
        self.assertTrue(0 < marker() < 1)
        self.frame(30)
        self.assertEqual(marker(), 1)
        self.click(visit.controls[1].center, delay=.05)
        self.assertTrue(0 < marker() < 1)
        self.frame(.2)
        self.assertEqual(marker(), 0)
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        self.key(pg.K_RIGHT, delay=.01)
        self.assertEqual(marker(), 1)
        self.key(pg.K_LEFT, delay=.01)
        self.assertEqual(marker(), 0)
        self.click(visit.controls[0].center)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(before, self.saved())

    def test_focus_loss_holds_a_paid_example_until_deliberate_dismissal(self):
        self.begin(20)
        self.help()
        self.key(pg.K_ESCAPE, delay=.75)
        visit = self.help()
        self.assertEqual(self.g.hints, 2)
        self.assertTrue(visit.supplies)
        self.assertFalse(visit.paused)
        before = self.saved()
        remaining = visit.duration - visit.read
        self.app.event(pg.event.Event(pg.WINDOWFOCUSLOST))
        self.frame(40)
        self.app.event(pg.event.Event(pg.WINDOWFOCUSGAINED))
        self.click(visit.board_bounds.center)
        self.assertTrue(visit.paused)
        self.assertEqual(visit.page, 0)
        self.assertEqual(visit.duration - visit.read, remaining)
        self.click(visit.controls[2].center)
        self.assertEqual(visit.page, 1)
        self.assertTrue(visit.paused)
        self.key(pg.K_p)
        self.assertFalse(visit.paused)
        self.assertFalse(any(r.colliderect(LEAVE_HELP) for r in visit.controls))
        self.player.click(LEAVE_HELP.center)
        self.player.click(LEAVE_HELP.center)
        self.frame(.8)
        self.assertIsNone(self.g.hint_visit)
        self.assertEqual(before, self.saved())

    def test_done_followed_by_reading_keys_cannot_cancel_a_held_wire(self):
        self.begin(23, wired=True)
        g = self.g
        start = hole(0, 20, TOP_PLUS)
        self.use(board.point(start))
        self.assertEqual(g.start, start)
        before = self.saved()
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            visit = self.help()
            self.assertEqual(visit.title, "Next reading")
            self.player.click(visit.controls[2].center)
            for key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE, pg.K_LEFT, pg.K_RIGHT, pg.K_p, pg.K_ESCAPE):
                self.player.meter_key(key)
                self.assertEqual(before, self.saved())
            self.frame(.7)
            self.assertIsNone(g.hint_visit)
            self.assertEqual(before, self.saved())
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.start)
        self.key(pg.K_UP)
        self.assertEqual((g.probe_index, g.measured, g.hints), (1, 1, 0))
