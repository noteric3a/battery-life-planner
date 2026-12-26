"""Keep a paid visit's circuit readable while retiring the controls it replaced."""

from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP
from battery_quest.island.island_hint import HELP_BUTTON
from battery_quest.workbench import board_workspace as ui
from tests.island import test_board_workspace as play
from tests.island.test_island import build

pg = play.pg


def screen_bytes(screen, rect):
    return pg.image.tobytes(screen.subsurface(rect), "RGB")


class PaidHintBackdrop(play.BoardWindowFixture):
    def mark_reversal(self, *, wide):
        g = self.g
        plan = "+ R1, R2 K, A -"
        if wide:
            self.begin(1)
            for wire in build(g.pins, plan, alternate=True):
                for contact in wire:
                    self.use(board.point(contact))
                self.assertIn(wire, g.wires)
        else:
            self.app.workspace = None
            g.begin(1)
            self.click((1171, 44))
            for wire in build(g.pins, plan, alternate=True):
                for contact in wire:
                    self.click(board.point(contact))
                self.assertIn(wire, g.wires)
        self.key(pg.K_RETURN)
        self.assertIn("reversed", g.message)
        self.assertEqual(g.indication[0], board.point(g.pins["A"]))
        if wide and self.ui.panels:
            self.key(pg.K_F2, delay=.45)
        self.assertEqual(len(g.guide_backdrop), 2, "Show the real marker and pointing guide before opening Hint.")

    def state(self):
        g = self.g
        return g.snapshot(), g.view.crop.copy(), g.indication, g.message, g.past.copy(), g.future.copy(), g.best.copy()

    def assert_marker_kept(self, old, new, ring, actor):
        color = pg.Color("#ff643d")
        marks = [(x, y) for x in range(ring.left, ring.right) for y in range(ring.top, ring.bottom)
                 if not actor.collidepoint(x, y)
                 and sum(abs(a - b) for a, b in zip(old.get_at((x, y)), color, strict=True)) < 42]
        self.assertTrue(marks)
        self.assertTrue(all(new.get_at(pos) == old.get_at(pos) for pos in marks))

    def test_wide_tasks_hint_retires_its_old_paint_and_preserves_the_fault(self):
        self.mark_reversal(wide=True)
        self.key(pg.K_F4)
        self.key(pg.K_END)
        self.assertEqual(self.ui.menu_keys.focus, HELP_BUTTON)
        g = self.g
        before = self.state()
        old = g.c.screen.copy()
        guidance = pg.Rect(128, 29, 650, 36)
        footer = pg.Rect(18, 690, 905, 33)
        clean = self.ui.guide_frame.subsurface(board.BOARD).copy()
        ring, actor = g.guide_backdrop
        clean.blit(actor[1], actor[0].move(-board.BOARD.x, -board.BOARD.y))
        dest = self.ui.board_frame()
        clean = pg.transform.smoothscale(pg.transform.scale_by(clean, 2), dest.size)

        def project(rect):
            first = ui.convert(rect.topleft, board.BOARD, dest)
            last = ui.convert(rect.bottomright, board.BOARD, dest)
            return pg.Rect(first, (last[0] - first[0], last[1] - first[1]))

        actor_rect = project(actor[0])
        self.key(pg.K_RETURN, delay=.8)
        visit = g.hint_visit
        self.assertEqual((visit.title, visit.target, g.hints), ("Hint 1", None, 1))
        self.assertTrue(visit.wide)
        old_prompt = screen_bytes(old, guidance)
        new_prompt = screen_bytes(visit.board, guidance)
        self.assertTrue(old_prompt != new_prompt, "The paid option's enter-to-spend prompt remained on screen.")
        self.assertTrue(new_prompt == bytes(pg.Color(DEEP)[:3]) * guidance.w * guidance.h)
        self.assertTrue(screen_bytes(old, footer) == screen_bytes(visit.board, footer), "Fault warning changed.")
        self.assertTrue(screen_bytes(visit.board, actor_rect) == screen_bytes(clean, actor_rect.move(-dest.x, -dest.y)),
                        "The paid visit still shows the old pointing pose.")
        expected = old.copy()
        expected.blit(clean, dest)
        self.assert_marker_kept(expected, visit.board, project(ring[0]), actor_rect.inflate(8, 8))
        self.key(pg.K_ESCAPE, delay=.72)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.state(), before)
        self.assertEqual(g.drafts.boards[1]["hints"], 1)
        self.key(pg.K_h, delay=.73)
        self.assertEqual(g.hint_visit.target, g.pins["A"])
        self.assertEqual(g.hints, 1)

    def test_native_paid_hint_removes_the_old_shark_without_removing_its_ring(self):
        self.mark_reversal(wide=False)
        g = self.g
        before = self.state()
        old = g.c.screen.copy()
        ring, actor = g.guide_backdrop
        self.press(HELP_BUTTON.center)
        self.release(HELP_BUTTON.center)
        self.frame(.8)
        visit = g.hint_visit
        self.assertEqual((visit.title, visit.wide, g.hints), ("Hint 1", False, 1))
        clean_actor = pg.image.tobytes(actor[1], "RGB")
        self.assertTrue(screen_bytes(old, actor[0]) != clean_actor)
        self.assertTrue(screen_bytes(visit.board, actor[0]) == clean_actor,
                        "The paid visit still shows the old pointing pose.")
        self.assert_marker_kept(old, visit.board, ring[0], actor[0])
        self.key(pg.K_ESCAPE, delay=.74)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.state(), before)
