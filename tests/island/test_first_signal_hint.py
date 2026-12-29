"""Follow a saved First signal hint through a real repair and both button checks."""

from unittest.mock import patch

from battery_quest.common.wiring import TOP_PLUS, hole, normalized_wire
from battery_quest.island.island_editor import WIRE_ENDS
from battery_quest.island.island_hint import HELP_BUTTON
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui
from tests.island.test_island import build


class FirstSignalChecks(BoardWindowFixture):
    def connect(self, plan, *, spare=False):
        for wire in build(self.g.pins, plan, alternate=spare, power_buttons=False):
            for end in wire:
                self.use(board.point(end))
            self.assertIn(wire, self.g.wires)

    def use_panel(self, rect):
        if not self.ui.panels and not self.ui.drawer:
            self.key(pg.K_F4)
        self.use(rect.center, delay=.8)

    def help_visit(self, state, *, paid=0):
        g = self.g
        before = g.snapshot(), g.bits.copy(), g.stage, g.past.copy(), g.indication, g.start
        self.use_panel(HELP_BUTTON)
        visit = g.hint_visit
        self.assertTrue(visit.manual)
        self.assertEqual((visit.paid, visit.illustration.state), (bool(paid), state))
        if paid:
            self.assertEqual((visit.title, len(visit.lines)), (f"Hint {paid}", 2))
            self.assertNotRegex(" ".join(visit.lines), r"\bR[12]\b|A to L|K to R")
        else:
            self.assertEqual(len(visit.lines), 1)
            if g.start:
                self.assertIn("Finish the wire or press Esc", visit.lines[0])
                self.assertNotIn("press 1", visit.lines[0])
            elif g.ready:
                self.assertIn("Finish level", visit.lines[0])
            elif g.can_record:
                self.assertIn("Check task", visit.lines[0])
            else:
                setting = "on" if g.trial[0] == "1" else "off"
                self.assertIn(f"turn it {setting}", visit.lines[0])
        for page in range(len(visit.lines)):
            self.key(pg.K_1)
            self.frame(20)
            self.assertIs(g.hint_visit, visit)
            self.assertEqual(visit.page, page)
            self.key(pg.K_RETURN, .8)
        self.assertIsNone(g.hint_visit)
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.past, g.indication, g.start), before)
        return visit.lines

    def check(self):
        self.key(pg.K_RETURN)
        self.frame(10)

    def saved_repair(self, plan, old_hint, repair, *, spare=False):
        self.begin(26)
        g = self.g
        if spare:
            self.app.settings["reduced_motion"] = g.c.reduced_motion = True
            self.key(pg.K_F2)
        self.connect("+ PWR, " + plan, spare=spare)
        self.check()
        self.key(pg.K_h, .8)
        self.assertFalse(g.hint_visit.paid)
        self.key(pg.K_ESCAPE, .8)
        self.assertEqual(g.hints, 0)
        for number in (1, 2):
            lines = self.help_visit("gap", paid=number)
            self.assertIn("1 gap left", lines[0])
            self.assertEqual((g.hints, g.rating), (number, 3 - number))
        self.use_panel(ui.REVIEW[1])
        saved = g.snapshot()
        self.g = g = self.player.reopen_island()
        self.app = self.player.app
        self.app.attach_window()
        self.ui = self.app.workspace
        g.begin(26)
        self.assertTrue(g.drafts.restore(g))
        self.frame()
        self.assertEqual((g.snapshot(), g.hints, g.shown_hint, g.hint_page), (saved, 2, 2, 1))
        self.assertEqual(g.speech(), lines[1])

        # Both of the former Hint 2 routes bypassed the resistor on a valid alternate build.
        self.connect(old_hint, spare=spare)
        self.key(pg.K_1)  # The shortcut pauses, but the on-screen button can still be held.
        self.assertEqual(g.bits["A"], 0)
        for bit in (0, 1):
            self.assertEqual((g.bits["A"], g.stage, g.circuit.bare_leds), (bit, 0, {"L"}))
            self.assertEqual(g.live_paid_hint(2).state, "bypass")
            self.assertNotEqual(g.speech(), lines[1])
            self.use(g.input_rect(0).center)
        self.check()
        self.assertEqual(g.stage, 0)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), g.speech()), (saved, lines[1]))
        self.connect(repair, spare=spare)
        self.assertTrue(g.has_task_help and not g.ready)
        self.assertEqual(g.live_paid_hint(2).state, "off")
        for index, state in enumerate(("lit", "off"), 1):
            self.key(pg.K_1)
            self.assertEqual(g.is_lit("L"), state == "lit")
            self.use_panel(ui.REVIEW[0])
            self.assertEqual((g.shown_hint, g.hint_page), (2, 1))
            self.assertEqual(g.speech(), g.live_paid_hint(2).lines[1])
            self.help_visit(state)
            self.check()
            self.assertEqual(g.stage, index)
        self.help_visit("off")
        self.check()
        self.assertEqual((g.mode, g.hints, g.best[26]), ("win", 2, 1))

    def test_resistor_before_the_lamp_keeps_the_signal_protected(self):
        self.saved_repair("A R1, K -", "A L", "R2 L")

    def test_lamp_first_can_return_through_either_end_of_the_resistor(self):
        self.saved_repair("A L, R1 -", "K R1", "K R2", spare=True)

    def test_lamp_tied_to_the_supply_cannot_be_fixed_by_closing_a_gap(self):
        self.begin(26)
        self.connect("+ PWR L R1, A R2")
        lines = self.help_visit("wiring", paid=1)
        self.assertNotIn("gap left", " ".join(lines))
        self.connect("K -")
        self.assertEqual(self.g.circuit.bare_leds, {"L"})
        self.assertEqual(self.g.live_paid_hint(1).state, "bypass")

    def test_dormant_lamp_bypass_is_flagged_before_powering_the_button(self):
        for sink in ("-", "A"):
            with self.subTest(sink=sink):
                self.begin(26)
                self.connect(f"PWR L, K {sink}")
                self.assertFalse(self.g.circuit.bare_leds)
                self.help_visit("bypass", paid=1)
                self.connect("+ PWR")
                self.assertEqual(self.g.circuit.bare_leds, {"L"})
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertFalse(self.g.circuit.bare_leds)
                self.assertEqual(self.g.live_paid_hint(1).state, "bypass")

    def test_an_unpowered_button_and_a_released_button_are_different(self):
        self.begin(26)
        g = self.g
        self.connect("A R2, R1 L, K -")
        with patch.object(pg.key, "get_mods", return_value=pg.KMOD_SHIFT):
            self.use(board.body(g, 0).center)
        self.assertEqual((g.bits["A"], g.is_lit("L")), (1, False))
        self.help_visit("power", paid=1)
        self.connect("+ PWR")
        self.assertEqual((g.bits["A"], g.is_lit("L")), (1, True))
        self.help_visit("lit")
        self.key(pg.K_1)
        self.help_visit("off")
        self.assertEqual((g.stage, g.hints), (0, 1))

    def test_free_help_waits_for_the_loose_end_before_suggesting_the_button(self):
        self.begin(26, wired=True)
        self.key(pg.K_F2)
        g = self.g
        self.use(board.point(g.pins["PWR"]))
        self.help_visit("off")
        self.assertEqual(g.start, g.pins["PWR"])
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.start)
        self.help_visit("off")
        self.key(pg.K_1)
        self.assertEqual((g.bits["A"], g.is_lit("L"), g.stage, g.hints), (1, True, 0, 0))

    def test_checked_floating_power_moves_only_a_proven_existing_jumper(self):
        self.begin(26)
        g = self.g
        self.connect("A R2, R1 L, K -", spare=True)
        pin = g.pins["PWR"]
        mounted, loose = hole(0, pin[2], 1), hole(0, 14, 0)
        wire = normalized_wire(mounted, loose)
        for h in (mounted, loose, pin, hole(0, 28, 4)):
            self.use(board.point(h))
        self.check()
        self.assertIsNone(g.checked_repair_lead)
        self.assertEqual(g.repair_socket, pin)

        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.check()
        lead = g.checked_repair_lead
        self.assertEqual((lead.hole, lead.fixed, lead.wire), (mounted, loose, wire))
        self.assertIsNone(g.repair_socket)
        before = g.snapshot(), g.past.copy(), g.drafts.path.read_bytes()
        move = WIRE_ENDS[wire.index(loose)].center
        self.key(pg.K_s)
        self.assertEqual(g.selected, wire)
        self.use(move)
        self.assertEqual((g.moving_end, g.start), (loose, mounted))
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.checked_repair_lead, lead)
        self.assertEqual((g.snapshot(), g.past, g.drafts.path.read_bytes()), before)

        self.key(pg.K_s)
        self.use(move)
        supply = hole(0, 19, TOP_PLUS)
        self.use(g.view.screen(board.point(supply)))
        self.assertIn(normalized_wire(mounted, supply), g.wires)
        self.assertNotIn(wire, g.wires)
        self.assertEqual(len(g.wires), 4)
        self.check()
        for lit in (True, False):
            self.key(pg.K_1)
            self.assertEqual(g.is_lit("L"), lit)
            self.check()
        self.check()
        self.assertEqual((g.mode, g.hints, g.best[26]), ("win", 0, 3))
