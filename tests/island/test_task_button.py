"""Exercise the raised task in both board views, including a mouse to keyboard handoff."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.common.console import font
from battery_quest.common.wiring import hole
from battery_quest.island import task_sheet
from battery_quest.island.island_meter import sample
from battery_quest.workbench import dock_tasks
from battery_quest.workbench.drawer_keys import CHECKLIST
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui


class TaskButtonChecks(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(pg.display, "get_window_size", return_value=(640, 392)))

    def current(self):
        active = [r for r, _ in self.g.c.targets if CHECKLIST.contains(r)]
        self.assertEqual(len(active), 1)
        return active[0]

    def ready_row(self):
        self.begin(8, True)
        self.key(pg.K_1)
        self.key(pg.K_2)
        self.assertTrue(self.g.can_record)
        self.assertEqual(self.g.stage, 0)

    def focused_task_caption(self):
        with patch.object(board_text, "key_row", wraps=board_text.key_row) as keys:
            self.key(pg.K_F4)
        self.assertEqual(self.ui.menu_keys.focus, self.current())
        return [caption for call in keys.call_args_list for key, caption in call.args[2] if key == "ENTER"]

    def test_focused_goal_names_check_before_enter_runs_it(self):
        self.begin(8)
        g, w = self.g, self.ui
        with patch.object(board_text, "key_row", wraps=board_text.key_row) as keys:
            self.key(pg.K_F4)
        self.assertEqual(w.menu_keys.focus, self.current())
        self.assertTrue(any(("ENTER", "Check circuit") in call.args[2] for call in keys.call_args_list))

        with patch.object(board_text, "key_row", wraps=board_text.key_row) as keys:
            self.key(pg.K_TAB)
        self.assertNotEqual(w.menu_keys.focus, self.current())
        self.assertTrue(any(("ENTER", "Select") in call.args[2] for call in keys.call_args_list))

        self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
        self.assertEqual(w.menu_keys.focus, self.current())
        with patch.object(g, "check", wraps=g.check) as check:
            self.key(pg.K_RETURN, delay=.01)
        check.assert_called_once_with()
        self.assertIsNone(w.drawer)

    def test_focused_ready_observation_names_check_task(self):
        for docked in (False, True):
            with self.subTest(docked=docked):
                self.ready_row()
                if docked:
                    self.key(pg.K_F2)
                self.assertIn("Check task", self.focused_task_caption())
                self.key(pg.K_RETURN, delay=.01)
                self.assertIsNone(self.ui.drawer)
                self.frame(12)
                self.assertEqual(self.g.stage, 1)

    def test_focused_goal_describes_a_paused_check_in_both_layouts(self):
        g, w = self.g, self.ui
        for size in ((640, 392), (960, 588)):
            for docked in (False, True):
                with (
                    self.subTest(size=size, docked=docked),
                    patch.object(pg.display, "get_window_size", return_value=size),
                ):
                    self.begin(8)
                    if docked:
                        self.key(pg.K_F2)
                    end = hole(0, 26, 8)
                    self.use(board.point(end))
                    before = g.snapshot(), g.past.copy(), g.stage, g.drafts.path.read_bytes()
                    self.assertEqual(self.focused_task_caption(), ["Check paused"])
                    self.key(pg.K_RETURN, delay=.01)
                    self.assertEqual((g.start, g.mode, w.drawer), (end, "play", None))
                    self.assertIn("Finish the wire or press Esc", g.input_message)
                    self.assertEqual((g.snapshot(), g.past, g.stage, g.drafts.path.read_bytes()), before)

                    self.frame()
                    self.key(pg.K_ESCAPE)
                    self.assertIsNone(g.start)
                    self.assertEqual(self.focused_task_caption(), ["Check circuit"])
                    with patch.object(g, "check", wraps=g.check) as check:
                        self.key(pg.K_RETURN, delay=.01)
                    check.assert_called_once_with()
                    self.assertIsNone(w.drawer)
                    if docked:
                        self.frame(12)
                        self.key(pg.K_F2)

    def test_focused_guide_reading_names_and_logs_the_current_measurement(self):
        with patch.object(pg.display, "get_window_size", return_value=(960, 588)):
            self.begin(22, True)
            g = self.g
            for pin in ("+", "-"):
                self.use(board.point(g.pins[pin]))
            self.assertTrue(g.circuit.short)
            self.key(pg.K_m)
            for pin in ("M", "+"):
                self.use(board.point(g.pins[pin]))
            self.assertFalse(g.can_log_reading)
            self.key(pg.K_z, mod=pg.KMOD_CTRL)
            self.assertTrue(g.can_log_reading)
            self.key(pg.K_F2)
            self.assertEqual(self.focused_task_caption(), ["Log reading"])
            self.key(pg.K_RETURN, delay=.01)
            self.assertEqual((g.measured, g.mode, self.ui.drawer), (1, "play", None))

    def test_mouse_opened_tasks_records_one_ready_observation_on_enter(self):
        self.ready_row()
        g = self.g
        self.click(ui.TASKS.center)
        first = self.current()
        self.key(pg.K_RETURN, repeat=True)
        self.key(pg.K_RETURN, mod=pg.KMOD_CTRL)
        self.assertEqual((self.ui.drawer, g.mode), ("tasks", "play"))
        self.key(pg.K_RETURN, delay=.01)
        self.assertIsNone(self.ui.drawer)
        self.assertEqual(g.mode, "flow")
        self.frame(12)
        self.frame()
        self.assertEqual((g.stage, g.hints), (1, 0))
        self.click(ui.TASKS.center)
        self.assertNotEqual(self.current(), first)
        self.key(pg.K_2)
        self.assertIsNone(self.ui.drawer)
        self.assertTrue(g.can_record)
        self.click(ui.TASKS.center)
        self.key(pg.K_KP_ENTER, delay=.01)
        self.assertEqual(g.mode, "flow")
        self.frame(12)
        self.assertEqual((g.stage, g.hints), (2, 0))

    def test_no_inferred_choice_during_opening_a_loose_wire_or_a_paid_hint(self):
        self.ready_row()
        g, w = self.g, self.ui
        self.click(ui.TASKS.center, delay=.015)
        self.key(pg.K_RETURN)
        self.assertEqual((w.drawer, w.menu_keys.focus), ("tasks", self.current()))
        self.key(pg.K_ESCAPE)
        self.use(board.point(g.pins["P1"]))
        pending = g.start, g.snapshot(), len(g.past)
        self.assertTrue(g.start)
        self.click(ui.TASKS.center)
        self.key(pg.K_RETURN)
        self.assertEqual((g.start, g.snapshot(), len(g.past)), pending)
        self.assertEqual((w.drawer, g.stage), ("tasks", 0))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.begin(20)
        self.click(ui.EXTRA.center)
        self.key(pg.K_RETURN)
        self.assertEqual((w.drawer, w.menu_keys.focus), ("tasks", self.current()))
        self.assertFalse(g.hints or g.hint_visit)

    def test_unpainted_check_or_tick_cannot_change_the_attempt(self):
        g, w = self.g, self.ui
        for steady in (False, True):
            self.app.canvas.reduced_motion = self.app.settings["reduced_motion"] = steady
            for clock in (False, True):
                if clock:
                    self.begin(40, True)
                    self.key(pg.K_1)
                    self.assertEqual((g.bits["Q0"], g.next_memory["Q0"]), (0, 1))
                else:
                    self.ready_row()
                before = g.snapshot(), g.bits.copy(), g.drafts.path.read_bytes()
                for mouse in (False, True):
                    with self.subTest(steady=steady, clock=clock, mouse=mouse):
                        if mouse:
                            self.player.click(ui.TASKS.center)
                        else:
                            self.player.meter_key(pg.K_F4)
                        for key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
                            self.player.meter_key(key)
                        if not steady:
                            self.frame(.014)
                            self.player.meter_key(pg.K_RETURN)
                        self.frame()
                        self.assertEqual((g.mode, w.drawer, g.stage, g.tick_at), ("play", "tasks", 0, None))
                        self.assertEqual((g.snapshot(), g.bits, g.drafts.path.read_bytes()), before)
                        if not mouse:
                            self.key(pg.K_ESCAPE)
                self.key(pg.K_RETURN, delay=.01)
                if clock:
                    self.assertEqual((g.stage, g.bits["Q0"]), (1, 1))
                else:
                    self.assertEqual(g.mode, "flow")
                    self.frame(12)
                    self.assertEqual(g.stage, 1)

    def test_both_one_crate_choices_share_goals_and_accept_a_click_on_the_art(self):
        for key in (pg.K_1, pg.K_2):
            self.begin(13, True)
            self.key(key)
            g, w = self.g, self.ui
            saved = g.snapshot(), g.bits.copy(), g.hints
            with patch.object(task_sheet, "mounted_fixture", wraps=task_sheet.mounted_fixture) as art:
                self.click(ui.TASKS.center)
            panel = next(r.window for r in w.raised if r.native == self.current())
            lamps = [(call.args[0].fixture, call.args[1][0]) for call in art.call_args_list]
            self.assertEqual(lamps, [("crate", True), ("stack", False), ("crate", False), ("stack", True)])
            self.assertEqual(saved, (g.snapshot(), g.bits, g.hints))
            self.assertEqual(g.live.actual, "01")
            self.click((panel.right - 8, panel.centery), delay=.04)
            self.assertEqual(g.mode, "flow")
            self.frame(12)
            self.assertEqual((g.stage, g.hints), (1, 0))

    def test_long_saved_tip_stays_readable_between_review_buttons(self):
        self.begin(14)
        g = self.g
        g.hints = g.shown_hint = 2
        g.hint_page = 0
        self.frame()
        with patch.object(board_text, "show", wraps=board_text.show) as drawn:
            self.key(pg.K_F4)
        field, = [call for call in drawn.call_args_list if call.args[2].startswith("Tip 2 ")]
        _, area, text, _, maximum = field.args
        size, lines, _, height = board_text.layout(text, *area.size, maximum, field.kwargs["rows"])
        self.assertEqual(len(lines), 3)
        self.assertGreaterEqual(size, 22)
        self.assertLessEqual(3 * height + 4, area.h)
        self.assertIn(g.hint_pages[0], " ".join(lines))
        self.use(ui.REVIEW[1].center)
        self.assertEqual((g.hint_page, g.hints), (1, 2))
        self.key(pg.K_LEFT)
        self.assertEqual((g.hint_page, g.hints), (0, 2))

    def test_pending_wire_blocks_a_wave_task_until_it_is_put_down(self):
        self.begin(23, True)
        g = self.g
        action, = [fn for rect, fn in g.c.targets if rect == self.current()]
        self.use(board.point(hole(0, 25, 8)))
        self.assertTrue(g.start)
        before = g.start, g.snapshot(), g.drafts.path.read_bytes()
        with patch.object(task_sheet, "wave", wraps=task_sheet.wave) as draw_wave:
            self.key(pg.K_F4)
        self.assertEqual([call.kwargs["current"] for call in draw_wave.call_args_list], [False, False])
        self.assertFalse(any(CHECKLIST.contains(r) for r, _ in g.c.targets))
        _, right, y, _ = draw_wave.call_args_list[0].args
        self.click((right - 118, y - 16))
        action()  # A stale button from the previous frame must also respect the edit.
        self.assertEqual((g.probe_index, g.measured), (0, 0))
        self.assertEqual((g.start, g.snapshot(), g.drafts.path.read_bytes()), before)
        if self.ui.drawer:
            self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_F4)
        self.use(self.current().center)
        self.assertEqual((g.probe_index, g.measured), (1, 1))

    def test_manual_probes_do_not_offer_the_gold_wave_shortcut(self):
        self.begin(23, True)
        self.key(pg.K_m)
        self.assertIsNotNone(self.g.tips)
        with patch.object(task_sheet, "wave", wraps=task_sheet.wave) as draw_wave:
            self.key(pg.K_F4)
        self.assertEqual([call.kwargs["current"] for call in draw_wave.call_args_list], [False, False])
        self.assertEqual((self.g.probe_index, self.g.measured), (0, 0))

    def test_wave_goals_hold_the_high_and_low_when_the_gold_dot_is_clicked(self):
        self.begin(23, True)
        g = self.g
        with patch.object(task_sheet, "wave", wraps=task_sheet.wave) as draw_wave:
            self.key(pg.K_F4)
        self.assertEqual([call.args[-1] for call in draw_wave.call_args_list], [1, 3])
        self.assertEqual((g.probe_index, g.measured), (0, 0))
        for call in draw_wave.call_args_list:
            c, right, y, phase = call.args
            x = right - 154 + 36 * phase
            dy = -16 if phase == 1 else 16
            self.assertEqual(c.screen.get_at((x, y + dy)), pg.Color(task_sheet.GOLD))
            self.assertNotEqual(c.screen.get_at((x, y - dy)), pg.Color(task_sheet.GOLD))
            self.click((x, y + dy))
            self.assertEqual((g.probe_index, g.measured), (1, 1) if phase == 1 else (2, 2))
            self.assertEqual(sample(g.reading, 0, g.probes[g.probe_index]), 2.33 if phase == 1 else 1.0)
            self.key(pg.K_F4)

    def test_pointer_plays_only_on_current_row_without_moving_the_click_target(self):
        self.begin(8, True)
        g, w = self.g, self.ui
        before = g.snapshot(), len(g.past)
        for layout in (ui.TASKS, ui.GUIDE):
            self.click(layout.center)
            current = self.current()
            pos = w.project(current.center)
            box = dock_tasks.CURRENT
            if w.drawer:
                box = next(r.window for r in w.raised if r.native == current)
                self.assertGreaterEqual(box.h, 60)
                self.assertTrue(w.cover.contains(box))
            for steady in (False, True):
                self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                self.move((1, 1))
                self.frame(.41)
                self.move(pos)
                cuts = set()
                for _ in range(10):
                    self.frame(.02)
                    self.assertEqual(w.locate(pos), current.center)
                    self.assertEqual(self.current(), current)
                    cuts.add(pg.image.tobytes(g.c.screen.subsurface(box), "RGB"))
                if steady:
                    self.assertEqual(len(cuts), 1)
                else:
                    self.assertGreaterEqual(len(cuts), 5)
            self.assertEqual((g.snapshot(), len(g.past)), before)
            if w.drawer:
                self.key(pg.K_ESCAPE)

    def test_guide_progress_fills_after_wiring_and_the_next_task_becomes_live(self):
        self.begin(8, True)
        g = self.g
        self.key(pg.K_F2)
        end = g.pins["PWR"]
        wire = next(w for w in g.wires if end in w)
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            g.remove(wire)
            self.frame()
            goal = self.current()
            self.assertEqual(goal.x, 29)
            for pin in wire:
                self.use(board.point(pin), delay=.01)
            self.assertEqual(self.current().x, 525)
            images = set()
            for _ in range(12):
                images.add(pg.image.tobytes(g.c.screen.subsurface(dock_tasks.PROGRESS), "RGB"))
                self.frame(.022)
            if steady:
                self.assertEqual(len(images), 1)
            else:
                self.assertGreaterEqual(len(images), 4)

    def test_late_goals_keep_meter_units_and_price_inside_the_sheet(self):
        real = board_text.show
        for num in (20, 24, 50):
            self.begin(num)
            self.click(ui.TASKS.center)
            with patch.object(board_text, "show", wraps=real) as paint:
                self.frame()
            self.assertTrue(self.app.canvas.small_window)
            # Measure the reflowed sheet, not the small source row behind the board.
            items = [call for call in paint.call_args_list if self.ui.cover.contains(pg.Rect(call.args[1]))
                     and (call.args[2] == self.g.level.goal or "Costs 1 star" in call.args[2])]
            self.assertEqual([call.args[2] for call in items], [self.g.level.goal, "Get a hint   ·   Costs 1 star"])
            for item in items:
                _, area, text, *opts = item.args
                area = pg.Rect(area)
                maximum = item.kwargs.get("maximum") or opts[-1]
                size, lines, _, height = board_text.layout(text, *area.size, maximum, item.kwargs.get("rows", 1))
                self.assertGreaterEqual(size, 24 if text == self.g.level.goal else 22)
                self.assertTrue(all(font(size).size(line)[0] <= area.w for line in lines))
                self.assertLessEqual(height * len(lines) + 2 * (len(lines) - 1), area.h)
                if num == 24 and text == self.g.level.goal:
                    self.assertEqual(sum(line.count("10 kΩ") for line in lines), 2)
                    self.assertTrue(any("330 Ω" in line for line in lines))
            self.assertEqual(self.g.hints, 0)
            self.key(pg.K_ESCAPE)
