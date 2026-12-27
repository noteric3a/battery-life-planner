"""Hold a real button, find its supply, and keep wire diagnoses and probes intact."""

from battery_quest.common.wiring import LOWER_PLUS, TOP_PLUS, normalized_wire
from battery_quest.island.island_editor import FIND_POWER, FIND_SUPPLY
from tests.island.test_board_workspace import BoardWindowFixture, BUILDS, board, build, pg


class ButtonPowerChecks(BoardWindowFixture):
    def connect(self, owner, *names):
        for name in names:
            self.use(board.point(owner.pins[name]))

    def first_signal(self):
        self.begin(26)
        g = self.g
        for wire in build(g.pins, BUILDS[26], power_buttons=False):
            for h in wire:
                self.use(board.point(h))
        self.assertFalse(g.is_lit("L"))
        self.assertEqual(g.numbered_buttons, ())
        return g.pins["PWR"], g.pins["+"]

    def shift(self, owner):
        index = next(i for i, part in enumerate(owner.level.modules) if part.is_button and "A" in part.pins)
        pos = self.ui.project(dict(board.button_faces(owner, index))["A"].center)
        self.move(pos)
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=pos, button=1, mod=pg.KMOD_SHIFT))
        self.release(pos)
        self.frame(.04)

    def sandbox(self, name):
        self.g.open_logic_board()
        self.frame()
        owner = self.g.sandbox
        owner.replace_board(name)
        self.frame()
        return owner

    def test_unavailable_key_identifies_power_without_toggling_or_spending_a_hint(self):
        pin, rail = self.first_signal()
        g = self.g
        initial = g.snapshot(), g.hints, len(g.past)
        self.key(pg.K_1, delay=.02)
        self.assertIsNotNone(g.motion.input_age(g, "A"))
        self.assertIn("A has no power", g.input_message)
        self.assertEqual((g.input_notice.contact, g.input_notice.rail), (pin, rail))
        self.assertEqual((g.bits["A"], g.power_aim), (0, pin))
        self.key(pg.K_j, repeat=True)
        self.key(pg.K_j, mod=pg.KMOD_CTRL)
        self.assertIsNone(self.ui.contacts.target)
        self.app.canvas.reduced_motion = self.app.settings["reduced_motion"] = True
        self.frame(12)
        self.assertTrue(any(r == FIND_POWER for r, _ in g.c.targets))
        self.assertIn("PWR", g.input_message)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.power_aim)
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.hints, len(g.past)), initial)

    def test_tidy_keeps_find_available_and_returns_to_the_power_clue_after_feedback(self):
        self.begin(26)
        g = self.g
        # Put the resistor before the lamp and use the spare row of contacts.
        for wire in build(g.pins, "A R2, R1 L, K -", alternate=True, power_buttons=False):
            for h in wire:
                self.use(board.point(h))
        self.key(pg.K_1)
        pin, rail = g.pins["PWR"], g.pins["+"]
        clue, old, history = g.input_message, g.snapshot(), len(g.past)
        self.assertIn("A has no power", clue)
        self.key(pg.K_l, mod=pg.KMOD_CTRL)
        self.assertNotEqual(g.snapshot(), old)
        self.assertIn("Tidied", g.input_message)
        self.assertTrue(g.input_notice.moved_plugs)
        self.assertEqual(g.power_aim, pin)
        self.assertIn(FIND_POWER, [r for r, _ in g.c.targets])
        self.frame(3)
        self.assertEqual(g.input_message, clue)
        tidied = g.snapshot()
        for _ in range(2):
            self.key(pg.K_l, mod=pg.KMOD_CTRL)
            self.assertIn("No shorter", g.input_message)
            self.assertFalse(g.input_notice.moved_plugs)
            self.assertEqual(g.power_aim, pin)
        self.frame(3)
        self.assertEqual(g.input_message, clue)
        self.assertEqual((g.snapshot(), len(g.past)), (tidied, history + 1))
        self.use(FIND_POWER.center)
        self.assertEqual(self.ui.contacts.target, pin)
        self.key(pg.K_RETURN)
        self.assertEqual((g.start, g.power_aim), (pin, rail))
        self.key(pg.K_j)
        self.assertEqual(self.ui.contacts.target, rail)
        self.key(pg.K_RETURN)
        self.assertIn(normalized_wire(pin, rail), g.wires)
        self.assertIsNone(g.power_aim)
        self.assertIsNone(g.input_message)
        self.key(pg.K_1)
        self.assertTrue(g.is_lit("L"))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.snapshot(), tidied)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.snapshot(), old)

    def test_immediate_find_during_tidy_feedback_and_dismissal_on_an_unpowered_button(self):
        pin, rail = self.first_signal()
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_l, mod=pg.KMOD_CTRL)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.power_aim)
        self.assertEqual(g.mode, "play")
        self.key(pg.K_1)
        self.key(pg.K_l, mod=pg.KMOD_CTRL)
        self.key(pg.K_j)
        self.assertEqual(self.ui.contacts.target, pin)
        self.key(pg.K_RETURN)
        self.assertEqual((g.start, g.power_aim), (pin, rail))
        self.assertFalse(g.tidy_wires())
        self.assertEqual(g.start, pin)

    def test_empty_redo_preserves_the_power_guide_and_aimed_contacts(self):
        pin, rail = self.first_signal()
        g, w = self.g, self.ui
        initial = g.snapshot(), g.past.copy(), g.hints
        self.key(pg.K_1)
        notice = g.input_notice
        self.assertEqual((notice.contact, notice.rail, g.power_aim), (pin, rail, pin))
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertIs(g.input_notice, notice)
        self.assertTrue(any(rect == FIND_POWER for rect, _ in g.c.targets))
        self.key(pg.K_j)
        self.assertEqual(w.contacts.target, pin)
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertEqual(w.contacts.target, pin)
        self.key(pg.K_RETURN)
        self.assertEqual((g.start, g.power_aim), (pin, rail))
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertEqual((g.start, g.power_aim), (pin, rail))
        self.key(pg.K_j)
        self.assertEqual(w.contacts.target, rail)
        self.assertEqual((g.snapshot(), g.past, g.hints), initial)
        self.assertFalse(g.future)
        self.key(pg.K_RETURN)
        self.assertIn(normalized_wire(pin, rail), g.wires)
        self.assertEqual(len(g.past), len(initial[1]) + 1)
        self.assertIsNone(g.input_message)

    def test_find_and_aim_across_guide_then_cancel_and_reconnect_at_full_speed(self):
        pin, rail = self.first_signal()
        g, w = self.g, self.ui
        self.shift(g)
        self.assertEqual((g.bits["A"], g.is_lit("L")), (1, False))
        self.assertIn("A held", g.input_message)
        before = g.snapshot(), len(g.past)
        self.key(pg.K_F2)
        self.use(FIND_POWER.center)
        self.assertEqual(w.contacts.target, pin)
        self.assertIsNone(g.start)
        self.key(pg.K_RETURN)
        self.assertEqual((g.start, g.power_aim), (pin, rail))
        self.key(pg.K_F2)
        self.use(FIND_SUPPLY.center)
        self.assertEqual((g.start, w.contacts.target), (pin, rail))
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.start)
        self.assertEqual((g.snapshot(), len(g.past)), before)
        for k in (pg.K_1, pg.K_j, pg.K_RETURN, pg.K_j, pg.K_RETURN):
            self.player.meter_key(k)
        self.frame(.04)
        self.assertEqual(len(g.past), before[1] + 1)
        self.assertIn(normalized_wire(pin, rail), g.wires)
        self.assertTrue(g.is_lit("L"))
        self.assertIsNone(g.power_aim)
        self.assertIsNone(g.input_message)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.assertTrue(g.bits["A"])
        self.assertFalse(g.is_lit("L"))

    def test_find_tracks_a_button_on_another_board_and_returns_to_the_powered_rail(self):
        self.begin(26)
        g, w = self.g, self.ui
        self.use(board.body(g, 0).center)
        self.use((903, 642))
        self.use(board.block(16).center)
        pin, rail = g.pins["PWR"], g.pins["+"]
        self.assertEqual((pin[1], rail[1]), (1, 0))
        self.use((750, 642))
        self.use(g.input_rect(0).center)
        self.assertIn("PWR is on B2", g.input_message)
        before = g.wires.copy(), len(g.past)
        self.use(FIND_POWER.center)
        self.assertEqual((g.page, w.contacts.target), (1, pin))
        self.key(pg.K_RETURN)
        self.use(FIND_SUPPLY.center)
        self.assertEqual((g.page, g.start, w.contacts.target), (0, pin, rail))
        self.assertEqual((g.wires, len(g.past)), before)
        self.key(pg.K_RETURN)
        self.assertIn(normalized_wire(pin, rail), g.wires)

    def test_queued_find_click_after_escape_or_history_stays_on_the_current_board(self):
        self.begin(26)
        g = self.g
        self.use(board.body(g, 0).center)
        self.use((903, 642))
        self.use(board.block(16).center)
        self.use((750, 642))
        self.connect(g, "K", "R1")
        for key, tidy in ((pg.K_ESCAPE, False), (pg.K_ESCAPE, True), (pg.K_z, True), (pg.K_y, True)):
            with self.subTest(key=pg.key.name(key), tidy=tidy):
                if g.page:
                    self.key(pg.K_PAGEUP)
                self.key(pg.K_1)
                if tidy:
                    self.key(pg.K_l, mod=pg.KMOD_CTRL)
                self.assertEqual(g.power_aim[1], 1)
                self.assertIn(FIND_POWER, [r for r, _ in g.c.targets])
                pos = self.ui.project(FIND_POWER.center)
                self.player.meter_key(key, mod=0 if key == pg.K_ESCAPE else pg.KMOD_CTRL)
                self.assertIsNone(g.power_aim)
                before = g.snapshot(), len(g.past), g.drafts.path.read_bytes()
                # Click the still-visible button in the same frame.
                self.press(pos)
                self.release(pos)
                self.frame()
                self.assertEqual(g.page, 0)
                self.assertIsNone(self.ui.contacts.target)
                self.assertEqual((g.snapshot(), len(g.past), g.drafts.path.read_bytes()), before)

    def test_queued_find_click_cannot_aim_at_a_different_bank_before_it_is_drawn(self):
        self.begin(30)
        g = self.g
        self.key(pg.K_1)
        self.assertEqual(g.power_aim, g.pins["PWR"])
        pos = self.ui.project(FIND_POWER.center)
        self.player.meter_key(pg.K_3)
        self.press(pos)
        self.release(pos)
        self.frame()
        self.assertIsNone(self.ui.contacts.target)
        self.assertEqual(g.power_aim, g.pins["C+"])
        self.use(FIND_POWER.center)
        self.assertEqual(self.ui.contacts.target, g.pins["C+"])

    def test_no_automatic_supply_suggestion_for_ground_another_signal_or_an_unfed_rail(self):
        g = self.sandbox("Two-button AND")
        for target, advice in (("-", "Separate A+ from blue"), ("B", "Separate A+ from B"),
                               (None, "Link B1 bottom + to B1 top +")):
            g.replace_board("Two-button AND")
            g.remove(next(w for w in g.wires if g.pins["A+"] in w))
            self.frame()
            self.connect(g, "A+")
            self.use(board.point(g.pins[target]) if target else board.RAIL_PADS[LOWER_PLUS].center)
            self.key(pg.K_1)
            self.assertTrue(g.bits["A"])
            self.assertIn(advice, g.input_message)
            self.assertIsNone(g.power_aim)
            self.assertIsNone(g.input_notice.rail)
            self.assertNotIn(FIND_POWER, [r for r, _ in g.c.targets])
            self.key(pg.K_j)
            self.assertIsNone(self.ui.contacts.target)
            self.assertIsNone(g.start)
            self.key(pg.K_1)
            self.assertIn(advice, g.input_message)
            self.key(pg.K_l, mod=pg.KMOD_CTRL)
            self.assertIsNone(g.power_aim)
            self.assertNotIn(FIND_POWER, [r for r, _ in g.c.targets])
            self.key(pg.K_j)
            self.assertIsNone(self.ui.contacts.target)
            self.assertIsNone(g.start)

    def test_diagnosed_enable_wire_survives_each_input_method_and_still_repairs(self):
        self.begin(7, True)
        g = self.g
        g.remove(normalized_wire(g.pins["N-"], g.pins["-"]))
        self.frame()
        self.connect(g, "N-", "+")
        self.key(pg.K_RETURN)
        self.frame(12)
        self.frame()
        wire = g.wire_marker
        self.assertTrue(wire)
        before = g.snapshot(), len(g.past), g.indication, g.rail_move
        for action in (lambda: self.key(pg.K_1), lambda: self.use(g.input_rect(0).center), lambda: self.shift(g)):
            action()
            self.assertIn("A paused", g.input_message)
            self.assertEqual(g.wire_marker, wire)
            self.assertEqual((g.snapshot(), len(g.past), g.indication, g.rail_move), before)
            self.assertEqual(g.bits["A"], 0)
        self.key((pg.K_LEFT, pg.K_RIGHT)[wire.index(g.pins["+"])])
        self.key(pg.K_j)
        self.key(pg.K_RETURN)
        self.assertFalse(g.circuit.error)
        self.assertIsNone(g.wire_marker)
        self.key(pg.K_1)
        self.assertTrue(g.bits["A"])

    def test_a_marked_short_keeps_both_probes_and_no_input_history_until_repaired(self):
        g = self.sandbox("NOT with enable")
        self.connect(g, "+", "-")
        self.key(pg.K_m)
        self.connect(g, "O1", "-")
        self.key(pg.K_t)
        self.assertTrue(g.wire_marker and g.circuit.short)
        before = g.snapshot(), len(g.past), g.tips.copy(), g.manual_reading, g.wire_marker
        self.key(pg.K_KP1)
        self.use(g.input_rect(1).center)
        self.shift(g)
        self.assertEqual((g.snapshot(), len(g.past), g.tips, g.manual_reading, g.wire_marker), before)
        self.assertIn("paused", g.input_message)
        self.use((820, 694))
        self.assertEqual((g.tips, g.manual_reading), (before[2], "5.00 V"))
        self.key(pg.K_2)
        self.assertEqual(self.ui.lead_values(g, True)[0], "FLOAT")
        self.key(pg.K_KP2)
        self.assertEqual((g.tips, g.manual_reading), (before[2], "5.00 V"))

    def test_pin_corners_then_rail_light_have_a_steady_alternative_without_covering_the_pin(self):
        pin, _ = self.first_signal()
        g = self.g
        loc = self.ui.project(board.point(pin))
        pad = self.ui.project(board.RAIL_PADS[TOP_PLUS].center)
        def pixels(pt, size):
            rect = pg.Rect((0, 0), size)
            rect.center = pt
            return pg.image.tobytes(g.c.screen.subsurface(rect), "RGB")

        label = pixels(loc, (24, 20))
        for steady in (False, True):
            g.c.reduced_motion = self.app.settings["reduced_motion"] = steady
            self.key(pg.K_1, delay=.01)
            pin_states, rail_states = set(), set()
            for _ in range(16):
                pin_states.add(pixels(loc, (70, 70)))
                rail_states.add(pixels(pad, (90, 31)))
                self.assertEqual(pixels(loc, (24, 20)), label)
                self.frame(1 / 30)
            if steady:
                self.assertEqual((len(pin_states), len(rail_states)), (1, 1))
            else:
                self.assertGreaterEqual(min(len(pin_states), len(rail_states)), 5)
            self.key(pg.K_ESCAPE)
