"""Use the battery Sandbox's on-screen wire controls in the real game window."""

from copy import deepcopy
from unittest.mock import patch
from zlib import crc32

from battery_quest.common.wiring import Feed, TOP_MINUS, TOP_PLUS, hole, normalized_wire
from battery_quest.workbench import wire_cursor as cursor
from tests.planner.test_planner_window import PlannerWindowFixture, pg, window


class WireButtonChecks(PlannerWindowFixture):
    def tap(self, key, dt=.3):
        pos = cursor.BUTTONS[key].center
        self.move(pos)
        self.send(pg.MOUSEBUTTONDOWN, pos=pos, button=1)
        self.send(pg.MOUSEBUTTONUP, pos=pos, button=1)
        if dt:
            self.draw(dt)

    def visible(self):
        targets = [rect for rect, _ in self.app.canvas.targets]
        return [k for k, r in cursor.BUTTONS.items() if r in targets]

    def test_every_aim_key_is_live_in_both_layouts_and_follows_mouse_crossings(self):
        b = self.app.bench
        self.click(window.AIM.center)
        start = hole(0, 0, TOP_PLUS)
        self.assertEqual(b.cursor.target, start)
        for docked in (False, True):
            if docked:
                self.key(pg.K_F2)
            self.assertEqual(self.visible(), list(cursor.BUTTONS))
            for pos in (self.point(hole(0, 4, 0)), b.viewport.center, cursor.BUTTONS[pg.K_RIGHT].center):
                self.move(pos)
                self.draw(.06)
                self.assertEqual(b.cursor.target, start)
            for key, col, row in ((pg.K_RIGHT, 1, TOP_PLUS), (pg.K_DOWN, 1, TOP_MINUS),
                                  (pg.K_LEFT, 0, TOP_MINUS), (pg.K_UP, 0, TOP_PLUS)):
                self.tap(key, .04)
                self.assertEqual(b.cursor.target, hole(0, col, row))
            self.tap(pg.K_TAB)
            self.assertNotEqual(b.cursor.target, start)
            self.key(pg.K_TAB, pg.KMOD_SHIFT)
            self.assertEqual(b.cursor.target, start)
        self.tap(pg.K_ESCAPE)
        self.assertFalse(self.visible() or b.cursor.target)

    def test_warning_is_visible_before_a_short_and_escape_makes_no_edit(self):
        b = self.app.bench
        before = deepcopy(self.app.design())
        self.click(window.AIM.center)
        self.tap(pg.K_RETURN)
        self.tap(pg.K_DOWN)
        self.assertEqual(b.preview_text, cursor.SHORT_RISK)
        self.assert_warning_button("Short")
        self.assertFalse(b.nets.shorted)
        self.tap(pg.K_ESCAPE)
        self.assertFalse(b.pending or b.cursor.target or self.app.edits.past)
        self.assertEqual(self.app.design(), before)

    def test_fast_start_finish_select_and_undo_with_no_extra_ends(self):
        b = self.app.bench
        start, end = hole(0, 4, 2), hole(0, 5, 2)
        self.move(self.point(start))
        self.key(pg.K_w)
        for _ in range(2):
            self.tap(pg.K_RETURN, .025)
        self.assertEqual(b.pending, start)
        self.tap(pg.K_RIGHT, 0)
        self.tap(pg.K_RETURN, 0)
        self.tap(pg.K_RETURN, .28)
        wire = normalized_wire(start, end)
        self.assertIn(wire, b.layout.wires)
        self.assertEqual(len(self.app.edits.past), 1)
        self.assertIsNone(b.pending)
        self.tap(pg.K_RETURN)
        self.tap(pg.K_LEFT)
        self.assertEqual(b.cursor.action(b), "Select")
        self.tap(pg.K_RETURN)
        self.assertEqual(b.selected_wire, wire)
        self.assertFalse(b.cursor.target or self.visible())
        self.key(pg.K_DELETE)
        self.assertNotIn(wire, b.layout.wires)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertIn(wire, self.app.bench.layout.wires)

    def test_board_arrows_and_color_keep_both_contacts_on_nonconsecutive_pages(self):
        b = self.app.bench
        b.layout.set_feed("S2", Feed("Other", 4))
        b.refresh()
        b.fit_all()
        self.draw()
        self.click(window.AIM.center)
        self.tap(pg.K_RETURN)
        self.click((130, 716))
        self.assertEqual((b.pending, b.cursor.target), (hole(0, 0, TOP_PLUS), hole(4, 0, TOP_PLUS)))
        self.assertEqual(b.preview_text, cursor.SUPPLY_RISK)
        self.assert_warning_button("Join")
        self.key(pg.K_c)
        self.assertFalse(self.visible())
        self.key(pg.K_6)
        self.assertEqual(self.visible(), list(cursor.BUTTONS))
        self.tap(pg.K_DOWN)
        self.tap(pg.K_DOWN)
        self.key(pg.K_F2)
        self.click((44, 561))
        self.assertEqual(b.cursor.target, hole(0, 0, 0))
        self.click((146, 561))
        self.assertEqual(b.cursor.target, hole(4, 0, 0))
        self.tap(pg.K_RETURN)
        wire = normalized_wire(hole(0, 0, TOP_PLUS), hole(4, 0, 0))
        self.assertEqual(b.layout.colors[wire], "Violet")

    def assert_warning_button(self, action):
        canvas = self.app.canvas
        with patch.object(canvas, "game_button", wraps=canvas.game_button) as button:
            self.draw()
        calls = [call for call in button.call_args_list if call.args[0] == cursor.BUTTONS[pg.K_RETURN]]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].args[1], action + " [Enter]")
        self.assertEqual(calls[0].kwargs["picture"], "warning")

    def test_explicit_click_or_new_w_takes_over_from_parked_aim(self):
        b = self.app.bench
        self.click(window.AIM.center)
        self.tap(pg.K_RETURN)
        first, second = hole(0, 3, 1), hole(0, 5, 2)
        self.move(self.point(first))
        self.key(pg.K_w)
        self.assertEqual(b.cursor.target, first)
        self.key(pg.K_w)
        self.assertFalse(b.cursor.target)
        self.key(pg.K_w)
        self.click(self.point(second))
        self.assertIsNone(b.cursor.target)
        self.assertIn(normalized_wire(hole(0, 0, TOP_PLUS), second), b.layout.wires)

    def test_double_exit_does_not_paste_the_copied_part_under_the_key(self):
        self.app.pico_example()
        self.draw()
        b = self.app.bench
        b.select(["P1"])
        self.key(pg.K_c, pg.KMOD_CTRL)
        self.assertTrue(self.app.edits.clipboard)
        self.key(pg.K_w)
        before = deepcopy(self.app.design())
        for _ in range(2):
            self.tap(pg.K_ESCAPE, .035)
        self.assertFalse(b.cursor.target)
        self.assertEqual(self.app.design(), before)
        self.draw(.35)
        self.click(window.PASTE.center)
        self.assertEqual(len(self.app.board), len(before[0]) + 1)

    def test_button_motion_with_key_and_click_and_no_hidden_targets(self):
        self.click(window.AIM.center)
        for still in (False, True):
            self.app.canvas.reduced_motion = self.app.settings["reduced_motion"] = still
            for key in (pg.K_DOWN, pg.K_UP):
                rect = cursor.BUTTONS[key]
                self.move(rect.center)
                self.draw(.3)
                if key == pg.K_DOWN:
                    self.tap(key, .01)
                else:
                    self.key(key, dt=.01)
                states = set()
                for dt in (.01, .04, .04, .04, .045, .10):
                    self.draw(dt)
                    states.add(crc32(pg.image.tobytes(self.screen.subsurface(rect), "RGB")))
                self.assertEqual(len(states) == 1, still)
        self.key(pg.K_b)
        self.assertFalse(self.visible())
        self.key(pg.K_ESCAPE)
        self.key(pg.K_f, pg.KMOD_CTRL)
        self.assertFalse(self.visible())
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.visible(), list(cursor.BUTTONS))
