"""Reach the wire tidy action through the presented Tools drawer."""

from unittest.mock import PropertyMock, patch

from battery_quest.island.island_editor import BoardEditor
from battery_quest.workbench import board_workspace as ui, drawer_keys
from tests.island.test_board_workspace import BoardWindowFixture, pg


class TidyControl(BoardWindowFixture):
    def test_visible_mouse_action_runs_once_and_uses_campaign_save(self):
        self.begin(8, True)
        g, w = self.g, self.ui
        with (
            patch.object(BoardEditor, "can_tidy", new_callable=PropertyMock, return_value=True),
            patch.object(BoardEditor, "tidy_wires", return_value=True) as action,
            patch.object(g.drafts, "save", wraps=g.drafts.save) as save,
        ):
            self.click(ui.TOOLS.center)
            self.assertTrue(w.tidy_available(g))
            self.assertTrue(w.cover.contains(w.tidy_control))
            self.assertFalse(w.options.colliderect(w.tidy_control))
            click = w.tidy_control.center
            save.reset_mock()
            self.press(click)
            self.release(click)
            self.press(click)  # The last visible drawer still covers the board.
            self.release(click)
            action.assert_called_once_with()
            save.assert_called_once_with(g)
            self.assertIsNone(w.drawer)

    def test_ctrl_l_works_only_after_a_painted_tools_row(self):
        self.begin(8, True)
        g, w = self.g, self.ui
        for steady in (False, True):
            with (
                self.subTest(steady=steady),
                patch.object(BoardEditor, "can_tidy", new_callable=PropertyMock, return_value=True),
                patch.object(BoardEditor, "tidy_wires", return_value=False) as action,
            ):
                g.c.reduced_motion = self.app.settings["reduced_motion"] = steady
                self.player.meter_key(pg.K_F5)
                self.player.meter_key(pg.K_l, mod=pg.KMOD_CTRL)
                action.assert_not_called()
                self.frame()
                self.assertTrue(w.tidy_available(g))
                self.key(pg.K_l, mod=pg.KMOD_CTRL | pg.KMOD_ALT)
                self.key(pg.K_l, mod=pg.KMOD_CTRL, repeat=True)
                action.assert_not_called()
                with patch.object(g.drafts, "save") as save:
                    self.player.meter_key(pg.K_l, mod=pg.KMOD_CTRL)
                    save.assert_not_called()
                action.assert_called_once_with()
                self.assertIsNone(w.drawer)
                self.frame()
                self.key(pg.K_F4)
                self.key(pg.K_l, mod=pg.KMOD_CTRL)
                action.assert_called_once_with()
                self.assertEqual(w.drawer, "tasks")
                self.key(pg.K_ESCAPE)

    def test_keyboard_selection_and_settings_order_in_logic_sandbox(self):
        self.g.open_logic_board()
        self.frame()
        g, w = self.g.sandbox, self.ui
        with (
            patch.object(BoardEditor, "can_tidy", new_callable=PropertyMock, return_value=True),
            patch.object(BoardEditor, "tidy_wires", return_value=True) as action,
        ):
            self.key(pg.K_F5)
            self.key(pg.K_END)
            self.assertEqual(w.menu_keys.focus, drawer_keys.SETTINGS)
            self.key(pg.K_RETURN)
            self.assertTrue(self.app.settings_open)
            self.key(pg.K_l, mod=pg.KMOD_CTRL)
            action.assert_not_called()
            self.key(pg.K_ESCAPE)
            self.assertEqual(w.drawer, "tools")
            self.key(pg.K_END)
            self.key(pg.K_LEFT)
            self.assertEqual(w.menu_keys.focus, drawer_keys.TIDY)
            with patch.object(g, "autosave", wraps=g.autosave) as save:
                self.player.meter_key(pg.K_KP_ENTER)
                save.assert_called_once_with()
            action.assert_called_once_with()
            self.assertIsNone(w.drawer)

    def test_disabled_tidy_does_not_take_the_settings_slot_or_mutate_a_loose_wire(self):
        self.begin(8)
        g, w = self.g, self.ui
        self.use(ui.board.point(g.pins["A"]))
        original = g.start, g.snapshot(), tuple(g.past)
        with (
            patch.object(BoardEditor, "can_tidy", new_callable=PropertyMock, return_value=False),
            patch.object(BoardEditor, "tidy_wires") as action,
        ):
            self.key(pg.K_F5)
            self.assertTrue(w.cover.contains(w.tidy_control))
            self.assertFalse(w.tidy_available(g))
            self.click(w.tidy_control.center)
            self.assertEqual(w.drawer, "tools")
            self.key(pg.K_l, mod=pg.KMOD_CTRL)
            self.key(pg.K_END)
            self.assertEqual(w.menu_keys.focus, drawer_keys.SETTINGS)
            self.key(pg.K_RETURN)
            self.assertTrue(self.app.settings_open)
            action.assert_not_called()
            self.assertEqual((g.start, g.snapshot(), tuple(g.past)), original)

    def test_docked_color_picker_keeps_its_owner_when_ctrl_l_is_pressed(self):
        self.begin(8, True)
        g, w = self.g, self.ui
        self.key(pg.K_F2)
        self.key(pg.K_c)
        self.assertTrue(w.strip.open)
        start = g.snapshot(), g.ink
        with patch.object(BoardEditor, "tidy_wires") as action:
            self.key(pg.K_l, mod=pg.KMOD_CTRL)
            action.assert_not_called()
        self.assertTrue(w.strip.open)
        self.assertEqual((g.snapshot(), g.ink), start)
