"""Make a physical change only after reviewing the exact mounted circuit."""

from copy import deepcopy
from unittest.mock import patch

from battery_quest.common.wiring import hole, pin_end, normalized_wire
from tests.planner.test_planner_window import PlannerWindowFixture, pg


class LoadReviewChecks(PlannerWindowFixture):
    def setUp(self):
        super().setUp()
        self.app.pico_example()
        b = self.app.bench
        b.select(["P2"])
        self.draw()
        b.zoom(3.5, b.camera.screen(b.rect("P2").center))
        self.draw()

    def edit(self):
        a = self.app
        self.key(pg.K_e)
        i = next(i for i, (name, _) in enumerate(a.edits.menu[1]) if name == "Edit load")
        self.click(a.edits.actions.buttons[i].center)
        return a.dialogs.panel

    def preset(self, name):
        form = self.app.dialogs.panel
        self.click(form.selector.rect.center)
        self.send(pg.TEXTINPUT, text=name)
        self.draw()
        self.key(pg.K_RETURN)

    def test_custom_load_uses_one_preview_for_pads_wires_position_and_undo(self):
        a = self.app
        b = a.bench
        direct = normalized_wire(b.pad_holes[pin_end("P2", "A")], hole(0, 24, 8))
        neighbor = normalized_wire(hole(0, 25, 9), hole(0, 28, 9))
        b.layout.wires.update((direct, neighbor))
        b.layout.paint(direct, "Orange")
        b.layout.paint(neighbor, "Blue")
        b.refresh()
        self.draw()
        original, depth = deepcopy(a.design()), len(a.edits.past)
        crop = b.camera.crop.copy()
        form = self.edit()
        self.send(pg.TEXTINPUT, text="Pier light")
        self.preset("330")
        self.assertEqual(form.primary.text, "Review change")
        self.assertIn("3 wires", form.blurb)
        self.key(pg.K_TAB)
        self.send(pg.TEXTINPUT, text="6.5")
        values = form.values()
        self.click(form.primary.rect.center)
        review = a.dialogs.panel
        plan = review.change
        self.assertEqual(len(plan.removed), 3)
        self.assertIn(direct, plan.removed)
        for wire in plan.removed:
            for point in b.routes[wire]:
                self.assertTrue(plan.before.camera.crop.collidepoint(point))
        self.key(pg.K_a)
        self.assertEqual(plan.before.camera.crop, plan.after.camera.crop)
        self.assertEqual(plan.after.layout.colors, {neighbor: "Blue"})
        self.assertEqual(plan.after.board["P2"].profile.active_ma, 6.5)
        self.assertEqual(plan.name, "Pier light")
        self.assertEqual(a.design(), original)
        self.assertEqual(b.camera.crop, crop)
        self.assertEqual(len(a.edits.past), depth)
        self.click(review.controls[0].rect.center)
        self.assertIs(a.dialogs.panel, form)
        self.assertEqual(form.values(), values)
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        review = a.dialogs.panel
        self.click(review.primary.rect.center)
        self.assertFalse(a.dialogs.open)
        self.assertEqual(len(a.edits.past), depth + 1)
        self.assertEqual((a.board["P2"], b.layout), (plan.draft["P2"], plan.draft.wiring))
        self.assertTrue(b.camera.crop.contains(b.rect("P2")))
        self.assertEqual(b.motion.pasted, ("P2",))
        applied = deepcopy(a.design())
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(a.design(), original)
        self.assertEqual((a.bench.camera.crop, a.bench.camera.zoom), (crop, 3.5))
        self.key(pg.K_y, pg.KMOD_CTRL)
        self.assertEqual(a.design(), applied)

    def test_history_footer_names_which_current_returned_to_the_powered_load(self):
        a = self.app
        a.bench.fit_all()
        a.bench.select(["P1"])
        self.draw()
        for current in (24, 36, 48):
            form = self.edit()
            field = form.fields["Active current (mA)"]
            self.click(field.get_abs_rect().center)
            self.key(pg.K_a, pg.KMOD_CTRL)
            self.send(pg.TEXTINPUT, text=str(current))
            self.key(pg.K_RETURN, pg.KMOD_CTRL)
            self.assertEqual(a.board["P1"].profile.active_ma, current)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.key(pg.K_F2)
        focused_card = a.planner.library.index
        self.assertIsNotNone(focused_card)
        for key, value, direction in ((pg.K_z, 24, "Undo"), (pg.K_y, 36, "Redo")):
            with patch.object(a.canvas, "text", wraps=a.canvas.text) as labels:
                self.key(key, pg.KMOD_CTRL)
            drawn = {call.args[0] for call in labels.call_args_list}
            self.assertTrue({direction, f"P1 · {value} mA active"} <= drawn)
            self.assertEqual(a.planner.library.index, focused_card)
            self.assertEqual(a.board["P1"].profile.active_ma, value)
            self.assertTrue(a.bench.nets.power_led_on("P2"))
            self.assertTrue(a.edits.past and a.edits.future)
        with patch("battery_quest.workbench.game.save_board", side_effect=OSError("Storage unavailable")):
            self.key(pg.K_s, pg.KMOD_CTRL)
        warning = a.file_result
        self.assertTrue(warning.failed and warning.visible(a))
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(a.board["P1"].profile.active_ma, 24)
        self.assertIs(a.file_result, warning)
        self.assertTrue(warning.visible(a) and a.battery_write_error)
        self.key(pg.K_s, pg.KMOD_CTRL)
        self.assertFalse(a.battery_write_error)
        self.assertEqual(a.file_result.label, "Saved")
        self.assertTrue(a.file_result.visible(a))

    def test_queued_accept_cannot_confirm_a_hidden_preview(self):
        a = self.app
        original = deepcopy(a.design())
        self.edit()
        self.preset("330")
        self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=pg.KMOD_CTRL)
        for key in (pg.K_RIGHT, pg.K_KP_ENTER, pg.K_RETURN):
            self.send(pg.KEYDOWN, key=key, mod=0)
        self.draw()
        review = a.dialogs.panel
        self.assertIs(review.focus, review.compare)
        self.key(pg.K_RETURN)
        self.assertTrue(review.change.after)
        self.assertEqual(a.design(), original)
        self.key(pg.K_RIGHT)
        self.key(pg.K_RETURN)
        self.assertFalse(a.dialogs.open)
        self.assertEqual(a.board["P2"].label, "330 Ω resistor")

    def test_original_preset_and_same_shape_never_disconnect_the_part(self):
        a = self.app
        original, depth = deepcopy(a.design()), len(a.edits.past)
        form = self.edit()
        self.preset("330")
        self.preset("Original")
        self.assertEqual(form.primary.text, "Save load")
        self.assertEqual(form.values(), form.initial_values)
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        self.assertFalse(a.dialogs.open)
        self.assertEqual(len(a.edits.past), depth)
        self.edit()
        self.send(pg.TEXTINPUT, text="Harbor beacon")
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        self.assertFalse(a.dialogs.open)
        self.assertEqual(a.board["P2"].label, "Harbor beacon")
        self.assertTrue(a.bench.nets.power_led_on("P2"))
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(a.design(), original)

    def test_escape_and_quit_keep_the_unsaved_form_and_pin_map(self):
        a = self.app
        a.bench.select(["P1"])
        original = deepcopy(a.design())
        self.key(pg.K_p)
        self.click((726, 633))
        form = a.dialogs.panel
        self.preset("330")
        values = form.values()
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        self.key(pg.K_ESCAPE)
        self.assertIs(a.dialogs.panel, form)
        self.key(pg.K_s, pg.KMOD_CTRL)
        self.send(pg.QUIT)
        self.draw()
        self.assertTrue(a.dialogs.panel.discard_prompt)
        self.key(pg.K_ESCAPE)
        self.assertTrue(a.running)
        self.assertIs(a.dialogs.panel, form)
        self.assertEqual(form.values(), values)
        self.assertEqual(a.pin_ref, "P1")
        self.assertEqual(a.design(), original)
        self.key(pg.K_s, pg.KMOD_CTRL)
        self.click(a.dialogs.panel.primary.rect.center)
        self.assertIsNone(a.pin_ref)
        self.assertEqual(a.board["P1"].profile.ohms, 330)
        self.assertEqual(a.bench.refs(), {"P1"})
        self.assertTrue(a.bench.camera.crop.contains(a.bench.rect("P1")))

    def test_review_pulses_until_settled_and_reduced_motion_is_static(self):
        a = self.app
        for steady in (False, True):
            a.settings["reduced_motion"] = a.canvas.reduced_motion = steady
            self.edit()
            self.preset("330")
            self.key(pg.K_RETURN, pg.KMOD_CTRL, .01)
            image = pg.image.tobytes(self.screen, "RGB")
            self.draw(.13)
            self.assertEqual(image == pg.image.tobytes(self.screen, "RGB"), steady)
            self.key(pg.K_ESCAPE)
            self.key(pg.K_ESCAPE)
