"""Color keys must never become an unintended experiment on a live circuit."""

from battery_quest.common.wire_picker import NAMES
from battery_quest.island.gate_focus import PRACTICE
from battery_quest.sandbox import sandbox_save
from battery_quest.workbench.wire_strip import HANDLE
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui


class ProbeColorChecks(BoardWindowFixture):
    def inverter(self):
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_n)
        s = self.g.sandbox
        self.assertEqual(s.manual_reading, "5.00 V")
        return s

    def reading(self, g):
        return (tuple(g.tips), g.manual_reading, g.moving_tip, g.wires.copy(), g.bits.copy(),
                g.view.crop.copy(), len(g.past), len(g.future), self.ui.contacts.target)

    def test_both_digit_rows_pick_colors_without_toggling_the_measured_gate(self):
        s = self.inverter()
        self.move(self.ui.project(board.point(s.pins["O1"])))
        self.key(pg.K_w)
        self.assertEqual(self.ui.contacts.target, s.pins["O1"])
        for docked in (False, True):
            if docked:
                self.key(pg.K_F2)
            original = self.reading(s)
            for i, digit in enumerate((pg.K_KP0, pg.K_1, pg.K_KP2, pg.K_3, pg.K_KP4,
                                       pg.K_5, pg.K_KP6, pg.K_7, pg.K_KP8)):
                self.player.meter_key(pg.K_c)
                self.player.meter_key(digit)
                self.frame(.015)
                self.assertEqual((s.ink, self.reading(s)), (NAMES[i], original))
                self.assertEqual(sandbox_save.load(s.path)["ink"], NAMES[i])
            # The same key is a live input after the choice.
            self.key(pg.K_1)
            self.assertEqual(s.manual_reading, "0.00 V")
            self.key(pg.K_1)
            self.assertEqual(s.manual_reading, "5.00 V")

    def test_pointer_pick_and_double_click_cannot_clear_or_lift_tips(self):
        s = self.inverter()
        before = self.reading(s)
        for i in (0, 2, 6, 8):
            self.click(HANDLE.center)
            self.assertTrue(self.ui.strip.open)
            pos = self.ui.strip.keys[i].center
            self.click(pos, delay=.01)
            self.click(pos, delay=.03)
            self.frame()
            self.assertFalse(self.ui.strip.open)
            self.assertEqual((s.ink, self.reading(s)), (NAMES[i], before))
        self.click(HANDLE.center)
        self.move(self.ui.strip.keys[5].center)
        self.click(self.ui.strip.pick.center)
        self.assertEqual((s.ink, self.reading(s)), ("Blue", before))

    def test_escape_cancels_color_only_then_help_and_gate_restore_the_same_aim(self):
        s = self.inverter()
        self.key(pg.K_TAB)
        self.assertEqual(s.moving_tip, 0)
        self.move(self.ui.project(board.point(s.pins["X1"])))
        self.key(pg.K_w)
        before = self.reading(s)
        self.key(pg.K_c)
        self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
        self.assertEqual(self.ui.strip.focus, 8)
        for key in (pg.K_RIGHT, pg.K_BACKSPACE, pg.K_DELETE):
            self.key(key)
        self.key(pg.K_KP1, repeat=True)
        self.key(pg.K_2, mod=pg.KMOD_CTRL)
        self.key(pg.K_ESCAPE)
        self.assertFalse(self.ui.strip.open)
        self.assertEqual((self.reading(s), s.ink), (before, "Auto"))
        for k, mode in ((pg.K_d, "sheet"), (pg.K_F1, "controls")):
            self.key(pg.K_c)
            self.key(k)
            self.assertFalse(self.ui.strip.open)
            self.assertEqual(s.mode, mode)
            self.key(pg.K_ESCAPE)
            self.assertEqual(self.reading(s), before)
        self.key(pg.K_RETURN)
        self.assertEqual(s.tips[0], s.pins["X1"])
        self.assertEqual(s.manual_reading, "0.00 V")

    def test_campaign_strip_with_a_single_tip_and_while_moving_black(self):
        self.begin(5, True)
        g = self.g
        self.key(pg.K_m)
        self.use(board.point(g.pins["+"]))
        self.click(HANDLE.center)
        self.key(pg.K_LEFT)
        self.key(pg.K_KP_ENTER)
        self.assertEqual((g.ink, g.tips), (NAMES[-1], [g.pins["+"]]))
        self.use(board.point(g.pins["-"]))
        self.assertEqual(g.manual_reading[0], 5)
        self.key(pg.K_TAB)
        if g.moving_tip == 0:
            self.key(pg.K_TAB)
        self.assertEqual(g.moving_tip, 1)
        before = self.reading(g)
        self.key(pg.K_c)
        self.key(pg.K_RIGHT)
        self.click(self.ui.strip.cancel.center)
        self.assertEqual((self.reading(g), g.ink), (before, NAMES[-1]))
        self.key(pg.K_c)
        self.key(pg.K_1)
        self.assertEqual((self.reading(g), g.ink), (before, "Red"))

    def test_drawers_do_not_inherit_color_keys_or_commit_an_unfinished_tip(self):
        s = self.inverter()
        self.key(pg.K_TAB)
        before = self.reading(s)
        for k, name in ((pg.K_F3, "parts"), (pg.K_F4, "tasks"), (pg.K_F5, "tools")):
            self.key(k)
            self.assertEqual(self.ui.drawer, name)
            self.key(pg.K_c)
            self.assertTrue(self.ui.strip.open)
            self.assertIsNone(self.ui.drawer)
            self.click(self.ui.project(board.point(s.pins["X1"])))
            self.assertFalse(self.ui.strip.open)
            self.assertEqual(self.reading(s), before)
        self.click(HANDLE.center)
        self.click(ui.GUIDE.center)
        self.assertTrue(self.ui.panels)
        self.assertFalse(self.ui.strip.open)
        self.assertEqual(self.reading(s), before)

    def test_docked_recolor_is_one_undoable_edit_and_does_not_start_an_input(self):
        self.begin(7, True)
        self.use((456, 312))
        g = self.g
        wire = g.selected
        before = g.snapshot()
        self.key(pg.K_F2)
        self.key(pg.K_c)
        self.assertTrue(self.ui.strip.open)
        self.key(pg.K_1)
        self.assertEqual((g.wires[wire], g.bits), ("Red", {"A": 0}))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.snapshot(), before)

    def test_docked_color_legend_cannot_cover_or_intercept_try_gate(self):
        self.begin(31, True)
        g = self.g
        self.move(self.ui.project(board.point(g.pins["F1"])))
        self.frame(.02)
        self.frame(.42)
        self.key(pg.K_w)
        self.key(pg.K_F2)
        before = (g.snapshot(), self.ui.contacts.target)
        self.assertFalse(g.gate_focus.shows_practice(g))
        self.key(pg.K_c)
        self.assertTrue(self.ui.strip.open)
        self.assertTrue(g.gate_focus.shows_practice(g))
        self.assertFalse(self.ui.strip.legend.colliderect(PRACTICE))
        self.use(PRACTICE.center)
        self.assertEqual((g.mode, g.sheet_module.pins), ("sheet", ("F1", "F")))
        self.assertFalse(self.ui.strip.open)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), self.ui.contacts.target), before)
        self.key(pg.K_c)
        self.key(pg.K_2)
        self.assertFalse(self.ui.strip.open)
        self.assertEqual(self.ui.strip.picked, NAMES[2])
        self.assertFalse(g.gate_focus.shows_practice(g))
        self.assertTrue(self.ui.strip.legend.contains(PRACTICE))
        self.assertEqual(self.ui.contacts.target, before[1])

    def test_queued_guide_and_color_follow_the_toolbar_until_it_stops(self):
        s = self.inverter()
        before = self.reading(s)
        for steady in (False, True):
            s.c.reduced_motion = self.app.settings["reduced_motion"] = steady
            for _ in range(2):
                self.player.meter_key(pg.K_F2)
                self.player.meter_key(pg.K_c)
                for delay in (.001, .016, .016, .032, .05, .12):
                    self.frame(delay)
                    strip = self.ui.strip
                    self.assertTrue(strip.open)
                    self.assertFalse(strip.row.colliderect(self.ui.board_frame()))
                    self.assertFalse(strip.legend.colliderect(self.ui.board_frame()))
                    self.assertTrue(s.c.screen.get_rect().contains(strip.legend))
                    self.assertEqual(self.ui.project((321, 642))[1], strip.row.centery)
                self.click(strip.keys[5].center)
                self.assertEqual((s.ink, self.reading(s)), ("Blue", before))
