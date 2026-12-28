"""Night watch must distinguish a working zero from an undriven NOT output."""

from battery_quest.island.island_hint import HELP_BUTTON
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui
from tests.island.test_island import build


class NightWatchChecks(BoardWindowFixture):
    def connect(self, plan, *, spare=False):
        g = self.g
        for wire in build(g.pins, plan, alternate=spare, power_buttons=False, power_gates=False):
            for end in wire:
                self.use(g.view.screen(board.point(end)))
            self.assertIn(wire, g.wires)

    def panel(self, rect):
        if not self.ui.panels and not self.ui.drawer:
            self.key(pg.K_F4)
        self.use(rect.center, delay=.8)

    def visit(self, state, *, paid=0):
        g = self.g
        before = g.snapshot(), g.bits.copy(), g.stage, g.past.copy(), g.indication, g.start
        self.panel(HELP_BUTTON)
        visit = g.hint_visit
        self.assertTrue(visit.manual)
        self.assertEqual((visit.paid, len(visit.lines)), (bool(paid), 2 if paid else 1))
        hint = visit.illustration
        self.assertEqual(hint.state, state)
        if paid:
            self.assertEqual(visit.title, f"Hint {paid}")
            self.assertNotRegex(" ".join(visit.lines), r"\bR[12]\b|A to N1|N to L")
        elif g.can_record:
            self.assertEqual(visit.lines, (g.trial[1],))
        for page in range(len(visit.lines)):
            self.frame(20)
            self.assertIs(g.hint_visit, visit)
            self.assertEqual(visit.page, page)
            if state == "ready" or (state == "enable" and page == 1):
                original = hint.reading
                for bit in (0, 1):
                    self.key(pg.K_2 + bit)
                    row = hint.reading
                    self.assertEqual((hint.selected, row.input), (1 + bit, bit))
                    self.assertEqual(row.enable, g.circuit.rows[bit].levels["N-"])
                    self.assertEqual(row.drive, None if row.enable else 1 - bit)
                    self.assertEqual(row.lit, "L" in g.circuit.rows[bit].lit)
                    self.assertEqual((g.bits, g.stage), before[1:3])
                self.key(pg.K_1)
                self.assertEqual((hint.selected, hint.reading), (0, original))
            self.key(pg.K_RETURN, .8)
        self.assertIsNone(g.hint_visit)
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.past, g.indication, g.start), before)
        return hint

    def check(self):
        self.key(pg.K_RETURN)
        self.frame(10)

    def saved_repair(self, plan, old_hint, repair, *, lamp_first):
        self.begin(7)
        g = self.g
        if lamp_first:
            self.app.settings["reduced_motion"] = g.c.reduced_motion = True
            self.key(pg.K_F2)
        self.connect("+ PWR, + N+, - N-, A N1, " + plan, spare=lamp_first)
        self.check()
        self.assertTrue(g.circuit.error)
        for number in (1, 2):
            tip = self.visit("load", paid=number)
            self.assertEqual((tip.reading.input, tip.reading.output, tip.reading.lit), (0, 1, False))
            self.assertEqual((g.hints, g.rating), (number, 3 - number))
        self.panel(ui.REVIEW[1])
        saved = g.snapshot()
        self.g = g = self.player.reopen_island()
        self.app = self.player.app
        self.app.attach_window()
        self.ui = self.app.workspace
        g.begin(7)
        self.assertTrue(g.drafts.restore(g))
        self.frame()
        self.assertEqual((g.snapshot(), g.shown_hint, g.hint_page, g.hints), (saved, 2, 1, 2))
        self.assertEqual(g.speech(), tip.lines[1])

        self.connect(old_hint, spare=lamp_first)
        self.assertEqual(g.circuit.bare_leds, {"L"})
        self.assertEqual(g.live_paid_hint(2).state, "bypass")
        self.assertNotEqual(g.speech(), tip.lines[1])
        self.check()
        self.assertEqual(g.stage, 0)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), g.speech()), (saved, tip.lines[1]))
        self.connect(repair, spare=lamp_first)
        self.assertEqual([row.actual for row in g.circuit.rows], ["1", "0"])
        self.assertTrue(g.has_task_help and not g.ready)
        for stage, bit in enumerate((1, 0), 1):
            self.key(pg.K_1)
            row = self.visit("ready").reading
            self.assertTrue(row.powered and row.enabled)
            self.assertEqual((row.input, row.enable, row.output), (bit, 0, 1 - bit))
            self.assertEqual((row.lamp_first, row.lit, g.is_lit("L")), (lamp_first, not bit, not bit))
            self.check()
            self.assertEqual(g.stage, stage)
        self.check()
        self.assertEqual((g.mode, g.hints, g.best[7]), ("win", 2, 1))

    def test_resistor_before_lamp_does_not_need_an_output_shortcut(self):
        self.saved_repair("N R1, K -", "N L", "R2 L", lamp_first=False)

    def test_lamp_first_keeps_the_reversed_resistor_on_spare_holes(self):
        self.saved_repair("N L, R1 -", "K R1", "K R2", lamp_first=True)

    def test_enable_can_work_on_the_current_row_and_fail_the_next_one(self):
        self.begin(7)
        g = self.g
        self.connect("+ PWR, + N+, A N1, A N-, N L, K R2, R1 -")
        low = self.visit("enable", paid=1).reading
        self.assertTrue(low.powered and low.enabled and low.lit)
        self.assertEqual((low.input, low.enable, low.output), (0, 0, 1))
        self.key(pg.K_1)
        high = self.visit("enable", paid=2).reading
        self.assertEqual((high.input, high.enable, high.output), (1, 1, None))
        self.assertTrue(high.powered and not high.enabled and not high.lit)
        self.check()
        self.assertFalse(g.has_task_help or g.stage)

    def test_unpowered_output_reading_ground_is_not_a_driven_zero(self):
        self.begin(7)
        self.connect("+ PWR, A N1, - N-, N L, K R1, R2 -")
        missing = self.visit("power", paid=1).reading
        self.assertFalse(missing.powered or missing.enabled)
        self.assertIsNone(missing.output)
        self.connect("N -")
        grounded = self.visit("power", paid=2).reading
        self.assertEqual(grounded.output, 0)
        self.assertIsNone(grounded.drive)
        self.assertFalse(grounded.powered or grounded.enabled or grounded.lit)
        self.connect("+ N+")
        self.assertTrue(self.g.circuit.short)
        self.assertEqual(self.g.live_paid_hint(2).state, "short")

    def test_resistor_can_hold_a_released_output_at_either_button_voltage(self):
        self.begin(7)
        self.connect("+ PWR, + N+, + N-, A N1, N R2, R1 A", spare=True)
        for bit in (0, 1):
            if bit:
                self.use(self.g.input_rect(0).center)
            tip = self.visit("enable", paid=1 + bit)
            row = tip.reading
            self.assertTrue(row.powered and not row.enabled)
            self.assertIsNone(self.g.live.levels.get("N"))
            self.assertIsNone(row.drive)
            self.assertEqual((row.output, row.output_voltage), (bit, 5 * bit))
            self.assertEqual([example.output_voltage for example in tip.views[1:]], [0, 5])
