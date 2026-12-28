"""Point at the visible socket controls, including the small window and a docked guide."""

from unittest.mock import patch

from battery_quest.common import board_buttons
from battery_quest.common.wiring import LOWER_PLUS, hole
from battery_quest.island import contact_bar
from battery_quest.island.island_editor import MOVE_TIP, mounted_tip
from battery_quest.island.island_gauges import measurement
from tests.island.test_board_workspace import BoardWindowFixture, board, normalized_wire, pg, ui


class ContactBarChecks(BoardWindowFixture):
    def tap(self, key, delay=.013, repeat=False):
        box = self.app.canvas.contact_buttons[key]
        pos = self.ui.project(box.center)
        self.assertIsNotNone(pos)
        self.assertEqual(self.ui.locate(pos), box.center)
        self.move(pos)
        self.frame(.01)
        self.click(pos, delay)
        if repeat:
            self.click(pos, delay)

    def shows_check_shortcut(self, label="Check circuit"):
        with patch.object(board_buttons, "draw", wraps=board_buttons.draw) as draw:
            self.frame()
        return any(call.kwargs.get("shortcut") == "Enter" for call in draw.call_args_list
                   if call.args[2].removesuffix("   >") == label)

    def test_tutorial_find_redirects_a_held_wire_without_placing_it(self):
        for guide in (False, True):
            with self.subTest(guide=guide):
                self.begin(0)
                g = self.g
                g.dock.prepare_wiring()
                self.frame()
                if guide:
                    self.key(pg.K_F2)
                self.key(pg.K_j)
                self.key(pg.K_RETURN)
                self.assertEqual(g.start, g.pins["+"])
                self.assertIn(pg.K_j, g.c.contact_buttons)
                self.key(pg.K_DOWN)
                self.assertEqual(self.ui.contacts.target, g.pins["-"])
                step = g.dock.next_step()
                self.assertEqual(step.held_key, pg.K_j)
                self.assertIn(step.pin, ("R1", "R2", "A"))
                before = g.snapshot(), g.past.copy()
                # A click can arrive after the pointer reaches the footer but before the next draw.
                pos = self.ui.project(contact_bar.FIND.center)
                self.move(pos)
                self.click(pos, delay=.35)
                end = self.ui.contacts.target
                self.assertEqual(end, g.pins[step.pin])
                self.assertEqual((g.snapshot(), g.past), before)
                self.assertEqual(g.start, g.pins["+"])
                self.key(pg.K_RETURN)
                self.assertEqual(set(g.wires), {normalized_wire(g.pins["+"], end)})
                self.assertFalse(g.circuit.short)

    def test_tutorial_guide_only_offers_check_shortcut_when_aim_is_off(self):
        self.begin(0)
        g = self.g
        g.dock.prepare_wiring()
        self.frame()
        self.key(pg.K_F2)
        for pin in ("+", "R1", "R2", "A", "K", "-"):
            self.use(board.point(g.pins[pin]))
        self.assertTrue(g.ready)

        self.assertTrue(self.shows_check_shortcut())
        self.move(self.ui.project(board.point(g.pins["A"])))
        self.key(pg.K_w)
        self.assertEqual(g.c.keyboard_contact, g.pins["A"])
        self.assertFalse(self.shows_check_shortcut())
        self.key(pg.K_RETURN)
        self.assertTrue(g.start)
        self.assertFalse(self.shows_check_shortcut())
        self.key(pg.K_ESCAPE)
        self.assertTrue(self.shows_check_shortcut())

    def test_pier_check_shortcut_tracks_aim_and_an_open_drawer(self):
        self.begin(1, True)
        g = self.g
        self.assertTrue(self.shows_check_shortcut())
        self.key(pg.K_F3)
        self.assertEqual(self.ui.drawer, "parts")
        self.assertFalse(self.shows_check_shortcut())
        self.key(pg.K_ESCAPE)
        self.assertTrue(self.shows_check_shortcut())
        self.key(pg.K_F2)
        self.move(self.ui.project(board.point(g.pins["-"])))
        self.key(pg.K_w)
        self.assertEqual(self.ui.contacts.target, g.pins["-"])
        self.assertFalse(self.shows_check_shortcut())
        with patch.object(contact_bar, "show", wraps=contact_bar.show) as status:
            self.frame()
        self.assertTrue(any("Esc ends Aim. Then Enter to check circuit." in call.args[2]
                            for call in status.call_args_list))
        self.key(pg.K_RETURN)
        self.assertEqual(g.start, g.pins["-"])
        self.assertEqual(g.mode, "play")
        self.assertFalse(self.shows_check_shortcut())
        self.key(pg.K_ESCAPE)
        self.assertTrue(self.shows_check_shortcut())
        self.key(pg.K_RETURN)
        self.assertEqual(g.mode, "flow")

    def test_logic_task_after_find_power_shows_how_to_check_without_losing_aim_reading(self):
        for guide in (False, True):
            with self.subTest(guide=guide):
                self.begin(28, True)
                g = self.g
                power = g.pins["C+"]
                g.remove(next(wire for wire in g.wires if power in wire))
                self.frame()
                if guide:
                    self.key(pg.K_F2)
                self.key(pg.K_3)
                self.key(pg.K_j)
                self.assertEqual(self.ui.contacts.target, power)
                self.key(pg.K_RETURN)
                self.key(pg.K_j)
                rail = self.ui.contacts.target
                self.assertIsNotNone(rail)
                self.key(pg.K_RETURN)
                self.assertIn(normalized_wire(rail, power), g.wires)
                self.assertFalse(g.start or g.circuit.error)
                self.key(pg.K_1)
                with patch.object(contact_bar, "show", wraps=contact_bar.show) as status:
                    self.frame()
                self.assertFalse(any(call.kwargs.get("second_line") for call in status.call_args_list))
                self.key(pg.K_2)
                self.assertTrue(g.can_record)

                with patch.object(contact_bar, "show", wraps=contact_bar.show) as status:
                    self.frame()
                self.assertTrue(any("Start wire" in call.args[2] and "5 V" in call.args[2]
                                    and call.kwargs.get("second_line") == "Check task • Esc, then Enter"
                                    for call in status.call_args_list))
                self.assertFalse(self.shows_check_shortcut("Check task"))
                if guide:
                    self.key(pg.K_RETURN)
                    self.assertEqual(g.start, rail)
                    self.key(pg.K_ESCAPE)
                    self.assertTrue(self.shows_check_shortcut("Check task"))
                    self.key(pg.K_RETURN)
                else:
                    self.click(ui.PRIMARY.center)
                self.assertEqual(g.mode, "flow")
                self.frame(12)
                self.assertEqual(g.stage, 1)

    def test_ready_task_keeps_signal_readings_on_a_redundant_wire_and_linked_rail(self):
        self.begin(28, True)
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_2)
        output = g.pins["X"]
        _, page, col, row = output
        spare = next(hole(page, col, r) for r in range(row // 5 * 5, row // 5 * 5 + 5)
                     if r != row and board.part_at(g, board.point(hole(page, col, r))) is None)
        bus = hole(page, 8, LOWER_PLUS)
        for end, aimed_end in ((spare, output), (bus, bus)):
            self.use(board.point(output))
            self.use(board.point(end))
            self.assertTrue(g.can_record)
            self.move(self.ui.project(board.point(aimed_end)))
            self.key(pg.K_w)
            self.assertEqual(self.ui.contacts.target, aimed_end)
            with patch.object(contact_bar, "show", wraps=contact_bar.show) as status:
                self.frame()
            self.assertTrue(any("0 Low" in call.args[2]
                                and call.kwargs.get("second_line") == "Check task • Esc, then Enter"
                                for call in status.call_args_list))
            self.key(pg.K_ESCAPE)
            self.key(pg.K_z, mod=pg.KMOD_CTRL)

    def test_paused_input_names_the_control_and_keeps_the_held_wire_in_charge(self):
        self.begin(43, True)
        g = self.g
        d1 = g.pins["D1"]
        g.remove(next(wire for wire in g.wires if d1 in wire))
        self.frame()
        instruction = "Key paused. Click A in the controls, or Shift-click its board button."
        for guide in (False, True):
            with self.subTest(guide=guide):
                self.assertEqual(self.ui.panels, guide)
                self.key(pg.K_1)
                self.assertEqual(g.bits["A"], 0)
                self.assertEqual(g.input_message, instruction)
                if not guide:
                    self.key(pg.K_F3)
                    self.assertIsNone(g.input_message)
                    button = next(part for part in g.level.modules if "A" in part.pins)
                    self.assertEqual(mounted_tip(g, button), "A up   B up")
                    self.key(pg.K_ESCAPE)
                    self.key(pg.K_1)
                    self.assertEqual(g.input_message, instruction)
                self.use(g.input_rect(0).center)
                self.assertEqual(g.bits["A"], 1)
                self.use(g.input_rect(0).center)
                self.assertEqual(g.bits["A"], 0)

                self.use(board.point(d1))
                self.key(pg.K_1)
                self.assertEqual((g.start, g.bits["A"]), (d1, 0))
                self.assertIn("Finish the wire or press Esc.", g.input_message)
                self.key(pg.K_ESCAPE)
                self.key(pg.K_F2)

    def test_keyboard_motion_between_rapid_taps_connects_the_new_target(self):
        self.begin(7)
        self.tap(pg.K_w)
        self.tap(pg.K_TAB)
        self.tap(pg.K_RETURN)
        self.key(pg.K_TAB, delay=.01)
        self.tap(pg.K_RETURN, repeat=True)
        wire = normalized_wire(self.g.pins["A"], self.g.pins["N1"])
        self.assertIn(wire, self.g.wires)
        self.assertFalse(self.g.start)

    def test_mouse_only_start_preview_and_commit_survive_fast_presses(self):
        for still in (False, True):
            self.app.canvas.reduced_motion = self.app.settings["reduced_motion"] = still
            self.begin(7)
            g, w = self.g, self.ui
            self.tap(pg.K_w, repeat=True)
            self.assertEqual(w.contacts.target, g.pins["PWR"])
            self.tap(pg.K_TAB)
            self.tap(pg.K_RETURN, repeat=True)
            self.assertEqual(g.start, g.pins["A"])
            self.key(pg.K_1, .03)
            self.assertIn("paused", g.input_message)
            self.tap(pg.K_TAB)
            self.assertIsNone(g.input_message)
            self.assertEqual(w.contacts.target, g.pins["N1"])
            self.assertFalse(g.wires or g.bits["A"])
            self.assertIs(g.c.contact_buttons, contact_bar.KEYS)
            self.click(ui.TASKS.center)
            self.click(ui.RESUME_AIM.center)
            self.tap(pg.K_RETURN, repeat=True)
            self.assertEqual(g.wires, {normalized_wire(g.pins["A"], g.pins["N1"]): "Auto"})
            self.assertFalse(g.start)
            self.tap(pg.K_ESCAPE, repeat=True)
            self.assertIsNone(w.contacts.target)
            self.assertEqual(g.mode, "play")

    def test_arrows_and_tab_can_repeat_and_cancel_does_not_remove_a_wire(self):
        self.begin(7, True)
        g, w = self.g, self.ui
        before = g.snapshot(), len(g.past)
        for _ in range(2):
            self.tap(pg.K_w)
            self.tap(pg.K_TAB, repeat=True)
            self.assertEqual(w.contacts.target, g.pins["N1"])
            self.tap(pg.K_RETURN)
            self.tap(pg.K_UP, repeat=True)
            self.assertEqual(w.contacts.target[3], g.pins["N1"][3] - 2)
            self.tap(pg.K_LEFT)
            self.tap(pg.K_RIGHT)
            self.tap(pg.K_DOWN, repeat=True)
            self.assertEqual(w.contacts.target, g.start)
            self.tap(pg.K_ESCAPE)
            self.assertFalse(w.contacts.target or g.start)
            self.assertEqual((g.snapshot(), len(g.past)), before)
            self.key(pg.K_F2)

    def test_completed_pair_and_lifted_probe_survive_a_double_click(self):
        self.begin(22, True)
        g = self.g
        self.key(pg.K_m)
        for pin in ("M", "-"):
            self.move(self.ui.project(board.point(g.pins[pin])))
            self.key(pg.K_w)
            self.tap(pg.K_RETURN, repeat=True)
        self.assertEqual(measurement(g)[2], "1.00 V")
        before = tuple(g.tips), g.manual_reading, len(g.past)
        self.use(MOVE_TIP[0].center)
        self.tap(pg.K_RETURN, delay=.35)
        self.assertEqual(g.moving_tip, 0)
        self.assertIn("already here", g.tip_warning)
        self.assertEqual((tuple(g.tips), g.manual_reading, len(g.past)), before)
        self.tap(pg.K_ESCAPE, repeat=True)
        self.assertIsNone(g.moving_tip)
        self.assertEqual((tuple(g.tips), g.manual_reading, len(g.past)), before)

    def test_saved_not_board_keeps_the_exact_pair_across_aim_and_practice(self):
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_n)
        g = self.g.sandbox
        self.assertEqual(g.manual_reading, "5.00 V")
        before = (g.path.read_bytes(), tuple(g.tips), len(g.past), g.bits.copy())
        self.use(MOVE_TIP[0].center)
        self.tap(pg.K_w)
        self.tap(pg.K_TAB)
        aimed = self.ui.contacts.target
        self.key(pg.K_F1)
        self.assertIsNone(self.ui.contacts.target)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.ui.contacts.target, aimed)
        self.tap(pg.K_ESCAPE)
        self.assertEqual((g.path.read_bytes(), tuple(g.tips), len(g.past), g.bits), before)
        self.assertEqual(g.manual_reading, "5.00 V")

    def test_stale_start_button_cannot_connect_after_a_keyboard_toggle(self):
        self.begin(7)
        g, w = self.g, self.ui
        aim = w.project(contact_bar.AIM[pg.K_w].center)
        self.player.meter_key(pg.K_w)
        self.click(aim)
        self.assertEqual(w.contacts.target, g.pins["PWR"])
        old_enter = w.project(contact_bar.KEYS[pg.K_RETURN].center)
        self.player.meter_key(pg.K_ESCAPE)
        self.click(old_enter)
        self.assertIsNone(w.contacts.target)
        self.assertFalse(g.start or g.wires or g.selected)

    def test_truth_table_double_click_only_applies_the_selected_row(self):
        for lab, held in ((False, False), (True, True), (True, False)):
            for guide in (False, True):
                with self.subTest(sandbox=lab, probes=held, guide=guide):
                    if lab:
                        self.g.open_logic_board()
                        self.frame()
                        g = self.g.sandbox
                        g.replace_board("NOT with enable")
                        self.frame()
                        if held:
                            self.key(pg.K_m)
                            for name in ("O1", "-"):
                                self.use(board.point(g.pins[name]))
                        self.assertEqual(bool(g.tips), held)
                    else:
                        self.begin(7, True)
                        g = self.g
                    if guide != self.ui.panels:
                        self.key(pg.K_F2)
                    holes = [self.ui.project(board.point(h)) for h in board.CONTACTS
                             if board.part_at(g, board.point(h)) is None]
                    if lab:
                        self.key(pg.K_t)
                    else:
                        g.open_reference()
                        self.frame()
                    rows = [r for r, _ in g.c.targets if r.width == (892 if lab else 810)]
                    row = rows[2 if lab else 1].inflate(-12, -6)
                    pos = next(p for p in holes if p and 320 < p[0] < 850 and row.collidepoint(p))
                    self.click(pos, delay=.05)
                    self.assertEqual((g.mode, g.bits["A"]), ("play" if lab else "table", 1))
                    if held:
                        self.assertEqual(g.manual_reading, "0.00 V")
                    def current():
                        return (g.snapshot(), tuple(g.tips or ()), g.start, g.manual_reading,
                                g.moving, len(g.past), g.path.read_bytes() if lab else None)
                    before = current()
                    self.move(pos)
                    self.click(pos, delay=.3)
                    self.assertEqual(current(), before)
                    self.click(pos)
                    if lab:
                        self.assertNotEqual(current(), before)
                    else:
                        self.assertEqual((g.mode, current()), ("table", before))
                        self.key(pg.K_ESCAPE)
                        self.assertEqual((g.mode, current()), ("play", before))
