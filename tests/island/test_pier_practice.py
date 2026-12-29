"""Live controls, artwork and safe return from the opening lessons."""

from battery_quest.common.wiring import hole
from battery_quest.island import island_board as board, pier_practice as lesson
from battery_quest.island import series_lesson
from battery_quest.island.island_guide import LESSON_NEXT, LESSON_SKIP
from battery_quest.island.island_tutorial import shown_loop
from battery_quest.workbench import board_workspace as ui
from tests.island.test_board_workspace import BoardWindowFixture, pg


class PierExperiments(BoardWindowFixture):
    def practice(self, number):
        self.g.begin(number)
        self.g.teach()
        self.frame()
        return self.g.example

    def part(self, rect):
        return pg.image.tobytes(self.app.canvas.screen.subsurface(rect), "RGB")

    def test_arrows_visit_both_sides_and_leave_the_jumper_at_its_real_column(self):
        d = self.practice(0)
        state = self.g.snapshot()
        self.key(pg.K_DOWN)
        self.key(pg.K_SPACE)
        self.assertEqual(d.bridge_column, 5)
        for key in (pg.K_DOWN,) * 4:
            self.player.meter_key(key, repeat=True)
        self.assertEqual(d.contact, hole(0, 5, 6))
        self.assertTrue(d.connected(hole(0, 5, 1)))
        self.key(pg.K_RIGHT)
        self.assertFalse(d.connected(hole(0, 6, 1)))
        self.assertIn("column 6", d.coach(""))
        self.click(lesson.point(5, 1))
        self.assertTrue(d.connected(hole(0, 5, 7)))
        self.click(lesson.ACTION.center)
        self.assertIsNone(d.bridge_column)
        self.assertEqual(self.g.snapshot(), state)

    def test_first_and_last_holes_have_limits_and_held_space_never_repeats(self):
        d = self.practice(0)
        for col, row, dx, dy in ((2, 0, pg.K_LEFT, pg.K_UP), (8, 9, pg.K_RIGHT, pg.K_DOWN)):
            self.click(lesson.point(col, row))
            for key in (dx, dy):
                self.key(key)
                self.key(key, repeat=True)
            self.assertEqual(d.contact, hole(0, col, row))
        self.key(pg.K_SPACE, repeat=True)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.key(pg.K_LEFT, mod=pg.KMOD_ALT)
        self.assertFalse(d.alternate)
        self.assertEqual(d.contact, hole(0, 8, 9))

    def test_lesson_pages_keep_the_opening_bridges_original_column(self):
        for placed in (False, True):
            with self.subTest(placed=placed):
                demo = self.practice(0)
                state = self.g.snapshot()
                if placed:
                    self.key(pg.K_SPACE)
                self.key(pg.K_RIGHT)
                neighbor = hole(0, 6, 1)
                below = hole(0, 6, 6)
                self.assertEqual(demo.contact, neighbor)
                self.assertFalse(demo.connected(below))
                self.key(pg.K_RETURN)
                self.assertEqual((demo.step, demo.contact, demo.bridge_column), (1, neighbor, 5 if placed else 6))
                self.assertEqual(demo.connected(below), not placed)
                self.key(pg.K_BACKSPACE)
                self.assertEqual((demo.step, demo.contact, demo.bridge_column), (0, neighbor, 5 if placed else None))
                self.assertFalse(demo.connected(below))
                self.click(LESSON_NEXT.center)
                self.assertEqual((demo.step, demo.contact, demo.bridge_column), (1, neighbor, 5 if placed else 6))
                self.assertEqual(demo.connected(below), not placed)
                self.assertEqual(self.g.snapshot(), state)

    def test_lesson_shortcuts_work_in_a_burst_and_backspace_keeps_the_active_hole(self):
        for n in range(7):
            with self.subTest(n=n):
                d = self.practice(n)
                state = self.g.snapshot()
                if n == 0:
                    self.player.meter_key(pg.K_RIGHT)
                self.player.meter_key(pg.K_KP_ENTER)
                self.player.meter_key(pg.K_SPACE)
                self.assertFalse(d.alternate)
                self.assertEqual(d.step, 1)
                self.player.meter_key(pg.K_KP1)
                self.assertTrue(d.alternate)
                self.player.meter_key(pg.K_BACKSPACE)
                self.assertFalse(d.alternate)
                self.assertEqual(d.step, 0)
                if n == 0:
                    self.assertEqual(d.contact, hole(0, 6, 1))
                    self.assertIsNone(d.bridge_column)
                self.key(pg.K_RETURN)
                self.key(pg.K_RETURN, repeat=True)
                self.assertEqual(self.g.mode, "lesson")
                self.key(pg.K_RETURN)
                self.assertEqual(self.g.mode, "play")
                self.assertEqual(self.g.snapshot(), state)

    def test_shortcuts_move_each_component_and_steady_frames_do_not_drift(self):
        # Focus each sample on its animation, away from waves, keys and click sparks.
        boxes = ((958, 423, 15, 40), (840, 336, 128, 56), series_lesson.CURRENT_ROWS[1],
                 (718, 367, 80, 48), (718, 342, 80, 45), (900, 434, 150, 22),
                 (710, 355, 166, 108))
        for steady in (False, True):
            self.app.canvas.reduced_motion = steady
            for n, rect in enumerate(boxes):
                with self.subTest(n=n, steady=steady):
                    self.practice(n)
                    before = self.part(rect)
                    self.key(pg.K_SPACE, delay=.01)
                    frames = [self.part(rect)]
                    for dt in (.045, .045, .06, .13, .34):
                        self.frame(dt)
                        frames.append(self.part(rect))
                    self.assertNotEqual(before, frames[-1])
                    if steady:
                        self.assertEqual(len(set(frames)), 1)
                    else:
                        self.assertGreaterEqual(len(set(frames)), 3)

    def test_settings_preserve_live_switches_and_contact(self):
        for n in (0, 4):
            d = self.practice(n)
            self.key(pg.K_RIGHT)
            self.key(pg.K_SPACE)
            self.key(pg.K_2)
            before = d.alternate, d.second_open, d.contact, d.bridge_column
            self.key(pg.K_F10)
            self.assertTrue(self.app.settings_open)
            self.key(pg.K_F10)
            self.assertFalse(self.app.settings_open)
            self.assertIs(d, self.g.example)
            self.assertEqual((d.alternate, d.second_open, d.contact, d.bridge_column), before)

    def test_both_parallel_resistor_labels_stay_legible_during_a_full_pulse(self):
        self.practice(6)
        self.key(pg.K_SPACE, delay=.01)
        self.frame(.35)
        upper = (773, 338, 64, 21)
        lower = (773, 412, 64, 21)
        label = self.part(upper)
        self.assertGreater(len(set(label)), 3)
        for _ in range(41):
            self.frame(1 / 15)
            self.assertEqual(self.part(upper), label)
            self.assertEqual(self.part(lower), label)

    def test_fast_second_click_on_either_exit_never_touches_the_new_board(self):
        for action, pos in ((LESSON_SKIP, (170, 658)), (LESSON_NEXT, (992, 633))):
            self.assertTrue(action.collidepoint(pos))
            self.practice(0)
            if action == LESSON_NEXT:
                self.key(pg.K_RETURN)
            self.click(pos, delay=.07)
            self.assertEqual(self.g.mode, "play")
            self.click(pos, delay=.06)
            self.assertIsNone(self.g.start)
            self.click(ui.QUICK.center)
            self.assertEqual(self.g.moving, 0)


