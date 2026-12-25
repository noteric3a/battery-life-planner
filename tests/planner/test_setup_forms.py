"""Use the live input and draw paths for the battery Sandbox forms."""

from copy import deepcopy
from dataclasses import replace

from tests.planner.test_planner_window import PlannerWindowFixture, pg
from battery_quest.common.wiring import Feed
from battery_quest.workbench.dialogs import CURRENT_FIELDS
from battery_quest.workbench.preset_picker import slot
from battery_quest.workbench.setup_art import BOX


class SetupFormChecks(PlannerWindowFixture):
    def type_in(self, text):
        self.send(pg.TEXTINPUT, text=text)
        self.draw(.16)

    def pack(self):
        self.key(pg.K_b)
        self.key(pg.K_RETURN)
        return self.app.dialogs.panel

    def new_load(self):
        self.key(pg.K_F2)
        self.click((184, 509))
        return self.app.dialogs.panel

    def add_load(self):
        self.new_load()
        self.type_in("Radar")
        self.key(pg.K_TAB)
        for text in ("12", "1", "25"):
            self.key(pg.K_TAB)
            self.type_in(text)
        self.key(pg.K_RETURN, pg.KMOD_CTRL)

    def edit_selected(self):
        self.key(pg.K_e)
        self.click(self.app.edits.actions.buttons[2].center)
        return self.app.dialogs.panel

    def test_invalid_efficiency_reselects_value_and_help_preserves_the_draft(self):
        app = self.app
        initial = deepcopy(app.design())
        form = self.pack()
        self.key(pg.K_RETURN)
        self.type_in("1578")
        self.key(pg.K_RETURN)
        for _ in range(4):
            self.key(pg.K_TAB)
        self.type_in("111")
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        self.assertIn("100%", form.issue)
        self.assertIs(form.focus, form.fields["efficiency"])
        self.assertEqual(app.design(), initial)
        self.assertEqual(len(app.edits.past), 0)
        self.type_in("75")
        self.assertFalse(form.issue)
        self.click(next(b.rect.center for b in form.actions if b.role == "help"))
        self.key(pg.K_SPACE)
        self.assertEqual(app.dialogs.panel.kind, "help")
        self.key(pg.K_ESCAPE)
        self.assertIs(app.dialogs.panel, form)
        self.assertEqual(form.fields["efficiency"].get_text(), "75")
        self.key(pg.K_s, pg.KMOD_CTRL)
        self.assertEqual((app.supply.capacity_mah, app.supply.efficiency), (500, .75))
        self.assertEqual(len(app.edits.past), 1)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(app.design(), initial)

    def test_cancel_custom_creates_neither_a_part_nor_an_undo_step(self):
        initial = deepcopy(self.app.design())
        form = self.new_load()
        self.type_in("Draft")
        self.key(pg.K_s, pg.KMOD_CTRL)
        self.assertIs(form.invalid, form.fields[CURRENT_FIELDS[0]])
        self.key(pg.K_ESCAPE)
        self.assertFalse(self.app.dialogs.open)
        self.assertEqual(self.app.design(), initial)
        self.assertFalse(self.app.edits.past)

    def test_save_places_load_on_large_board_as_one_edit(self):
        app = self.app
        initial = deepcopy(app.design())
        self.add_load()
        self.assertFalse(app.planner.panels)
        self.assertEqual(app.board["P1"].label, "Radar")
        self.assertEqual(app.board["P1"].profile.component("Radar").average_ma(), 3.75)
        self.assertIn("P1", app.board.wiring.positions)
        self.assertEqual(app.bench.selected, "P1")
        self.assertEqual(len(app.edits.past), 1)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(app.design(), initial)

    def test_confirmation_cancels_back_to_the_draft_and_undo_restores_the_saved_part(self):
        self.add_load()
        app = self.app
        initial = deepcopy(app.design())
        form = self.edit_selected()
        self.type_in("Current station")
        remove = next(b.rect.center for b in form.actions if b.role == "danger")
        self.click(remove)
        self.assertEqual(app.dialogs.panel.focus.role, "cancel")
        self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=0, repeat=True)
        self.assertEqual(app.dialogs.panel.kind, "confirm")
        self.key(pg.K_RETURN)
        self.assertIs(app.dialogs.panel, form)
        self.assertEqual(form.fields["name"].get_text(), "Current station")
        self.assertEqual(app.design(), initial)
        self.click(remove)
        self.key(pg.K_RIGHT)
        self.key(pg.K_RETURN)
        self.assertFalse(app.dialogs.open)
        self.assertFalse(app.board)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(app.design(), initial)

    def test_preset_search_reset_mouse_and_escape_do_not_apply_unselected_items(self):
        form = self.new_load()
        self.click(form.selector.rect.center)
        self.type_in("qzxzz")
        self.assertFalse(form.picker.names)
        self.key(pg.K_RETURN)
        self.assertEqual(len(form.picker.names), len(self.app.catalog)+1)
        self.type_in("330")
        self.click(slot(0).center)
        self.assertEqual(form.profile.ohms, 330)
        self.key(pg.K_RETURN)
        self.type_in("pico")
        self.key(pg.K_ESCAPE)
        self.assertEqual(form.profile.ohms, 330)
        self.assertIs(form.focus, form.selector)
        self.key(pg.K_ESCAPE)
        self.assertFalse(self.app.board)

    def test_sample_enter_and_save_resistance_are_separate_commands(self):
        self.new_load()
        self.key(pg.K_TAB)
        self.key(pg.K_RETURN)
        self.type_in("330")
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        form = self.edit_selected()
        self.assertEqual(form.kind, "resistor")
        self.click(list(form.presets)[3].rect.center)
        self.assertEqual(form.fields["ohms"].get_text(), "4700")
        self.assertEqual(self.app.board["P1"].profile.ohms, 330)
        self.click(form.fields["ohms"].get_abs_rect().center)
        self.key(pg.K_RETURN)
        self.assertIs(form.focus, form.primary)
        self.key(pg.K_RETURN)
        self.assertEqual(self.app.board["P1"].profile.ohms, 4700)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(self.app.board["P1"].profile.ohms, 330)

    def test_rapid_click_uses_the_latest_filter_or_scrolled_page(self):
        form = self.new_load()
        self.key(pg.K_TAB)
        self.key(pg.K_RETURN)
        self.send(pg.TEXTINPUT, text="330")
        self.click(slot(0).center)
        self.assertEqual(form.profile.ohms, 330)
        self.key(pg.K_RETURN)
        self.key(pg.K_END)
        self.send(pg.MOUSEWHEEL, x=0, y=1)
        expected = form.picker.names[form.picker.start]
        self.click(slot(0).center)
        self.assertEqual(form.selector.text, expected)
        self.assertFalse(self.app.edits.past)

    def test_duplicate_rail_preserves_the_supply_and_board_number_must_be_whole(self):
        app = self.app
        app.board.wiring.set_feed("other", Feed("Lower", 0, True, 3.3))
        before = deepcopy(app.design())
        self.key(pg.K_b)
        self.key(pg.K_END)
        self.key(pg.K_RETURN)
        self.click((823, 599))
        form = app.dialogs.panel
        self.key(pg.K_TAB)
        self.type_in("1.5")
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        self.assertIs(form.invalid, form.fields["page"])
        self.type_in("1")
        self.key(pg.K_TAB)
        self.key(pg.K_TAB)
        self.key(pg.K_RIGHT)
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        self.assertIn("already", form.issue)
        self.assertEqual(app.design(), before)
        self.assertFalse(app.edits.past)
        self.key(pg.K_LEFT)
        self.click(list(form.presets)[1].rect.center)
        self.click(form.primary.rect.center)
        self.assertEqual(app.rail_output()[1].voltage, 3.3)
        self.assertEqual(len(app.edits.past), 1)

    def test_losing_focus_stops_input_and_dismiss_click_does_not_leak_to_board(self):
        form = self.pack()
        self.key(pg.K_TAB)
        self.send(pg.WINDOWFOCUSLOST)
        self.type_in("333")
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        self.assertIs(self.app.dialogs.panel, form)
        self.assertNotEqual(form.focus.get_text(), "333")
        self.send(pg.WINDOWFOCUSGAINED)
        self.key(pg.K_F10)
        self.assertFalse(self.app.settings_open)
        pos = next(b.rect.center for b in form.actions if b.role == "cancel")
        for _ in range(2):
            self.send(pg.MOUSEBUTTONDOWN, pos=pos, button=1)
            self.send(pg.MOUSEBUTTONUP, pos=pos, button=1)
        self.draw()
        self.assertFalse(self.app.dialogs.open)
        self.assertFalse(self.app.bench.pending)
        self.assertFalse(self.app.edits.past)

    def test_unchanged_fields_keep_full_precision(self):
        app = self.app
        app.target = 192.123456789
        app.supply = replace(app.supply, product=None, capacity_mah=1000.123456789, efficiency=.9234567890123456)
        original = deepcopy(app.design())
        self.pack()
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        self.assertEqual(app.design(), original)
        self.assertFalse(app.edits.past)

    def test_close_while_reading_help_protects_the_draft_then_the_saved_design(self):
        self.add_load()
        app = self.app
        form = self.pack()
        self.key(pg.K_TAB)
        self.type_in("550")
        self.click(next(b.rect.center for b in form.actions if b.role == "help"))
        for _ in range(2):
            self.send(pg.QUIT)
            self.draw()
        self.assertTrue(app.dialogs.panel.discard_prompt)
        self.key(pg.K_ESCAPE)
        self.assertIs(app.dialogs.panel, form)
        self.assertEqual(form.fields["capacity_mah"].get_text(), "550")
        self.send(pg.QUIT)
        self.draw()
        self.key(pg.K_RIGHT)
        self.key(pg.K_RETURN)
        self.assertTrue(app.quit_open)
        self.key(pg.K_ESCAPE)
        self.assertTrue(app.running)
        self.assertFalse(app.dialogs.open)
        self.assertNotEqual(app.supply.capacity_mah, 550)
        self.assertEqual(app.board["P1"].label, "Radar")

    def test_chooser_has_a_transition_and_stays_still_in_reduced_motion(self):
        for reduced in (False, True):
            self.app.canvas.reduced_motion = self.app.settings["reduced_motion"] = reduced
            self.pack()
            self.draw(.5)
            self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=0)
            samples = set()
            for _ in range(10):
                self.draw(.025)
                samples.add(hash(pg.image.tobytes(self.screen.subsurface(BOX), "RGB")))
            self.assertEqual(len(samples) == 1, reduced)
            self.key(pg.K_ESCAPE)
            self.key(pg.K_ESCAPE)
