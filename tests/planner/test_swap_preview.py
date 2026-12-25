"""Player controls and circuit integrity when comparing mounted components."""

from copy import deepcopy
from unittest.mock import patch
from zlib import crc32

from tests.planner.test_planner_window import PlannerWindowFixture, pg, window
from battery_quest.common.wiring import hole, normalized_wire, pin_end
from battery_quest.workbench import swap_preview as swap
from battery_quest.workbench.library_keys import BUTTONS


class ReplacementChecks(PlannerWindowFixture):
    def setUp(self):
        super().setUp()
        self.app.pico_example()
        self.app.bench.select(["P2"])
        self.draw()

    def open_swap(self, mouse=False):
        a = self.app
        if mouse:
            self.click(a.bench.camera.screen(a.bench.rect("P2").center), 3)
        else:
            self.key(pg.K_e)
        i = next(i for i, (label, _) in enumerate(a.edits.menu[1]) if label.startswith("Replace"))
        if mouse:
            self.click(a.edits.actions.buttons[i].center)
        else:
            for _ in range(i):
                self.key(pg.K_DOWN)
            self.key(pg.K_RETURN)
        self.assertEqual(a.edits.replacing, "P2")
        self.assertTrue(a.planner.panels)

    def search(self, text, mouse=False):
        if mouse:
            self.click(swap.SEARCH.center)
        else:
            self.key(pg.K_f, pg.KMOD_CTRL)
        self.assertTrue(self.app.search.is_focused)
        self.send(pg.TEXTINPUT, text=text)
        self.draw()
        self.key(pg.K_RETURN)
        self.assertFalse(self.app.search.is_focused)

    def double_click(self, rect):
        for _ in range(2):
            self.move(rect.center)
            for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                self.send(kind, pos=rect.center, button=1)
            self.draw(.027)
        self.draw(.3)

    def test_search_from_last_page_and_travel_to_preview_keep_the_highlight(self):
        a = self.app
        initial = deepcopy(a.design())
        self.open_swap()
        self.key(pg.K_END)
        self.assertGreater(a.library_page, 10)
        self.double_click(BUTTONS[pg.K_f])
        self.send(pg.TEXTINPUT, text="330")
        self.draw(.01)
        self.assertEqual(a.library_page, 0)
        self.assertTrue(a.search.is_focused)
        for i in (0, 1):
            self.assertIn(window.ui.card_rect(i), [r for r, _ in a.canvas.targets])
        self.double_click(BUTTONS[pg.K_RETURN])
        self.assertTrue(a.planner.panels)
        self.assertIsNone(a.edits.swap.name)
        self.move(window.ui.card_rect(1).center)
        for pos in ((304, 322), (593, 529), BUTTONS[pg.K_RETURN].center):
            self.move(pos)
            self.draw(.06)
            self.assertEqual(a.planner.library.index, 1)
        self.double_click(BUTTONS[pg.K_RETURN])
        self.assertEqual(a.edits.swap.name, "3,300 Ω resistor")
        self.click(swap.COMPARE.center)
        self.double_click(swap.CHANGE)
        self.assertEqual(a.planner.library.index, 1)
        self.click(BUTTONS[pg.K_UP].center)
        self.double_click(BUTTONS[pg.K_RETURN])
        self.assertEqual(a.edits.swap.name, "330 Ω resistor")
        self.assertEqual(a.design(), initial)
        self.double_click(swap.SWAP)
        self.assertEqual(a.board["P2"].profile.ohms, 330)
        self.assertEqual(len(a.bench.layout.wires), 4)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(a.design(), initial)

    def test_keep_and_board_never_install_a_part_or_start_a_wire(self):
        a = self.app
        state = deepcopy(a.design()), len(a.edits.past)
        self.open_swap()
        for _ in range(3):
            self.click(BUTTONS[pg.K_RIGHT].center)
        self.assertEqual((a.category, a.planner.library.index), ("LEDs", 0))
        self.double_click(BUTTONS[pg.K_RETURN])
        self.assertIn("already", a.notice)
        self.assertIsNone(a.edits.swap)
        self.assertFalse(a.bench.pending or a.bench.armed)
        self.open_swap()
        self.click(BUTTONS[pg.K_f].center)
        self.send(pg.TEXTINPUT, text="330")
        self.draw()
        self.double_click(BUTTONS[pg.K_F2])
        self.assertFalse(a.planner.panels or a.search.is_focused or a.edits.swap)
        self.assertFalse(a.bench.pending or a.bench.armed)
        self.assertEqual((a.design(), len(a.edits.past)), state)

    def test_project_shortcuts_stay_out_of_search_and_an_empty_result_remains_reversible(self):
        a = self.app
        original = deepcopy(a.design())
        self.open_swap()
        self.click(BUTTONS[pg.K_f].center)
        with patch.object(a, "save") as save, patch.object(a, "browse_import") as browse:
            self.key(pg.K_s, pg.KMOD_CTRL)
            self.key(pg.K_o, pg.KMOD_CTRL)
            save.assert_not_called()
            browse.assert_not_called()
        self.send(pg.TEXTINPUT, text="no-such-part")
        self.draw()
        self.double_click(BUTTONS[pg.K_RETURN])
        self.assertFalse(window.ui.filtered_parts(a))
        self.double_click(BUTTONS[pg.K_RETURN])
        self.assertEqual(len(window.ui.filtered_parts(a)), len(a.catalog))
        self.assertIsNone(a.edits.swap.name)
        self.assertEqual(a.design(), original)

    def test_plugs_and_warning_match_the_reviewed_wires_with_or_without_motion(self):
        a = self.app
        initial = deepcopy(a.design())
        self.open_swap()
        self.search("330")
        self.click(BUTTONS[pg.K_RETURN].center)
        preview = a.edits.swap
        self.assertEqual(preview.warning_text(), "Swap will disconnect 2 wires.")
        for still in (False, True):
            a.settings["reduced_motion"] = a.canvas.reduced_motion = still
            ends = []
            for after in (True, False):
                self.key(pg.K_a, dt=.01)
                samples = []
                for dt in (.01, .02, .03, .04, .05, .12):
                    self.draw(dt)
                    samples.append(crc32(pg.image.tobytes(self.screen.subsurface((209, 704, 82, 22)), "RGB")))
                self.assertEqual(len(set(samples)) == 1, still)
                self.assertEqual(bool(preview.after), after)
                self.assertEqual("removed in preview" in preview.warning_text(), after)
                self.assertEqual(a.design(), initial)
                ends.append(samples[-1])
            self.assertNotEqual(*ends)

    def test_queued_enter_waits_for_visible_swap_then_undo_restores_color_and_pads(self):
        a = self.app
        layout = a.bench.layout
        attached = normalized_wire(a.bench.pad_holes[pin_end("P2", "A")], hole(0, 24, 8))
        nearby = normalized_wire(hole(0, 25, 9), hole(0, 28, 9))
        layout.wires.update((attached, nearby))
        layout.paint(attached, "Orange")
        layout.paint(nearby, "Blue")
        a.bench.refresh()
        original, depth = deepcopy(a.design()), len(a.edits.past)
        self.open_swap()
        self.search("330")
        for key in (pg.K_RETURN, pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
            self.send(pg.KEYDOWN, key=key, mod=0)
        self.draw()
        preview = a.edits.swap
        self.assertEqual(preview.name, "330 Ω resistor")
        self.assertEqual(len(preview.removed), 3)
        self.assertIn(attached, preview.removed)
        self.assertNotIn(nearby, preview.removed)
        self.send(pg.KEYDOWN, key=pg.K_SPACE, mod=0, repeat=True)
        self.key(pg.K_a)
        self.assertEqual(preview.after.board["P2"].profile.ohms, 330)
        self.assertEqual(preview.after.layout.wires, layout.wires - set(preview.removed))
        self.assertEqual(a.design(), original)
        self.assertEqual(len(a.edits.past), depth)
        self.key(pg.K_KP_ENTER)
        self.assertIsNone(a.edits.swap)
        self.assertEqual(len(a.edits.past), depth + 1)
        self.assertEqual(a.bench.layout, preview.after.layout)
        self.assertEqual(a.bench.layout.colors, {nearby: "Blue"})
        applied = deepcopy(a.design())
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(a.design(), original)
        self.key(pg.K_y, pg.KMOD_CTRL)
        self.assertEqual(a.design(), applied)

    def test_card_click_is_a_preview_and_change_keeps_the_result_highlighted(self):
        a = self.app
        original = deepcopy(a.design())
        self.open_swap(mouse=True)
        self.search("330", mouse=True)
        card = window.ui.card_rect(1).center
        self.click(card)
        self.click(card)
        self.assertFalse(a.planner.panels)
        self.assertEqual(a.edits.swap.name, "3,300 Ω resistor")
        self.click(swap.COMPARE.center)
        self.assertTrue(a.edits.swap.after)
        self.click(swap.CHANGE.center)
        self.assertEqual((a.search.get_text(), a.planner.library.index), ("330", 1))
        self.assertEqual(a.design(), original)
        self.click(window.ui.card_rect(0).center)
        self.click(swap.SWAP.center)
        self.assertEqual(a.board["P2"].label, "330 Ω resistor")
        self.assertEqual(len(a.bench.layout.wires), 4)
        self.assertFalse(a.planner.panels)
        self.assertFalse(a.bench.armed)

    def test_empty_query_recovery_and_f2_leave_no_hidden_replacement(self):
        a = self.app
        original = deepcopy(a.design())
        self.open_swap()
        self.search("QQXYZ")
        self.assertFalse(window.ui.filtered_parts(a))
        self.key(pg.K_RETURN)
        self.assertEqual((a.category, a.search.get_text(), a.planner.library.index), ("All", "", 0))
        self.search("330")
        self.key(pg.K_F2)
        self.assertIsNone(a.edits.swap)
        self.assertFalse(a.planner.panels)
        self.assertEqual(a.search.get_text(), "")
        self.key(pg.K_F2)
        self.key(pg.K_RETURN)
        self.assertEqual(a.bench.armed, "Raspberry Pi Pico")
        self.assertEqual(a.design(), original)

    def test_identical_led_keeps_its_wires_and_redo(self):
        a = self.app
        self.key(pg.K_r)
        self.key(pg.K_z, pg.KMOD_CTRL)
        original = deepcopy(a.design())
        depth = len(a.edits.past)
        self.open_swap()
        self.click(window.ui.category_rect(3).center)
        self.click(window.ui.card_rect(0).center)
        self.assertIsNone(a.edits.swap)
        self.assertEqual(a.design(), original)
        self.assertEqual(len(a.edits.past), depth)
        self.assertTrue(a.edits.future)
        self.assertIn("already", a.notice)

    def test_new_page_can_be_inspected_and_cancel_restores_zoom_tools_and_filter(self):
        a, b = self.app, self.app.bench
        b.zoom(2.6, b.camera.screen(b.rect("P2").center))
        view = b.camera.crop.copy(), b.camera.zoom
        self.key(pg.K_F2)
        self.click(window.ui.category_rect(1).center)
        self.assertEqual(a.category, "Boards")
        original = deepcopy(a.design())
        self.open_swap(mouse=True)
        self.key(pg.K_RETURN)
        self.assertEqual(a.edits.swap.spot[0], 1)
        self.key(pg.K_a)
        after = a.edits.swap.after
        self.assertTrue(after.camera.crop.contains(after.rect("P2")))
        self.assertEqual(after.page, 1)
        self.assertEqual(a.design(), original)
        self.key(pg.K_TAB)
        self.key(pg.K_RIGHT)
        self.click(swap.CANCEL.center)
        self.assertEqual(a.category, "Boards")
        self.assertTrue(a.planner.panels)
        self.assertIsNone(a.edits.swap)
        self.assertEqual(a.design(), original)
        self.assertEqual((b.camera.crop, b.camera.zoom), view)

    def test_browsing_and_review_block_unrelated_shortcuts_and_board_clicks(self):
        a = self.app
        original = deepcopy(a.design())
        self.open_swap()
        self.search("330")
        for review in (False, True):
            if review:
                self.click(window.ui.card_rect(0).center)
            for key in (pg.K_DELETE, pg.K_w, pg.K_b, pg.K_l, pg.K_t, pg.K_e, pg.K_g):
                self.key(key)
            self.key(pg.K_x, pg.KMOD_CTRL)
            self.click(self.point(hole(0, 24, 1)))
            self.click(a.bench.camera.screen(a.bench.rect("P1").center), 3)
            self.key(pg.K_F10)
            self.assertTrue(a.settings_open)
            self.key(pg.K_ESCAPE)
            self.assertEqual(a.view, "editor")
            self.assertEqual(bool(a.edits.swap.name), review)
            self.assertIsNone(a.edits.menu)
            self.assertFalse(a.edits.pending)
            self.assertIsNone(a.planner.drawer)
            self.assertEqual(a.design(), original)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertIsNone(a.edits.swap)
        self.assertEqual(a.design(), original)
