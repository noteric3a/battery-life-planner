"""Exercise project actions through the actual Sandbox controls and event loop."""

from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from battery_quest.common.wiring import hole, normalized_wire, strip
from battery_quest.planner.breadboard import read_board
from battery_quest.workbench.dialogs import CURRENT_FIELDS
from battery_quest.workbench.setup_art import IMPORT, action_rect
from tests.planner.test_planner_window import PlannerWindowFixture, pg, window


class ProjectActions(PlannerWindowFixture):
    def view(self):
        b = self.app.bench
        return b.page, b.camera.crop.copy(), b.camera.zoom, b.refs(), b.selected_wire, b.cursor.target

    def document(self, names=("Raspberry Pi Pico", "Kingbright WP7113ID", "Timer")):
        path = self.app.output_dir / "Dock & light.xml"
        parts = "".join(f'<comp ref="U{i}"><value>{name}</value></comp>' for i, name in enumerate(names, 1))
        path.write_text(f"<export><components>{parts}</components></export>", encoding="utf8")
        return path

    def drop(self, path):
        self.send(pg.DROPFILE, file=str(path))
        self.draw(.04)

    def zoom_in(self):
        self.app.pico_example()
        b = self.app.bench
        b.select(["P2"])
        self.draw()
        b.zoom(3.5, b.camera.screen(b.rect("P2").center))
        self.draw()
        return b

    def test_custom_draft_lands_in_view_on_unused_strips_without_replacing_the_copy(self):
        a = self.app
        b = self.zoom_in()
        previous = self.view()
        self.key(pg.K_c, pg.KMOD_CTRL)
        clipboard = a.edits.clipboard
        taken = {strip(pad) for pad in b.pad_holes.values()}
        taken.update(strip(e) for wire in b.layout.wires for e in wire if e[0] == "hole")
        self.key(pg.K_F2)
        self.click((181, 508))
        self.send(pg.TEXTINPUT, text="Radar")
        self.key(pg.K_TAB)
        self.key(pg.K_TAB)
        self.send(pg.TEXTINPUT, text="12")
        self.key(pg.K_RETURN, pg.KMOD_CTRL, .06)
        self.assertEqual((b.selected, a.board["P3"].label), ("P3", "Radar"))
        self.assertEqual(b.motion.pasted, ("P3",))
        self.assertIs(a.edits.clipboard, clipboard)
        self.assertTrue(b.camera.crop.contains(b.rect("P3")))
        for end, pad in b.pad_holes.items():
            if end[1] == "P3":
                self.assertNotIn(strip(pad), taken)
                self.assertTrue(b.camera.crop.contains(pg.Rect(b.point(pad), (1, 1)).inflate(16, 16)))
        after = self.view()
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(self.view(), previous)
        self.key(pg.K_y, pg.KMOD_CTRL)
        self.assertEqual(self.view(), after)

    def test_dropped_project_preserves_the_live_board_until_confirm_and_undo_restores_the_view(self):
        a = self.app
        b = self.zoom_in()
        original, before = deepcopy(a.design()), self.view()
        depth = len(a.edits.past)
        self.key(pg.K_F2)
        path = self.document()
        self.drop(path)
        form = a.dialogs.panel
        self.assertEqual((form.kind, form.focus.role), ("import", "cancel"))
        self.assertEqual((form.import_preview[0], form.import_preview[2]), (path.name, 1))
        self.key(pg.K_RETURN)
        self.assertFalse(a.dialogs.open)
        self.assertEqual((a.design(), self.view(), len(a.edits.past)), (original, before, depth))
        self.drop(path)
        self.key(pg.K_RIGHT)
        self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=0, repeat=True)
        self.assertIs(a.bench, b)
        self.key(pg.K_RETURN)
        self.assertEqual(set(a.board), {"U1", "U2", "U3"})
        self.assertTrue(a.file_result.visible(a))
        self.assertIsNone(a.planner.library.index)
        self.assertEqual(len(a.edits.past), depth + 1)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual((a.design(), self.view()), (original, before))

    def test_cancelled_import_preview_covers_mouse_and_aimed_wire_until_redraw(self):
        a = self.app
        start, aimed = hole(0, 8, 4), hole(0, 14, 4)
        self.click(self.point(start))
        self.move(self.point(aimed))
        self.key(pg.K_w)
        before = deepcopy(a.design()), len(a.edits.past)
        self.assertEqual((a.bench.pending, a.bench.cursor.target), (start, aimed))
        self.assertTrue(IMPORT.collidepoint(self.point(aimed)))
        self.drop(self.document())
        self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
        self.assertIsNone(a.dialogs.panel)
        self.send(pg.KEYDOWN, key=pg.K_KP_ENTER, mod=0)
        self.assertEqual((a.bench.pending, a.bench.cursor.target), (start, aimed))
        for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.send(event, pos=self.point(aimed), button=1)
        self.assertEqual((a.design(), len(a.edits.past)), before)

        self.draw(.025)
        self.key(pg.K_KP_ENTER)
        self.assertIn(normalized_wire(start, aimed), a.bench.layout.wires)
        self.assertEqual(len(a.edits.past), before[1] + 1)

    def test_accepted_import_preview_ignores_two_covered_sockets_until_redraw(self):
        a = self.app
        self.zoom_in()
        old, view, depth = deepcopy(a.design()), self.view(), len(a.edits.past)
        self.drop(self.document(("330 Ω resistor",)))
        accept = action_rect("import", "danger").center
        for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.send(event, pos=accept, button=1)
        self.assertIsNone(a.dialogs.panel)
        self.assertEqual(set(a.board), {"U1"})
        wires = a.bench.layout.wires.copy()
        contacts = hole(0, 0, 8), hole(0, 3, 8)
        for h in contacts:
            point = self.point(h)
            self.assertTrue(IMPORT.collidepoint(point))
            for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                self.send(event, pos=point, button=1)
        self.assertEqual((a.bench.layout.wires, a.bench.pending, len(a.edits.past)), (wires, None, depth + 1))

        self.draw(.025)
        for h in contacts:
            self.click(self.point(h))
        self.assertEqual(a.bench.layout.wires, wires | {normalized_wire(*contacts)})
        self.assertEqual(len(a.edits.past), depth + 2)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(a.bench.layout.wires, wires)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual((a.design(), self.view(), len(a.edits.past)), (old, view, depth))

    def test_cancelled_import_keeps_the_painted_shadow_over_a_contact(self):
        a = self.app
        start, target = hole(0, 8, 4), hole(0, 20, 6)
        self.click(window.ZOOM_IN.center)
        x, _ = self.point(target)
        grip = (660, 350)
        distance = IMPORT.right + 2 - x
        self.send(pg.MOUSEBUTTONDOWN, pos=grip, button=2)
        release = (grip[0] + distance, grip[1])
        self.send(pg.MOUSEMOTION, pos=release, rel=(distance, 0), buttons=(0, 1, 0))
        self.send(pg.MOUSEBUTTONUP, pos=release, button=2)
        self.draw()
        point = self.point(target)
        self.assertFalse(IMPORT.collidepoint(point))
        self.assertTrue(IMPORT.move(5, 6).collidepoint(point))
        self.click(self.point(start))
        self.assertEqual(a.bench.pending, start)
        before = deepcopy(a.design()), len(a.edits.past)
        self.drop(self.document())
        self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=0)
        self.assertFalse(a.dialogs.open)
        for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.send(event, pos=point, button=1)
        self.assertEqual((a.design(), len(a.edits.past)), before)
        self.assertEqual(a.bench.pending, start)

        self.draw(.025)
        self.click(point)
        self.assertIn(normalized_wire(start, target), a.bench.layout.wires)

    def test_rejected_import_and_cancelled_review_keep_armed_wire_and_history(self):
        a = self.app
        self.click(self.point(hole(0, 17, 4)))
        pending = a.bench.pending
        self.assertTrue(pending)
        path = self.document()
        self.drop(path)
        self.key(pg.K_ESCAPE)
        path.write_text("<export>", encoding="utf8")
        self.drop(path)
        self.assertTrue(a.file_result.failed and a.file_result.visible(a))
        self.assertIn("Import failed", a.notice)
        self.assertFalse(a.dialogs.open or a.edits.past)
        self.assertEqual(a.bench.pending, pending)

    def test_review_lands_on_the_current_field_and_cancel_restores_the_zoom_and_cursor(self):
        a = self.app
        self.drop(self.document(("Timer", "Motor")))
        self.key(pg.K_RIGHT)
        self.key(pg.K_RETURN)
        b = a.bench
        original = deepcopy(a.design())
        b.select(["U2"])
        b.zoom(3.5, self.point(hole(0, 28, 9)))
        b.cursor.aim(b, hole(0, 28, 9))
        self.draw()
        previous = self.view()
        self.assertFalse(b.camera.crop.contains(b.rect("U1")))
        self.key(pg.K_i)
        form = a.dialogs.panel
        self.assertIs(form.focus, form.fields[CURRENT_FIELDS[0]])
        self.assertTrue(b.camera.crop.contains(b.rect("U1")))
        self.send(pg.TEXTINPUT, text="4.5")
        self.key(pg.K_ESCAPE)
        self.assertEqual((a.design(), self.view()), (original, previous))
        self.key(pg.K_i)
        self.send(pg.TEXTINPUT, text="4.5")
        self.key(pg.K_s, pg.KMOD_CTRL, .04)
        self.assertEqual(a.board["U1"].profile.active_ma, 4.5)
        self.assertEqual(b.motion.pasted, ("U1",))
        self.assertEqual(a.board.wiring, original[1])
        self.key(pg.K_i)
        self.assertEqual(b.selected, "U2")
        self.key(pg.K_ESCAPE)
        self.assertEqual(b.selected, "U1")

    def pump(self):
        for _ in range(6):
            for event in pg.event.get():
                self.app.event(event)
            self.draw(1/60)

    def test_picker_uses_native_events_then_preview_and_escape_cannot_pick_a_file(self):
        a = self.app
        a.dialogs.folder = a.output_dir
        self.document()
        self.key(pg.K_F2)
        self.click((908, 133))
        self.key(pg.K_ESCAPE)
        self.assertFalse(a.dialogs.open)
        self.click((908, 133))
        self.pump()
        browser = a.dialogs.window
        for index, (key, _, _) in enumerate(browser.keys):
            self.assertTrue(browser.rect.contains(key.rect))
            self.assertFalse(any(key.rect.colliderect(b.rect) for b, _, _ in browser.keys[:index]))
        self.assertFalse(browser.ok_button.is_enabled)
        rect = browser.file_selection_list.get_abs_rect()
        self.click((rect.x + 24, rect.y + 12))
        self.pump()
        self.assertTrue(browser.ok_button.is_enabled)
        self.click(browser.ok_button.rect.center)
        self.pump()
        self.assertEqual(a.dialogs.panel.kind, "import")
        self.key(pg.K_ESCAPE)
        self.assertFalse(a.board or a.bench.pending or a.edits.past)

    def test_keyboard_open_preview_and_cancel_do_not_replace_the_circuit(self):
        a = self.app
        b = self.zoom_in()
        a.dialogs.folder = a.output_dir
        self.document()
        self.key(pg.K_o, pg.KMOD_CTRL)
        picker = a.dialogs.window
        self.key(pg.K_RETURN)
        self.assertIs(picker, a.dialogs.window)
        rect = picker.file_selection_list.get_abs_rect()
        self.click((rect.x + 25, rect.y + 11))
        self.pump()
        self.key(pg.K_RETURN)
        self.assertEqual(a.dialogs.panel.kind, "import")
        self.assertFalse(picker.alive())
        self.key(pg.K_ESCAPE)
        self.pump()
        self.assertIs(b, a.bench)
        self.assertFalse(a.dialogs.open)
        self.assertEqual(b.camera.zoom, 3.5)

    def test_file_picker_can_confirm_an_import_only_after_its_preview_paints(self):
        a = self.app
        self.zoom_in()
        before = deepcopy(a.design()), self.view(), len(a.edits.past)
        a.dialogs.folder = a.output_dir
        incoming = self.document(("330 Ω resistor",))
        self.key(pg.K_o, pg.KMOD_CTRL)
        picker = a.dialogs.window
        row = picker.file_selection_list.item_list[0]["button_element"]
        self.click(row.get_abs_rect().center)
        self.pump()
        self.assertEqual(picker.current_file_path, incoming)
        self.assertTrue(picker.ok_button.is_enabled)

        self.send(pg.KEYDOWN, key=pg.K_KP_ENTER, mod=0)
        preview = a.dialogs.panel
        self.assertEqual(preview.kind, "import")
        accept = action_rect("import", "danger").center
        for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.send(event, pos=accept, button=1)
        self.assertIs(a.dialogs.panel, preview)
        for key in (pg.K_RIGHT, pg.K_KP_ENTER):
            self.send(pg.KEYDOWN, key=key, mod=0)
        a.dialogs.confirm_action()
        self.assertIs(a.dialogs.panel, preview)
        self.assertEqual(preview.focus.role, "cancel")
        self.assertEqual((a.design(), self.view(), len(a.edits.past)), before)

        self.draw(.025)
        self.click(accept)
        self.assertIsNone(a.dialogs.panel)
        self.assertEqual(set(a.board), {"U1"})
        self.assertEqual(len(a.edits.past), before[2] + 1)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual((a.design(), self.view(), len(a.edits.past)), before)

    def test_cancelling_picker_or_unpainted_preview_keeps_the_painted_picker_cover(self):
        a = self.app
        start, behind = hole(0, 8, 4), hole(0, 14, 4)
        self.click(self.point(start))
        before = deepcopy(a.design()), len(a.edits.past)
        a.dialogs.folder = a.output_dir
        self.document()
        point = self.point(behind)
        for preview in (False, True):
            with self.subTest(preview=preview):
                self.key(pg.K_o, pg.KMOD_CTRL)
                picker = a.dialogs.window
                self.assertTrue(picker.rect.collidepoint(point))
                if preview:
                    row = picker.file_selection_list.item_list[0]["button_element"]
                    self.click(row.get_abs_rect().center)
                    self.pump()
                    self.send(pg.KEYDOWN, key=pg.K_KP_ENTER, mod=0)
                    self.assertEqual(a.dialogs.panel.kind, "import")
                self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
                self.assertFalse(a.dialogs.open)
                for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                    self.send(event, pos=point, button=1)
                self.assertEqual((a.design(), len(a.edits.past), a.bench.pending), (*before, start))
                self.draw(.025)

        self.click(point)
        self.assertIn(normalized_wire(start, behind), a.bench.layout.wires)
        self.assertEqual(len(a.edits.past), before[1] + 1)

    def test_picker_and_drop_both_preview_a_mixed_case_extension(self):
        a = self.app
        b = self.zoom_in()
        before = deepcopy(a.design()), self.view(), len(a.edits.past)
        folder = a.output_dir / "designs"
        folder.mkdir()
        path = self.document().rename(folder / "Lighthouse.XmL")
        (folder / "notes.txt").write_text("A non-design file.", encoding="utf8")
        a.dialogs.folder = folder
        self.key(pg.K_o, pg.KMOD_CTRL)
        picker = a.dialogs.window
        rows = picker.file_selection_list.item_list
        self.assertEqual([row["text"] for row in rows], [path.name])
        self.click(rows[0]["button_element"].get_abs_rect().center)
        self.pump()
        self.key(pg.K_RETURN)
        picker_preview = a.dialogs.panel.import_preview
        self.assertEqual(picker_preview[0], path.name)
        self.key(pg.K_ESCAPE)
        self.drop(path)
        self.assertEqual(a.dialogs.panel.import_preview, picker_preview)
        self.key(pg.K_ESCAPE)
        self.assertIs(a.bench, b)
        self.assertEqual((a.design(), self.view(), len(a.edits.past)), before)

    def test_reduced_motion_preview_and_failed_save_stay_still(self):
        a = self.app
        a.canvas.reduced_motion = a.settings["reduced_motion"] = True
        self.drop(self.document(("BME280", "BME280", "BME280", "Timer")))
        frame = pg.image.tobytes(self.screen, "RGB")
        self.draw(.18)
        self.assertEqual(frame, pg.image.tobytes(self.screen, "RGB"))
        self.key(pg.K_RIGHT)
        self.key(pg.K_RETURN)
        self.click(window.HOME.center)
        self.key(pg.K_RIGHT)
        with patch.object(Path, "replace", side_effect=PermissionError):
            self.key(pg.K_RETURN, dt=.03)
        frame = pg.image.tobytes(self.screen, "RGB")
        self.draw(.18)
        self.assertEqual(frame, pg.image.tobytes(self.screen, "RGB"))
        self.assertEqual(a.dialogs.panel.primary.text, "Retry save")
        self.key(pg.K_ESCAPE)
        self.assertTrue(a.battery_write_error)
        self.assertEqual(len(a.board), 4)

    def test_library_and_failed_run_yield_to_a_save_error_then_restore_the_warning(self):
        a = self.app
        self.key(pg.K_t)
        blocked = a.error
        self.assertTrue(blocked)
        self.key(pg.K_F2)
        self.assertIsNotNone(a.planner.library.index)
        with patch.object(Path, "replace", side_effect=PermissionError("Disk locked")):
            self.key(pg.K_s, pg.KMOD_CTRL)
        self.assertTrue(a.file_result.visible(a) and a.file_result.failed)
        self.assertIn("Disk locked", a.file_result.message)
        self.key(pg.K_f, pg.KMOD_CTRL)
        self.assertTrue(a.search.is_focused)
        self.key(pg.K_s, pg.KMOD_CTRL)
        self.assertTrue(a.save_path.exists() and a.file_result.visible(a))
        self.assertFalse(a.file_result.failed)
        self.draw(3.2)
        self.assertFalse(a.file_result.visible(a))
        self.assertEqual(a.error, blocked)

    def test_leave_retries_only_after_the_save_can_replace_the_previous_design(self):
        a = self.app
        self.click(window.SAVE.center)
        old = a.save_path.read_bytes()
        self.zoom_in()
        dirty = deepcopy(a.design())
        self.click(window.HOME.center)
        self.key(pg.K_RETURN)
        self.assertEqual(a.view, "editor")
        self.click(window.HOME.center)
        form = a.dialogs.panel
        self.key(pg.K_RIGHT)
        self.assertIs(form.focus, form.primary)
        with patch.object(Path, "replace", side_effect=PermissionError("Disk locked")):
            self.key(pg.K_RETURN)
        self.assertIs(a.dialogs.panel, form)
        self.assertEqual(form.primary.text, "Retry save")
        self.assertEqual(a.save_path.read_bytes(), old)
        self.assertEqual(a.design(), dirty)
        self.assertNotEqual(a.clean_design, dirty)
        self.click(form.primary.rect.center)
        self.assertEqual(a.view, "home")
        self.assertEqual(a.clean_design, dirty)
        saved, *_ = read_board(a.save_path)
        self.assertEqual(set(saved), {"P1", "P2"})
        self.assertEqual(saved.wiring, dirty[1])

    def test_save_leave_and_reopen_match_the_example_including_the_custom_timer(self):
        a = self.app
        self.drop(Path(__file__).resolve().parents[2] / "examples" / "harbor-light.xml")
        self.key(pg.K_RIGHT)
        self.key(pg.K_RETURN)
        self.key(pg.K_i)
        self.send(pg.TEXTINPUT, text="5.4")
        self.key(pg.K_s, pg.KMOD_CTRL)
        expected = deepcopy(a.design())
        self.assertEqual(set(a.board), a.bench.nets.powered)
        self.click(window.HOME.center)
        self.key(pg.K_RIGHT)
        self.key(pg.K_RETURN)
        self.assertEqual(a.view, "home")
        self.click((640, 581))
        self.assertEqual(a.design(), expected)
        self.assertEqual(a.clean_design, expected)
        self.assertFalse(a.pending_quit_saves())
        self.key(pg.K_t)
        self.assertEqual(a.view, "graph")