class DockNavigation(BoardWindowFixture):
    def place(self, spot=8, *, other_board=False):
        self.begin(0)
        self.click(ui.QUICK.center)
        self.use(board.block(2).center)
        self.click(ui.QUICK.center)
        if other_board:
            self.use((905, 641))
        self.use(board.block(spot).center)
        self.assertFalse(self.g.installing)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(self.g.installing)
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertEqual(self.g.dock.next_step().number, 4)

    def jump(self, pin, *, mouse=False):
        g = self.g
        snapshot = g.start, g.wires.copy(), g.slots.copy(), len(g.past), len(g.future)
        if mouse:
            self.assertIn("dock_pin", self.ui.controls)
            self.click(ui.EXTRA.center)
        else:
            self.key(pg.K_j)
        self.assertEqual((g.start, g.wires, g.slots, len(g.past), len(g.future)), snapshot)
        self.assertEqual(self.ui.contacts.target, g.pins[pin])
        self.assertEqual(g.page, g.pins[pin][1])
        self.assertTrue(g.view.crop.collidepoint(board.point(g.pins[pin])))

    def test_mouse_and_keyboard_find_do_not_make_the_connection(self):
        self.place()
        g = self.g
        self.jump("R1", mouse=True)
        self.assertTrue(g.dock.traced)
        for i, pin in enumerate(("+", "R1", "R2", "A", "K", "-")):
            self.jump(pin, mouse=bool(i % 2))
            prompt = g.dock.board_instruction(g.dock.next_step())
            self.assertIn("Press Enter", prompt)
            if i < 2:
                self.assertTrue(prompt.startswith(f"{i + 1}/2"))
            self.assertIn("finish" if i % 2 else "start", prompt)
            self.key(pg.K_KP_ENTER)
            self.assertEqual(len(g.wires), (i + 1) // 2)
        self.assertTrue(g.ready and g.is_lit("A"))
        self.assertIn("Click Check circuit", g.dock.board_instruction(g.dock.next_step()))
        self.assertNotIn("dock_pin", self.ui.controls)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_KP_ENTER, delay=.04)
        self.assertEqual(g.mode, "flow")
        self.key(pg.K_KP_ENTER)
        self.player.finish_spare_lantern()
        self.assertEqual(g.mode, "win")

    def test_wide_dock_names_the_recolor_control_and_its_shortcut(self):
        self.place()
        g = self.g
        for _ in range(2):
            for pin in ("+", "R1"):
                self.use(board.point(g.pins[pin]))
        wire = g.selected
        self.assertIn(wire, g.wires)
        self.assertIsNone(self.ui.drawer)
        step = g.dock.next_step()
        self.assertIn("Recolor [C]", g.dock.board_instruction(step))

        self.click(ui.COLOR.center)
        self.assertEqual(self.ui.drawer, "colors")
        self.use((463, 642))
        self.assertEqual(g.wires[wire], "Red")
        self.key(pg.K_c)
        self.assertEqual(self.ui.drawer, "colors")
        self.key(pg.K_2)
        self.assertEqual(g.wires, {wire: "Orange"})
        self.assertEqual(g.selected, wire)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.selected)
        self.assertEqual(g.dock.next_step().title, "Next wire")

    def test_find_crosses_boards_in_both_directions_with_the_wire_still_in_hand(self):
        self.place(other_board=True)
        self.jump("R1")
        self.assertEqual(self.g.pins["A"][1], 1)
        for i, pin in enumerate(("+", "R1", "R2", "A", "K", "-")):
            self.jump(pin, mouse=bool(i % 2))
            self.key(pg.K_RETURN)
        self.assertTrue(self.g.ready)
        self.assertEqual(len(self.g.wires), 3)

    def test_reversed_and_led_first_shared_strips_take_only_two_wires(self):
        for spot, shared, route in (((0, 15, 0), "R2", ("+", "R1", "K", "-")),
                                    ((0, 9, 0), "R1", ("+", "A", "R2", "-"))):
            with self.subTest(spot=spot):
                self.place(spot)
                g = self.g
                self.jump(shared)
                self.assertEqual(len(shown_loop(g, g.dock.next_step())[1]), 2)
                for pin in route:
                    self.jump(pin)
                    self.key(pg.K_RETURN)
                self.assertTrue(g.ready and g.is_lit("A"))
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual(len(shown_loop(g, g.dock.next_step())[1]), 1)
                self.key(pg.K_y, mod=pg.KMOD_CTRL)
                self.assertTrue(g.ready)

    def test_start_at_either_end_and_return_to_a_held_lead_after_help(self):
        self.place()
        self.jump("R1")
        self.key(pg.K_RETURN)
        self.jump("+")
        g = self.g
        self.key(pg.K_F1)
        self.key(pg.K_F10)
        self.key(pg.K_F10)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.ui.contacts.target, g.pins["+"])
        self.assertEqual(g.start, g.pins["R1"])
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.start)
        self.assertFalse(g.wires)

    def test_modified_or_repeated_find_never_steals_a_choice(self):
        self.place()
        self.key(pg.K_j, repeat=True)
        self.key(pg.K_j, mod=pg.KMOD_CTRL)
        self.assertFalse(self.g.dock.traced)
        self.assertIsNone(self.ui.contacts.target)
        self.key(pg.K_F2)
        self.jump("R1")
        self.key(pg.K_j, mod=pg.KMOD_SHIFT)
        self.assertEqual(self.ui.contacts.target, self.g.pins["R1"])
