"""Readable fault coaching on a fully visible board."""

from unittest.mock import patch

from battery_quest.common.console import font
from battery_quest.island import island_dancer, island_hint
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui


class ExplainSize(BoardWindowFixture):
    def text_rows(self, visit, pointing):
        c = visit.c
        with patch.object(c, "text", wraps=c.text) as drawn, patch.object(
                island_hint, "center", wraps=island_hint.center) as headings:
            visit.dialogue(pointing=pointing)
        box = visit.explain_text
        for call in headings.call_args_list:
            _, text, center, size, _, *bold = call.args
            header = pg.Rect((0, 0), font(size, *bold).size(text))
            header.center = center
            self.assertTrue(visit.bubble.contains(header))
            self.assertLessEqual(header.bottom, box.top)
            self.assertLess(header.right, visit.controls[0].left)
        self.assertEqual(" ".join(call.args[0] for call in drawn.call_args_list), visit.current_line)
        end = box.top
        for call in drawn.call_args_list:
            text, x, y, size = call.args[:4]
            row = pg.Rect((x, y), font(size).size(text))
            self.assertTrue(box.contains(row), row)
            self.assertGreaterEqual(row.top, end)
            end = row.bottom
        return [call.args[3] for call in drawn.call_args_list]

    def test_wide_rail_keeps_its_scale_and_every_marker_above_the_dialogue(self):
        self.begin(1, wired=True)
        g = self.g
        for pin in ("+", "-"):
            self.use(board.point(g.pins[pin]))
        self.key(pg.K_RETURN)
        self.assertTrue(g.circuit.short)

        def state():
            return (g.snapshot(), g.view.crop.copy(), g.past[:], g.future[:], g.hints,
                    g.marked_wire, g.drafts.path.read_bytes())

        before = state()
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                self.key(pg.K_h, .9)
                visit = g.hint_visit
                self.assertEqual(visit.target, g.pins["-"])
                bounds = visit.pointing_area.bounds
                self.assertEqual(bounds.size, ui.LARGE.size)
                self.assertLess(bounds.bottom, visit.bubble.top - 6)
                self.assertEqual(visit.focus[0], ui.convert(board.point(visit.target), board.BOARD, bounds))
                badge, _ = visit.pin_badge
                self.assertGreaterEqual(badge.width, 164)
                self.assertGreaterEqual(badge.height, 116)
                self.assertLess(badge.collidelist(visit.pointing_area.traces), 0)
                self.assertTrue(visit.pointing)
                close, back, forward = visit.controls
                for button in visit.controls:
                    self.assertGreaterEqual(button.height, 50)
                    self.assertTrue(visit.bubble.contains(button))
                    self.assertFalse(button.colliderect(visit.explain_text))
                self.click(forward.center)
                self.assertFalse(visit.pointing)
                self.assertEqual(visit.page, 1)
                self.assertEqual(self.text_rows(visit, False), [32, 32])
                for choice in (pg.K_1, pg.K_2, pg.K_3, pg.K_2):
                    self.key(choice)
                    self.assertGreaterEqual(min(self.text_rows(visit, False)), 30)
                self.click(forward.center)
                self.assertEqual(visit.page, 2)
                detail = visit.illustration.closeup
                self.assertEqual(detail.ends, (g.pins["+"], g.pins["-"]))
                top, bottom = detail.contacts()
                self.assertEqual(top[0], bottom[0])
                self.assertGreaterEqual(bottom[1] - top[1], 60)
                self.assertTrue(bounds.contains(detail.box))
                self.assertFalse(detail.box.colliderect(badge))
                self.assertTrue(visit.illustration.rings)
                self.assertTrue(all(bounds.contains(r) for r in visit.illustration.rings))
                self.assertEqual(self.text_rows(visit, True), [32, 32])
                self.click(back.center)
                self.assertEqual(visit.page, 1)
                self.click(close.center, delay=.8)
                self.assertIsNone(g.hint_visit)
                self.assertEqual(state(), before)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertFalse(g.circuit.short)

    def test_long_name_rail_and_reply_fit_with_a_seated_or_pointing_guide(self):
        line = "A working path has to continue through each part. Nearby contacts do not always share a strip."
        visit = island_hint.HintVisit(self.g.c, island_dancer.NAME, "B2 / Bottom −", (line,) * 3, target=(0, 0))
        for wide in (False, True):
            visit.wide = wide
            for pointing in (False, True):
                with self.subTest(wide=wide, pointing=pointing):
                    sizes = self.text_rows(visit, pointing)
                    self.assertGreaterEqual(min(sizes), 22)
