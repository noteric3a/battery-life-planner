"""The preview, jump and keyboard cursor must all name the same installed component."""

from battery_quest.common.wiring import normalized_wire
from battery_quest.sandbox.sandbox_library import card
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui


class PartFinderChecks(BoardWindowFixture):
    def logic(self, name):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        g.replace_board(name)
        self.frame()
        return g

    def other_gate(self):
        self.begin(31)
        g = self.g
        self.use(board.body(g, 2).center)
        self.use((902, 642))
        self.use(board.block(14).center)
        self.use((752, 642))
        self.assertEqual((g.slots[2], g.page), (14, 0))
        self.use(board.point(g.pins["A"]))
        return g

    def test_next_card_caption_tracks_page_and_actual_gate_before_committing(self):
        g, w = self.other_gate(), self.ui
        start = g.pins["A"]
        before = g.wires.copy(), g.slots.copy(), len(g.past)
        self.key(pg.K_F3)
        self.key(pg.K_RIGHT)
        for i, key in ((1, pg.K_RETURN), (2, pg.K_f), (1, pg.K_f), (2, pg.K_KP_ENTER)):
            if not w.drawer:
                self.key(pg.K_F3)
            choice = g.part_choice(g.pointer)
            self.assertEqual((choice.target, choice.action), (i, "Find"))
            self.assertIn(f"{i}/2 · B{i}", choice.note)
            self.assertEqual(board.card_prompt(g, ""), choice.note)
            for pin in g.level.modules[i].terminals:
                self.assertIn(pin, choice.note.split())
            self.key(key, delay=.02)
            self.assertEqual((g.page, g.view.framed, g.start), (i - 1, i, start))
            self.assertEqual(w.contacts.target, g.pins["N1" if i == 1 else "F1"])
            self.assertTrue(g.view.crop.contains(board.mounted_area(g, i)))
            self.assertIsNone(g.moving)
            self.assertEqual((g.wires, g.slots, len(g.past)), before)
        self.key(pg.K_RETURN)
        self.assertIn(normalized_wire(start, g.pins["F1"]), g.wires)
        self.assertEqual(len(g.past), before[-1] + 1)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.wires, g.slots, len(g.past)), before)

    def test_no_stock_does_not_cancel_a_wire_on_click_enter_or_f(self):
        g, w = self.g, self.ui
        g.begin(26)
        self.frame()
        self.assertTrue(g.installing)
        self.use(board.point(g.pins["+"]))
        old = g.start, g.snapshot(), len(g.past)
        self.key(pg.K_F3)
        rect = board.card(g, 0)
        self.assertTrue(g.part_choice(rect.center).paused)
        for key in (pg.K_f, pg.K_RETURN):
            self.key(key)
            self.assertEqual(w.drawer, "parts")
        for button in (1, 3):
            self.use(rect.center, button=button)
            self.assertEqual(w.drawer, "parts")
        self.key(pg.K_ESCAPE)
        self.key(pg.K_F2)
        self.use(rect.center)
        self.assertEqual((g.start, g.snapshot(), len(g.past)), old)
        self.assertIsNone(g.moving)
        self.key(pg.K_ESCAPE)
        self.use(rect.center)
        self.assertEqual(g.moving, 0)

    def test_place_all_follows_the_same_pause_rule_in_both_views(self):
        g = self.g
        g.begin(26)
        self.frame()
        self.use(board.point(g.pins["+"]))
        old = g.start, g.snapshot(), len(g.past)
        self.assertEqual(board.card_prompt(g, ""), "Finish the wire before placing parts.")
        self.click(ui.QUICK.center)
        self.assertEqual((g.start, g.snapshot(), len(g.past)), old)
        self.key(pg.K_F3)
        self.use(ui.PLACE.center)
        self.assertEqual((g.start, g.snapshot(), len(g.past)), old)
        if self.ui.drawer:
            self.key(pg.K_ESCAPE)
        self.key(pg.K_F2)
        self.use(ui.PLACE.center)
        self.assertEqual((g.start, g.snapshot(), len(g.past)), old)
        self.key(pg.K_ESCAPE)
        self.use(ui.PLACE.center)
        self.assertFalse(g.installing)
        self.assertEqual(len(g.past), old[-1] + 1)

    def test_upcoming_copy_lights_before_the_jump_and_unrelated_pins_stay_clear(self):
        self.begin(31)
        g, w = self.g, self.ui
        box = board.card(g, 1)
        self.key(pg.K_F2)
        self.move(w.project(box.center))
        self.frame()
        for i in (1, 2):
            for label in g.level.modules[i].terminals:
                x, y = board.point(g.pins[label])
                # Sample above the pin, clear of the adjacent pin's outline.
                ring = g.c.screen.get_at((x, y - 14))
                self.assertEqual(ring == pg.Color("#e99413"), i == 1, label)
        self.key(pg.K_F2)
        for owner in (1, 2, 1):
            if not w.drawer:
                self.click(ui.PARTS.center)
            pos = w.project(box.center)
            self.move(pos)
            self.frame(.42)
            self.assertEqual(g.part_choice(g.pointer).target, owner)
            self.assertEqual(board.next_copy(g, (1, 2)), owner)
            self.click(pos, delay=.04)
            self.assertEqual(g.view.framed, owner)
            self.assertIsNotNone(g.motion.destination)
            self.assertEqual(g.motion.destination[3], board.mounted_area(g, owner))
            self.frame(.4)
            self.assertIsNone(g.motion.destination)
        self.assertFalse(g.wires)

    def test_shortcut_modifiers_never_activate_a_part_or_the_board_below(self):
        g = self.other_gate()
        self.key(pg.K_F3)
        old = g.start, g.snapshot(), g.view.framed, g.pointer
        for mod, key in ((pg.KMOD_CTRL, pg.K_LCTRL), (pg.KMOD_ALT, pg.K_RALT),
                         (pg.KMOD_SHIFT, pg.K_LSHIFT)):
            for k in (key, pg.K_RETURN, pg.K_KP_ENTER, pg.K_f):
                with self.subTest(k=k, mod=mod):
                    self.key(k, mod=mod)
                    self.assertEqual(self.ui.drawer, "parts")
                    self.assertEqual((g.start, g.snapshot(), g.view.framed, g.pointer), old)
        for k in (pg.K_f, pg.K_KP_ENTER, pg.K_RETURN):
            self.key(k, repeat=True)
            self.assertEqual(self.ui.drawer, "parts")
            self.assertEqual((g.start, g.snapshot(), g.view.framed, g.pointer), old)

    def test_full_stack_has_no_place_action_while_a_part_is_held(self):
        self.begin(31)
        g = self.g
        self.use(board.body(g, 2).center)
        self.assertEqual(g.moving, 2)
        before = g.snapshot(), len(g.past)
        self.key(pg.K_F3)
        self.key(pg.K_RIGHT)
        choice = g.part_choice(g.pointer)
        self.assertTrue(choice.paused, choice)
        self.key(pg.K_RETURN)
        self.assertEqual((self.ui.drawer, g.moving), ("parts", 2))
        self.assertEqual((g.snapshot(), len(g.past)), before)

    def test_selecting_a_register_row_aims_at_that_exact_d_or_q(self):
        self.begin(43)
        g = self.g
        self.use(board.point(g.pins["A"]))
        for owner, rect in board.memory_columns(g, 1):
            for offset, pin in zip((-9, 9), g.level.modules[owner].pins):
                self.key(pg.K_F3)
                self.move(self.ui.project((rect.centerx, rect.centery + offset)))
                self.frame()
                self.assertEqual(board.memory_at(g, g.pointer), (owner, pin))
                self.key(pg.K_f if owner == 1 else pg.K_RETURN)
                self.assertEqual(g.view.framed, owner)
                self.assertEqual(self.ui.contacts.target, g.pins[pin], pin)
                self.assertEqual(g.start, g.pins["A"])
                self.assertFalse(g.wires)

    def test_sandbox_search_never_spawns_a_part_or_drops_a_wire(self):
        g = self.logic("Two-button AND")
        w = self.ui
        self.use(board.point(g.pins["B"]))
        old = g.start, g.snapshot(), len(g.past), g.path.read_bytes()
        self.click(ui.PARTS.center)
        self.use(card("xor").center)
        self.assertEqual(w.drawer, "parts")
        self.assertTrue(g.part_choice(card("xor").center).paused)
        self.use(card("and").center)
        self.assertIsNone(w.drawer)
        self.assertEqual(g.view.framed, g.keys.index("and"))
        self.assertIsNone(g.pending)
        self.assertEqual((g.start, g.snapshot(), len(g.past), g.path.read_bytes()), old)
        self.key(pg.K_ESCAPE)
        self.click(ui.PARTS.center)
        self.use(card("and").center)
        self.assertEqual(g.pending, "and")
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), len(g.past)), old[1:3])

    def test_sandbox_meter_search_moves_only_the_chosen_probe_then_allows_swaps(self):
        g = self.logic("Voltage divider")
        self.key(pg.K_m)
        for pin in ("R1", "-"):
            self.use(board.point(g.pins[pin]))
        before = g.snapshot(), len(g.past), g.tips.copy()
        self.assertEqual(g.manual_reading, "5.00 V")
        self.key(pg.K_TAB)
        self.assertEqual(g.moving_tip, 0)
        self.click(ui.PARTS.center)
        self.use(card("r680").center)
        self.assertTrue(g.part_choice(card("r680").center).paused)
        self.assertIsNone(g.pending)
        self.use(card("r330").center)
        self.key(pg.K_F3)
        self.key(pg.K_RETURN)
        self.assertEqual((g.view.framed, self.ui.contacts.target), (1, g.pins["R2"]))
        self.assertEqual((g.snapshot(), len(g.past), g.tips), before)
        self.key(pg.K_RETURN)
        self.assertEqual((g.tips, g.manual_reading), ([g.pins["R2"], g.pins["-"]], "2.50 V"))
        self.key(pg.K_ESCAPE)
        self.use((830, 694))
        tips = g.tips.copy()
        self.click(ui.PARTS.center)
        self.use(card("r680").center)
        self.assertEqual(g.pending, "r680")
        self.use(board.body(g, 0).center)
        self.assertEqual((g.manual_reading, g.tips), ("1.63 V", tips))
        self.assertEqual(g.keys, ["r680", "r330"])
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), g.tips, g.manual_reading), (before[0], tips, "2.50 V"))
