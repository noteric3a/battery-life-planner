"""Follow the large Guide task, its live circuit close-up and the return to wiring."""

from battery_quest.common.console import GOLD
from battery_quest.island import board_pages
from battery_quest.island.island_check import task_list, task_rect
from battery_quest.island.island_editor import MOVE_TIP
from battery_quest.workbench import dock_tasks as dock
from tests.island.test_board_workspace import ALL_LEVELS, BoardWindowFixture, board, pg, ui
from tests.island.test_island import BUILDS, build


class DockTasks(BoardWindowFixture):
    def state(self):
        g = self.g
        return (g.snapshot(), g.stage, g.bits.copy(), g.hints, g.view.crop.copy(), g.moving_tip,
                tuple(g.tips or ()), g.start, g.past.copy(), g.future.copy(), g.drafts.path.read_bytes())

    def current(self):
        labels, done = task_list(self.g)
        return task_rect(done, len(labels))

    def test_drawbridge_ribbon_finds_the_live_switch_but_help_only_changes_the_copy(self):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = True
        self.begin(3, True)
        self.key(pg.K_F2)
        g = self.g
        before = self.state()
        self.assertIn("find the live switch", g.task_status)
        self.click(dock.CURRENT.center)
        self.frame(2)
        self.assertEqual(self.state(), before)
        self.assertIsNone(g.hint_visit)
        self.assertIn("press 1", g.task_status)
        self.assertFalse(g.switch_open)
        corner = g.switch_body.inflate(6, 6).topleft
        self.assertIn(pg.Color(GOLD), [g.c.screen.get_at((corner[0] + 4, corner[1] + y)) for y in range(5)])
        self.use(ui.HELP_BUTTON.center, delay=.8)
        self.key(pg.K_1)
        self.assertTrue(g.hint_visit.illustration.shown_open)
        self.key(pg.K_ESCAPE, delay=.8)
        self.assertFalse(g.switch_open)
        self.assertEqual(self.state(), before)
        self.click(g.switch_body.center)
        self.assertFalse(g.switch_located)
        self.assertTrue(g.can_record)
        self.click(dock.CURRENT.center)
        self.frame(8)
        self.assertEqual((g.stage, g.switch_open, g.hints), (1, True, 0))

    def test_drawbridge_old_ribbon_cannot_check_or_open_practice_after_a_queued_flip(self):
        self.begin(3, True)
        self.key(pg.K_F2)
        g = self.g
        for opened in (True, False):
            self.player.meter_key(pg.K_1)
            self.press(dock.CURRENT.center)
            self.release(dock.CURRENT.center)
            self.frame()
            self.assertEqual((g.mode, g.stage, g.can_record), ("play", 0, opened))
            self.assertFalse(g.switch_located or g.hint_visit)

    def test_drawbridge_wide_row_does_not_hover_or_wire_the_socket_under_it(self):
        self.begin(3, True)
        g, w = self.g, self.ui
        for stage, steady in enumerate((False, True)):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            self.click(ui.TASKS.center)
            pos = w.project(self.current().center)
            before = self.state()
            self.player.click(pos)
            self.player.meter_key(pg.K_RETURN)  # Still queued on the old drawer.
            self.frame(.13)
            for offset in (0, 2):
                self.move(pos)
                point = pos[0] + offset, pos[1] + offset
                self.press(point)
                self.release(point)
                self.frame(.51)
            self.assertIsNone(w.drawer)
            self.assertEqual(g.pointer, (-1, -1))
            self.assertEqual(self.state(), before)
            self.assertEqual((g.stage, g.switch_open), (stage, bool(stage)))
            self.assertTrue(g.switch_located)
            self.use(g.switch_body.center)
            self.assertTrue(g.can_record)
            self.click(ui.TASKS.center)
            self.use(self.current().center)
            self.frame(8)
        self.assertTrue(g.ready)

    def test_drawbridge_fresh_pointer_can_wire_over_the_departed_row(self):
        self.begin(3, True)
        g, w = self.g, self.ui
        self.click(ui.TASKS.center)
        row = w.project(self.current().center)
        self.click(row, delay=.7)
        hole = board.contact(g.view.world(w.locate(row)), g.page)
        self.assertIsNotNone(hole)
        self.move((row[0] + 45, row[1]))
        self.click(row)
        self.assertEqual(g.start, hole)
        self.assertFalse(w.swallow_up)

    def test_drawbridge_task_overrides_idle_aim_at_zoom_but_never_drops_a_lead(self):
        self.begin(3, True)
        g, w = self.g, self.ui
        self.move(w.project((895, 551)))
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=5))
        self.frame()
        self.key(pg.K_w)
        zoom = g.view.zoom
        self.assertFalse(g.switch_visible)
        self.assertIsNotNone(w.contacts.target)
        self.key(pg.K_F4)
        self.player.meter_key(pg.K_RETURN)
        self.player.meter_key(pg.K_RETURN)
        self.frame()
        self.assertIsNone(w.contacts.target)
        self.assertTrue(g.switch_visible)
        self.assertEqual((g.view.zoom, g.stage, g.start, g.mode), (zoom, 0, None, "play"))
        self.use(g.view.screen(board.point(g.pins["S1"])))
        self.assertEqual(g.start, g.pins["S1"])
        before = self.state()
        self.key(pg.K_F4)
        self.assertFalse(w.task_visible(self.current()))
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.state(), before)

    def test_drawbridge_task_returns_from_a_saved_extra_board_without_toggling(self):
        self.begin(3, True)
        self.use(board_pages.ADD.center)
        g = self.g
        g.begin(3)
        self.assertTrue(g.drafts.restore(g))
        self.frame()
        self.assertEqual(g.page, 1)
        before = g.wires.copy(), g.slots.copy(), g.pages, g.stage, g.switch_open, g.hints
        self.key(pg.K_F4)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(g.page, 0)
        self.assertTrue(g.switch_visible)
        self.assertEqual(before, (g.wires, g.slots, g.pages, g.stage, g.switch_open, g.hints))

    def test_pending_resize_opens_a_visible_sheet_and_can_hold_both_samples(self):
        self.begin(23, True)
        g, w = self.g, self.ui
        for key in (pg.K_F2, pg.K_F4, pg.K_KP_ENTER):
            self.player.meter_key(key)
        self.assertEqual(g.measured, 0)
        self.frame(.045)
        self.assertTrue(w.panels)
        self.assertIsNotNone(w.cover)
        self.assertFalse(w.task_visible(self.current()))
        self.player.meter_key(pg.K_RETURN)
        self.assertEqual(g.measured, 0)
        self.frame()
        self.assertTrue(w.task_visible(self.current()))
        self.assertEqual(w.dock_sheet, dock.BOARD)
        self.assertFalse(w.cover.colliderect(w.dock_sheet))
        self.use(self.current().center)
        self.assertEqual((g.measured, g.probe_index), (1, 1))
        self.assertIsNone(w.drawer)
        # The new current step is also a large target when the list is folded.
        self.assertEqual(w.project(self.current().center), dock.CURRENT.center)
        self.click((dock.CURRENT.right - 30, dock.CURRENT.centery))
        self.assertEqual((g.measured, g.probe_index), (2, 2))

    def test_five_step_checklist_ticks_the_same_counter_by_mouse_and_keyboard(self):
        self.begin(45)
        g, w = self.g, self.ui
        g.wires = dict.fromkeys(build(g.pins, BUILDS[45], alternate=True), "Auto")
        g.update()
        self.key(pg.K_1)
        self.key(pg.K_F2)
        self.assertEqual(len(task_list(g)[0]), 5)
        saved = g.snapshot(), g.view.crop.copy()
        self.click(w.controls["tasks"].center)
        self.assertEqual(w.dock_sheet, dock.BOARD)
        row = next(r.window for r in w.raised if r.native == self.current())
        self.assertGreaterEqual(row.h, 60)
        self.assertTrue(w.cover.contains(row))
        self.click(row.center)
        self.assertEqual((g.stage, g.bits["Q1"], g.bits["Q0"]), (1, 0, 1))
        self.key(pg.K_F4)
        self.key(pg.K_KP_ENTER)
        self.assertEqual((g.stage, g.bits["Q1"], g.bits["Q0"]), (2, 1, 0))
        self.assertEqual((g.snapshot(), g.view.crop), saved)
        self.assertEqual((g.drafts.boards[45]["stage"], g.hints), (2, 0))

    def test_old_sheet_cannot_move_an_aimed_probe_change_zoom_or_cancel_it(self):
        self.begin(23, True)
        g, w = self.g, self.ui
        self.key(pg.K_F2)
        self.key(pg.K_m)
        for pin in ("M", "+"):
            self.use(board.point(g.pins[pin]))
        self.use(MOVE_TIP[1].center)
        self.move(board.point(g.pins["-"]))
        self.key(pg.K_w)
        before = self.state()
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            self.key(pg.K_F4)
            self.assertEqual(w.contacts.target, g.pins["-"])
            for key in (pg.K_ESCAPE, pg.K_RETURN, pg.K_ESCAPE, pg.K_KP_ENTER, pg.K_SPACE):
                self.player.meter_key(key)
            self.assertIsNone(w.drawer)
            self.move((500, 480))
            self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=1, pos=(500, 480)))
            self.press((500, 480))
            self.release((500, 480))
            self.frame()
            self.assertEqual(self.state(), before)
            self.assertIsNone(w.dock_sheet)
        self.key(pg.K_RETURN)
        self.assertIsNone(g.moving_tip)
        self.assertEqual(g.tips[1], g.pins["-"])

    def test_inspect_an_led_and_the_corner_of_a_zoomed_board_without_moving_a_wire(self):
        self.begin(1)
        g, w = self.g, self.ui
        self.key(pg.K_F2)
        a = board.point(g.pins["A"])
        self.move(a)
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=1))
        self.frame()
        self.assertGreater(g.view.zoom, 1)
        self.use(g.view.screen(a))
        self.assertEqual(g.start, g.pins["A"])
        before = self.state()
        self.click(dock.HANDLE.center)
        self.assertEqual(w.dock_sheet.size, board.BOARD.size)
        self.assertEqual(w.detail, g.view.screen(a))
        for pin, message in (("A", "+  Current enters"), ("K", "−  Current leaves")):
            x, y = g.view.screen(board.point(g.pins[pin]))
            self.move((x, y + dock.BOARD.top - board.BOARD.top))
            self.frame()
            self.assertEqual(w.detail, (x, y))
            title, line = dock.caption(g, w.detail)
            self.assertTrue(title.startswith(pin))
            self.assertTrue(line.startswith(message))
            # The centre of the lens is a real 2x crop. No decorative art or labels over the pad.
            source = w.behind_tasks[0].subsurface((x - 8, y - 8, 16, 16))
            enlarged = g.c.screen.subsurface((dock.LENS.centerx - 16, dock.LENS.y + 184, 32, 32))
            self.assertTrue(pg.image.tobytes(pg.transform.scale(source, (32, 32)), "RGB") ==
                            pg.image.tobytes(enlarged, "RGB"))
        corner = dock.BOARD.right - 1, dock.BOARD.bottom - 1
        self.move(corner)
        self.frame()
        self.assertEqual(w.detail, (board.BOARD.right - 1, board.BOARD.bottom - 1))
        self.click((1130, 693))  # The old Check target is under the close-up.
        self.assertEqual((w.drawer, g.mode), (None, "play"))
        self.assertEqual(self.state(), before)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.start)

    def test_paid_choice_waits_for_paint_and_restores_the_unshifted_board(self):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = True
        self.begin(7)
        g, w = self.g, self.ui
        self.key(pg.K_F2)
        for key in (pg.K_F4, pg.K_END, pg.K_RETURN):
            self.player.meter_key(key)
        self.assertEqual(g.hints, 0)
        self.frame()
        self.assertTrue(w.task_visible(ui.HELP_BUTTON))
        restored = w.behind_tasks[0].subsurface(board.BOARD).copy()
        self.key(pg.K_RETURN)
        v = g.hint_visit
        self.assertFalse(v.wide)
        self.assertEqual(g.hints, 1)
        self.assertTrue(pg.image.tobytes(restored, "RGB") == pg.image.tobytes(v.board.subsurface(board.BOARD), "RGB"))
        self.key(pg.K_ESCAPE)
        self.assertTrue(w.panels)
        self.key(pg.K_F4)
        self.key(pg.K_LEFT)
        self.assertEqual((g.shown_hint, g.hints), (0, 1))

    def test_real_pin_jobs_and_rail_connections_across_the_campaign(self):
        g = self.g
        for n, level in enumerate(ALL_LEVELS[1:], 1):
            g.begin(n)
            g.place_all()
            if level.programmable:
                g.program = "Invert"
            g.wires = dict.fromkeys(build(g.pins, BUILDS[n], alternate=True), "Auto")
            g.update()
            self.assertFalse(g.circuit.error)
            for pin, h in g.pins.items():
                g.page = h[1]
                title, note = dock.caption(g, g.view.screen(board.point(h)))
                self.assertTrue(note, (n, pin))
                if h[3] in board.RAIL_PADS:
                    self.assertIn(g.circuit.rail_label(h), note)
                else:
                    self.assertTrue(title.startswith(pin), (n, pin, title))
            if n == 7:
                self.assertIn("EN", dock.pin_note(g, "N-"))
                self.assertIn("P+", dock.pin_note(g, "N+"))
            if "Q0" in g.pins:
                self.assertIn("save", dock.pin_note(g, "Q0"))
