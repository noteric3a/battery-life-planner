"""Parts and search controls using actual Sandbox events and rendered surfaces."""

from copy import deepcopy
from zlib import crc32

from battery_quest.common.wiring import normalized_wire
from battery_quest.workbench import preferences
from battery_quest.workbench.library_keys import BUTTONS
from tests.planner.test_planner_window import PlannerWindowFixture, pg, window


class LibraryButtonChecks(PlannerWindowFixture):
    def type_text(self, text):
        self.send(pg.TEXTINPUT, text=text)
        self.draw(.01)

    def tap(self, key, delay=.32):
        point = BUTTONS[key].center
        self.move(point)
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.send(kind, pos=point, button=1)
        if delay:
            self.draw(delay)

    def test_card_selection_survives_the_walk_to_pick_and_undo_restores_design(self):
        a = self.app
        initial = deepcopy(a.design())
        self.click(window.PARTS.center)
        self.tap(pg.K_DOWN)
        for pos in ((256, 335), (396, 499), (513, 655), BUTTONS[pg.K_RETURN].center):
            self.move(pos)
            self.draw(.03)
            self.assertEqual(a.planner.library.index, 1)
        self.tap(pg.K_RETURN)
        self.assertEqual(a.bench.armed, "Arduino Nano Classic")
        self.assertFalse(a.planner.panels)
        self.key(pg.K_RETURN)
        self.assertEqual(a.board["P1"].label, "Arduino Nano Classic")
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(a.design(), initial)

    def test_arrow_and_category_buttons_use_the_live_row_and_current_page(self):
        a = self.app
        self.key(pg.K_F2)
        self.tap(pg.K_UP)
        self.assertEqual(a.planner.library.index, len(a.catalog) - 1)
        self.tap(pg.K_DOWN)
        self.assertEqual((a.planner.library.index, a.library_page), (0, 0))
        self.tap(pg.K_LEFT)
        self.assertEqual(a.category, "Logic")
        self.tap(pg.K_RIGHT)
        self.assertEqual(a.category, "All")
        self.click((130, 508))
        self.assertEqual((a.planner.library.index, a.library_page), (6, 1))
        self.click(window.ui.category_rect(4).center)
        self.assertEqual((a.category, a.planner.library.index), ("Passives", 0))
        self.tap(pg.K_DOWN, 0)
        self.tap(pg.K_DOWN, 0)
        self.tap(pg.K_UP, .04)
        self.assertEqual(a.planner.library.index, 1)
        selected = window.ui.filtered_parts(a)[1][0]
        self.tap(pg.K_RETURN)
        self.assertEqual(a.bench.armed, selected)

    def test_first_filtered_page_is_drawn_without_waiting_for_a_deferred_gui_event(self):
        a = self.app
        self.key(pg.K_F2)
        self.key(pg.K_END)
        self.assertGreater(a.library_page, 10)
        self.tap(pg.K_f)
        self.type_text("Pico")
        self.assertEqual(a.library_page, 0)
        self.assertTrue(a.search.is_focused)
        self.assertEqual(len(window.ui.filtered_parts(a)), 3)
        cards = [r for r, _ in a.canvas.targets if r.x == 34 and r.width == 191]
        self.assertEqual(cards, [window.ui.card_rect(n) for n in range(3)])
        self.tap(pg.K_RETURN)
        self.assertFalse(a.search.is_focused)
        self.assertEqual(a.planner.library.index, 0)
        self.assertIsNone(a.bench.armed)
        self.tap(pg.K_DOWN)
        self.tap(pg.K_RETURN)
        self.assertEqual(a.bench.armed, "Raspberry Pi Pico W")

    def test_no_match_and_double_click_on_show_all_never_pick_a_hidden_card(self):
        a = self.app
        self.key(pg.K_F2)
        for choice in ("card", "footer", "keyboard"):
            self.tap(pg.K_f)
            self.type_text("no-such-part")
            self.assertFalse(window.ui.filtered_parts(a))
            if choice == "card":
                for _ in range(2):
                    for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                        self.send(kind, pos=(128, 335), button=1)
                    self.draw(.03)
            elif choice == "footer":
                self.tap(pg.K_RETURN, .04)
                self.tap(pg.K_RETURN, .04)
            else:
                self.key(pg.K_RETURN)
            self.draw(.4)
            self.assertEqual((a.category, a.search.get_text()), ("All", ""))
            self.assertEqual(len(window.ui.filtered_parts(a)), len(a.catalog))
            self.assertTrue(a.planner.panels)
            self.assertFalse(a.bench.armed or a.bench.drag or a.board)

    def test_double_click_on_search_results_pick_and_board_has_one_effect(self):
        a = self.app
        self.key(pg.K_F2)
        for key in (pg.K_f, pg.K_RETURN, pg.K_RETURN):
            self.tap(key, .03)
            self.tap(key, .03)
            self.draw(.35)
            if key == pg.K_f:
                self.assertTrue(a.search.is_focused)
                self.type_text("330")
            self.assertFalse(a.board or a.bench.pending)
        self.assertEqual(a.bench.armed, "330 Ω resistor")
        self.key(pg.K_ESCAPE)
        self.key(pg.K_F2)
        self.tap(pg.K_F2, .05)
        self.tap(pg.K_F2)
        self.assertFalse(a.planner.panels or a.bench.pending or a.board)

    def test_settings_pause_preserves_the_caret_and_selected_text_with_either_input(self):
        a = self.app
        for by_key in (True, False):
            self.key(pg.K_f, pg.KMOD_CTRL)
            self.type_text("Pi")
            if by_key:
                self.key(pg.K_F10)
            else:
                self.click(preferences.GEAR.center)
            self.assertTrue(a.settings_open)
            self.type_text("ignored")
            self.key(pg.K_ESCAPE)
            self.type_text("co")
            self.assertEqual(a.search.get_text(), "Pico")
            a.search.select_range = [2, 4]
            self.key(pg.K_F10)
            self.key(pg.K_F10)
            self.type_text("n")
            self.assertEqual(a.search.get_text(), "Pin")
            self.key(pg.K_ESCAPE)
            self.assertFalse(a.search.is_focused or a.search.get_text())

    def test_a_loose_wire_survives_search_and_resumes_at_the_same_socket(self):
        a, b = self.app, self.app.bench
        self.click(window.AIM.center)
        for k in (pg.K_RETURN, pg.K_DOWN, pg.K_DOWN):
            self.key(k)
        before = b.pending, b.cursor.target, deepcopy(a.design()), len(a.edits.past)
        self.key(pg.K_f, pg.KMOD_CTRL)
        self.type_text("Pico")
        self.key(pg.K_F10)
        self.key(pg.K_ESCAPE)
        self.tap(pg.K_RETURN)
        self.assertIsNone(a.planner.library.index)
        self.assertEqual((b.pending, b.cursor.target, a.design(), len(a.edits.past)), before)
        self.key(pg.K_RETURN)
        self.assertIn(normalized_wire(*before[:2]), b.layout.wires)
        self.assertFalse(b.armed or b.pending)

    def test_typing_does_not_move_the_held_part_under_the_pointer(self):
        a, b = self.app, self.app.bench
        self.key(pg.K_F2)
        self.tap(pg.K_RETURN)
        self.key(pg.K_RIGHT)
        before = b.armed, b.placement.spot, b.placement.keyboard, b.placement.turns
        self.key(pg.K_f, pg.KMOD_CTRL)
        self.move((384, 294))
        self.type_text("330")
        self.key(pg.K_RETURN)
        self.assertEqual((b.armed, b.placement.spot, b.placement.keyboard, b.placement.turns), before)
        self.assertIsNone(a.planner.library.index)
        self.key(pg.K_RETURN)
        self.assertEqual(b.layout.positions["P1"], before[1])

    def test_press_page_marker_and_search_sweep_respect_reduced_motion(self):
        a = self.app
        def samples(rect):
            seen = set()
            for dt in (.01, .033, .038, .04, .044, .06, .16):
                self.draw(dt)
                seen.add(crc32(pg.image.tobytes(self.screen.subsurface(rect), "RGB")))
            self.assertEqual(len(seen) == 1, a.canvas.reduced_motion)
        self.key(pg.K_F2)
        for still in (False, True):
            a.settings["reduced_motion"] = a.canvas.reduced_motion = still
            self.tap(pg.K_DOWN, .01)
            samples(BUTTONS[pg.K_DOWN])
            self.key(pg.K_UP, dt=.01)
            samples(BUTTONS[pg.K_UP])
            self.key(pg.K_PAGEDOWN, dt=.01)
            samples((35, 480, 190, 10))
            self.tap(pg.K_f)
            self.type_text("Nano")
            samples((34, 240, 161, 6))
            self.tap(pg.K_f)
            self.assertEqual(a.search.get_text(), "")
