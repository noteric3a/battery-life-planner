"""The physical slider, toolbar and number key must operate the same live circuit."""

from zlib import crc32

from battery_quest.common.wiring import hole
from battery_quest.island import board_pages, bridge_hint, switch_control as panel
from battery_quest.island.island_editor import MOVE_TIP
from battery_quest.island.island_hint import HELP_BUTTON
from battery_quest.island.wire_controls import REMOVE_MARKED
from battery_quest.sandbox import sandbox_library
from tests.island.test_board_workspace import BoardWindowFixture, board, normalized_wire, pg, ui
from tests.island.test_island import build


class SwitchControlChecks(BoardWindowFixture):
    def example(self):
        self.g.open_logic_board()
        self.frame()
        s = self.g.sandbox
        s.replace_board("Lamp and switch")
        self.frame()
        return s

    def body(self, g):
        i = next(i for i, m in enumerate(g.level.modules) if m.label == "Closed switch")
        return board.body(g, i)

    def tap(self, rect, delay=.015):
        pos = self.ui.project(rect.center)
        self.assertIsNotNone(pos)
        self.move(pos)
        self.frame(.025)
        self.click(pos, delay)

    def connect(self, g, a, b):
        for pin in (a, b):
            self.use(board.point(g.pins[pin]))

    def check(self):
        self.key(pg.K_RETURN)
        self.frame(12)
        self.frame()

    def drawbridge_gap(self, plan, *, spare=False):
        self.begin(3)
        self.key(pg.K_F2)
        g = self.g
        for wire in build(g.pins, plan, alternate=spare):
            for end in wire:
                self.use(board.point(end))
        before = g.snapshot()
        for number in (1, 2):
            # Opening the switch does not create an extra missing jumper.
            self.key(pg.K_1)
            self.assertEqual(g.switch_open, number == 1)
            self.use(HELP_BUTTON.center, delay=.8)
            visit = g.hint_visit
            self.assertTrue(visit.paid and visit.manual)
            self.assertEqual((visit.title, len(visit.lines)), (f"Hint {number}", 2))
            self.assertEqual((visit.illustration.gaps, visit.illustration.switch_open), (1, g.switch_open))
            self.assertIn("1 gap", visit.lines[1])
            self.assertNotRegex(" ".join(visit.lines), r"\b[RS][12]\b|\+ to A|K to −")
            for page in (0, 1):
                self.frame(20)
                self.assertIs(g.hint_visit, visit)
                self.assertEqual(visit.page, page)
                self.key(pg.K_RETURN, .8)
            self.assertEqual((g.snapshot(), g.hints, g.rating), (before, number, 3 - number))
        self.use(ui.REVIEW[1].center)
        self.assertEqual(g.speech(), visit.lines[1])
        return before

    def test_drawbridge_saved_hint_recognizes_a_short_and_undo_with_the_switch_last(self):
        before = self.drawbridge_gap("+ A, K R2, S1 -")
        g = self.g = self.player.reopen_island()
        g.begin(3)
        self.assertTrue(g.drafts.restore(g))
        self.app = self.player.app
        self.app.attach_window()
        self.ui = self.app.workspace
        self.frame()
        self.assertEqual((g.snapshot(), g.hints, g.shown_hint, g.hint_page), (before, 2, 2, 1))
        gap = g.speech()
        self.assertIn("1 gap", gap)
        self.connect(g, "+", "S1")  # The old first step connected the rails here.
        self.assertTrue(g.circuit.short)
        self.assertIn("Check circuit", g.speech())
        self.assertNotIn("gap", g.speech())
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), g.speech()), (before, gap))
        self.connect(g, "R1", "S2")
        self.assertTrue(g.has_task_help and g.is_lit("A"))
        self.assertEqual((g.hints, g.shown_hint), (2, 0))

    def test_drawbridge_hint_follows_a_bypassed_resistor_and_both_switch_observations(self):
        before = self.drawbridge_gap("R1 S1, S2 A, K -", spare=True)
        g = self.g
        self.connect(g, "+", "S1")  # Here the same old tip skipped the resistor.
        self.assertEqual(g.circuit.bare_leds, {"A"})
        self.assertIn("Check circuit", g.speech())
        self.assertNotIn("gap", g.speech())
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.snapshot(), before)
        self.assertIn("1 gap", g.speech())
        self.connect(g, "+", "R2")
        for stage, state, lamp in ((0, "open", "off"), (1, "closed", "on")):
            self.key(pg.K_1)
            self.assertTrue(g.can_record)
            self.assertEqual((g.stage, g.switch_open, g.is_lit("A")), (stage, stage == 0, stage == 1))
            self.use(ui.REVIEW[0].center)
            self.assertEqual((g.shown_hint, g.hint_page), (2, 1))
            pages = " ".join(g.hint_pages).lower()
            self.assertIn(state, pages)
            self.assertIn(f"lamp is {lamp}", pages)
            self.assertNotIn("gap", pages)
            self.use(HELP_BUTTON.center, delay=.8)
            self.assertFalse(g.hint_visit.paid)
            self.assertIn("Check task", g.hint_visit.current_line)
            self.key(pg.K_ESCAPE, .8)
            self.assertEqual((g.hints, g.rating, g.stage), (2, 1, stage))
            self.check()
            self.assertEqual(g.stage, stage + 1)
        self.check()
        self.assertEqual((g.mode, g.best[3]), ("win", 1))

    def test_open_drawbridge_warns_what_closing_would_do_without_applying_power(self):
        self.begin(3)
        g = self.g
        self.key(pg.K_F2)
        self.key(pg.K_1)
        self.connect(g, "+", "S1")
        for number, plan, risk in ((1, "S2 -", "power rails"), (2, "S2 A, K -", "without a resistor")):
            for wire in build(g.pins, plan):
                for end in wire:
                    self.use(board.point(end))
            before = g.snapshot(), g.circuit
            self.assertFalse(g.circuit.short or g.circuit.bare_leds or g.can_record)
            self.use(HELP_BUTTON.center, delay=.8)
            visit = g.hint_visit
            self.assertTrue(visit.paid and visit.illustration.switch_open)
            self.assertIsNone(visit.illustration.gaps)
            self.assertIn("Closing the switch would", visit.lines[0])
            self.assertIn(risk, visit.lines[0])
            self.assertIn("Check circuit", visit.lines[1])
            self.key(pg.K_ESCAPE, .8)
            self.assertEqual((g.snapshot(), g.circuit), before)
            self.assertEqual((g.switch_open, g.stage, g.hints), (True, 0, number))
            if number == 1:
                self.key(pg.K_z, mod=pg.KMOD_CTRL)

    def test_drawbridge_practice_follows_the_real_order_without_flipping_or_scoring_the_board(self):
        self.begin(3)
        self.key(pg.K_F2)
        g = self.g
        for wire in build(g.pins, "+ A, K R2, R1 S2, S1 -", alternate=True):
            for end in wire:
                self.use(board.point(end))
        switch, resistor, lamp = g.level.modules

        def live_state():
            return (g.snapshot(), g.past.copy(), g.switch_open, g.is_lit("A"), g.stage, g.can_record,
                    g.hints, g.rating, g.drafts.path.read_bytes())

        for stage, steady in enumerate((False, True)):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            self.assertEqual((g.stage, g.switch_open, g.can_record), (stage, stage == 1, False))
            before = live_state()
            self.player.click(self.ui.project(HELP_BUTTON.center))
            visit = g.hint_visit
            self.assertTrue(visit.manual and not visit.paid)
            practice = visit.illustration
            self.assertEqual(tuple(practice.path), (lamp, resistor, switch))
            self.assertEqual((practice.gaps, practice.switch_open), (0, g.switch_open))
            self.player.meter_key(pg.K_1)  # The copy has not been drawn yet.
            self.frame(.8)
            self.key(pg.K_1, repeat=True)
            self.key(pg.K_KP1, mod=pg.KMOD_CTRL)
            self.assertIsNone(practice.preview_open)
            if not steady:
                self.key(pg.K_p)
                paused = visit.read
                self.frame(20)
                self.assertEqual(visit.read, paused)
                self.key(pg.K_p)
            self.click(bridge_hint.PRACTICE_SWITCH.center)
            self.assertEqual(practice.preview_open, not g.switch_open)
            self.assertEqual(live_state(), before)
            self.key(pg.K_KP1)
            self.assertEqual(practice.preview_open, g.switch_open)
            self.player.meter_key(pg.K_ESCAPE)
            self.player.meter_key(pg.K_1)  # Queued while the copy is still on screen.
            self.frame(.8)
            self.assertIsNone(g.hint_visit)
            self.assertEqual(live_state(), before)
            self.key(pg.K_1)
            self.assertTrue(g.can_record)
            self.check()
        self.assertEqual((g.stage, g.hints, g.rating), (2, 0, 3))

    def test_drawbridge_can_finish_from_the_toolbar_and_physical_switch(self):
        self.begin(3, True)
        g = self.g
        before = g.snapshot(), len(g.past)
        self.assertEqual(self.ui.project(panel.BRIDGE.center), ui.QUICK.center)
        self.tap(panel.BRIDGE)
        self.assertTrue(g.switch_open and g.can_record)
        self.assertTrue(g.drafts.boards[3]["switch_open"])
        self.check()
        self.assertEqual(g.stage, 1)
        self.key(pg.K_F2)
        self.tap(self.body(g))
        self.assertTrue(g.can_record and not g.switch_open)
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.player.meter_key(pg.K_RETURN)
        self.assertEqual(g.mode, "flow")
        self.frame(12)
        self.assertEqual(g.stage, 2)
        g.c.reduced_motion = True
        self.frame()
        self.player.meter_key(pg.K_RETURN)
        self.assertEqual((g.mode, g.rating), ("win", 3))
        self.player.meter_key(pg.K_RETURN)
        self.assertIsNone(g.entry)  # This queued press still belongs to the board.
        self.frame()
        self.player.meter_key(pg.K_RETURN, repeat=True)
        self.assertIsNone(g.entry)
        self.assertEqual(g.best[3], 3)

    def test_drawbridge_finish_keeps_wire_review_and_guards_its_dismissal(self):
        self.begin(3, True)
        g = self.g
        for row in range(2):
            self.use(board.point(hole(0, 0, row)))
        for _ in range(2):
            self.key(pg.K_1)
            self.check()
        self.assertEqual((g.stage, len(g.wires)), (2, 5))

        self.click(ui.PRIMARY.center, .03)
        self.assertEqual((g.mode, g.rating), ("confirm", 2.5))
        self.press(ui.PRIMARY.center)
        self.release(ui.PRIMARY.center)
        self.assertEqual((g.mode, g.rating), ("confirm", 2.5))

        keep_editing = (480, 503)
        self.click(keep_editing, .03)
        drifted = (486, 504)
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=drifted, button=1, clicks=2))
        self.release(drifted)
        self.assertEqual((g.mode, g.start, len(g.wires), g.stage), ("play", None, 5, 2))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((len(g.wires), g.stage, g.rating), (4, 2, 3))

    def test_remote_switch_travels_even_when_the_slider_is_on_a_different_board(self):
        self.begin(3, True)
        g = self.g
        self.tap(board_pages.ADD)
        for guide in False, True:
            if guide != self.ui.panels:
                self.key(pg.K_F2)
            self.tap(panel.BRIDGE)
            self.frame(.043)
            position = g.motion.position(g, None, g.switch_open)
            self.assertTrue(0 < position < 1)
            self.assertTrue(g.switch_open)
            self.player.meter_key(pg.K_1)
            self.frame(0)
            self.assertEqual(g.motion.position(g, None, g.switch_open), position)
            self.frame(.35)
            self.assertEqual((g.page, g.switch_open, g.stage), (1, False, 0))
            self.assertEqual(g.motion.position(g, None, g.switch_open), 0)

    def test_a_direct_short_stays_marked_until_the_wire_is_removed(self):
        self.begin(3, True)
        g = self.g
        before = g.snapshot()
        self.connect(g, "+", "-")
        self.check()
        short = normalized_wire(g.pins["+"], g.pins["-"])
        self.assertEqual(g.wire_marker, short)
        saved = g.indication, g.snapshot(), len(g.past)
        for rect in (self.body(g), panel.BRIDGE, None):
            if rect is not None:
                self.tap(rect)
            else:
                self.key(pg.K_KP1)
            self.assertFalse(g.switch_open)
            self.assertEqual((g.indication, g.snapshot(), len(g.past)), saved)
            self.assertEqual(g.wire_marker, short)
            self.assertIn("marked wire", g.input_message)
            self.assertTrue(g.alert and g.circuit.short)
        self.use((827, 693))
        self.assertEqual(g.snapshot(), before)
        self.tap(panel.BRIDGE)
        self.assertTrue(g.switch_open and g.can_record)

    def test_opening_the_switch_is_allowed_when_it_is_the_short(self):
        self.begin(3)
        g = self.g
        self.connect(g, "+", "S1")
        self.connect(g, "S2", "-")
        self.check()
        self.assertTrue(g.circuit.short)
        self.assertIsNone(g.wire_marker)
        self.tap(panel.BRIDGE)
        self.assertTrue(g.switch_open)
        self.assertFalse(g.circuit.short)

    def test_drawbridge_bypass_explain_follows_either_switch_location_without_editing(self):
        plans = ("+ S1, S2 R1, R2 A, K -", "+ R1, R2 S2, S1 A, K -", "+ R1, R2 A, K S2, S1 -")
        for index, plan in enumerate(plans):
            for opened in (False, True):
                with self.subTest(plan=plan, opened=opened):
                    self.check_bypass_copy(plan, index, opened)

    def check_bypass_copy(self, plan, index, opened):
        """Try both positions in the copy before returning to the same marked repair."""
        self.begin(3)
        g = self.g
        g.c.reduced_motion = opened
        for wire in build(g.pins, plan, alternate=opened):
            for end in wire:
                self.use(board.point(end))
        if opened:
            self.key(pg.K_1)
            self.assertFalse(g.is_lit("A"))
        bypass, = build(g.pins, "S1 S2", alternate=opened)
        for end in bypass:
            self.use(board.point(end))
        self.assertEqual((g.switch_open, g.is_lit("A")), (opened, True))
        self.check()
        self.assertEqual(g.wire_marker, bypass)

        def live_state():
            return (g.snapshot(), g.circuit, g.switch_open, g.indication, g.stage, g.hints, g.past.copy(),
                    g.rating, g.drafts.path.read_bytes())

        before = live_state()
        self.player.meter_key(pg.K_h)
        self.player.meter_key(pg.K_1)
        self.frame(.8)
        visit = g.hint_visit
        practice = visit.illustration
        self.assertFalse(visit.paid)
        self.assertEqual(visit.current_line, bridge_hint.BYPASS_PROMPT)
        self.assertEqual((practice.shown_open, practice.preview_open), (opened, None))
        self.assertEqual(practice.path[index].pins, ("S1", "S2"))
        self.assertEqual(tuple(circuit.lit for circuit in practice.copies), ({"A"}, {"A"}))
        self.click(bridge_hint.PRACTICE_SWITCH.center)
        self.assertIs(practice.shown_open, not opened)
        self.assertIn("lamp stays on", visit.current_line)
        self.key(pg.K_KP1)
        self.assertIs(practice.shown_open, opened)
        self.assertIn("lamp stays on", visit.current_line)
        self.click(practice.copy_switch.center)
        self.assertIs(practice.shown_open, not opened)
        self.assertIn("lamp stays on", visit.current_line)
        self.key(pg.K_RETURN, .8)
        self.assertIn("around the gap", visit.current_line)
        self.key(pg.K_RETURN, .8)
        self.assertIn("try the switch again", visit.current_line)
        self.key(pg.K_ESCAPE, .8)
        self.assertEqual(live_state(), before)
        self.use(REMOVE_MARKED.center)
        self.assertEqual((g.switch_open, g.circuit.error, g.is_lit("A")), (opened, "", not opened))

    def test_drawbridge_bypass_copy_requires_a_conducting_lamp(self):
        self.begin(3)
        g = self.g
        for wire in build(g.pins, "+ S1, S2 R1, R2 A"):
            for end in wire:
                self.use(board.point(end))
        self.connect(g, "S1", "S2")
        self.check()
        self.assertIsNotNone(g.wire_marker)
        self.assertEqual(g.wire_marker, g.circuit.fault_wire)
        self.assertFalse(g.is_lit("A"))
        self.assertIsNone(bridge_hint.bypass_practice(g, ("Try the switch",)))

    def test_loose_wire_and_selected_wire_do_not_get_cleared_by_live_controls(self):
        self.begin(3, True)
        g = self.g
        self.use(board.point(g.pins["+"]))
        for key in (pg.K_1, pg.K_KP1):
            self.key(key)
            self.assertEqual(g.start, g.pins["+"])
            self.assertFalse(g.switch_open)
        self.tap(panel.BRIDGE)
        self.assertEqual(g.start, g.pins["+"])
        self.assertIn("Finish the wire", g.input_message)
        self.key(pg.K_ESCAPE)
        self.connect(g, "S1", "S2")
        self.connect(g, "S1", "S2")
        wire = normalized_wire(g.pins["S1"], g.pins["S2"])
        self.assertEqual(g.selected, wire)
        self.tap(self.body(g))
        self.assertEqual(g.selected, wire)
        self.assertFalse(g.switch_open)

    def test_probe_changes_are_live_but_a_lifted_probe_keeps_its_reading(self):
        s = self.example()
        self.key(pg.K_m)
        self.connect(s, "S2", "-")
        saved = s.snapshot(), s.tips.copy(), s.manual_reading
        self.assertEqual(s.manual_reading, "5.00 V")
        self.tap(panel.METER)
        self.assertTrue(s.switch_open)
        self.assertIn("Floating red", s.manual_reading)
        self.assertEqual(s.tips, saved[1])
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((s.snapshot(), s.tips, s.manual_reading), saved)
        self.tap(MOVE_TIP[0])
        before = len(s.past)
        self.tap(panel.METER)
        self.assertIn("Place the probe", s.input_message)
        self.key(pg.K_1)
        self.assertEqual((s.snapshot(), s.tips, s.manual_reading), saved)
        self.assertEqual((len(s.past), s.moving_tip), (before, 0))

    def test_sandbox_warning_survives_clicks_and_disappears_after_repair(self):
        s = self.example()
        self.key(pg.K_1)
        self.connect(s, "S2", "-")
        self.check()
        self.assertIn("short", s.message)
        before = s.snapshot(), s.indication, len(s.past)
        self.tap(panel.LOGIC)
        self.assertIn("Closing would short", s.input_message)
        self.tap(self.body(s))
        self.key(pg.K_KP1)
        self.assertEqual((s.snapshot(), s.indication, len(s.past)), before)
        self.assertTrue(s.alert and s.switch_open)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertFalse(s.switch_pause)
        self.key(pg.K_KP1)
        self.assertTrue(s.is_lit("A1"))
        self.assertFalse(s.circuit.short)

    def test_only_switch_uses_one_until_a_logic_button_is_placed(self):
        s = self.example()
        self.key(pg.K_1, repeat=True)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.assertFalse(s.switch_open)
        self.key(pg.K_F2)
        self.tap(sandbox_library.card("button"))
        self.use(board.block(0).center)
        self.key(pg.K_1)
        self.assertEqual(s.bits, {"A": 1})
        self.assertFalse(s.switch_open)
        self.assertNotIn(panel.LOGIC, [box for box, _ in s.c.targets])

    def test_reduced_motion_holds_the_final_contact_while_normal_mode_animates(self):
        s = self.example()
        for steady in (False, True):
            self.app.settings["reduced_motion"] = s.c.reduced_motion = steady
            self.tap(panel.LOGIC)
            x, y = self.ui.project(panel.LOGIC.center)
            rect = pg.Rect(x - 142, y - 15, 48, 30)
            frames = set()
            for _ in range(9):
                self.frame(.021)
                frames.add(crc32(pg.image.tobytes(s.c.screen.subsurface(rect), "RGB")))
            self.assertTrue(len(frames) == 1 if steady else len(frames) >= 3, (steady, len(frames)))
            self.assertEqual(s.motion.position(s, None, s.switch_open), int(s.switch_open))

    def test_practice_cancels_an_incomplete_slider_press_and_the_next_press_still_works(self):
        self.begin(3, True)
        g = self.g
        pos = self.ui.project(self.body(g).center)
        self.press(pos)
        self.frame(.02)
        self.key(pg.K_F1)
        self.release(pos)
        self.key(pg.K_ESCAPE)
        self.assertFalse(g.switch_open)
        self.assertIsNone(g.switch_press)
        self.tap(panel.BRIDGE)
        self.assertTrue(g.switch_open)
