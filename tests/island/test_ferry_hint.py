"""Follow the Ferry bell hints through real faults, repairs and the eight input rows."""

from unittest.mock import patch

from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, normalized_wire
from battery_quest.island.island_hint import HELP_BUTTON
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui
from tests.island.test_island import build


class FerryHintChecks(BoardWindowFixture):
    def connect(self, plan, *, spare=False, supplies=False):
        g = self.g
        for jumper in build(g.pins, plan, alternate=spare, power_buttons=supplies, power_gates=supplies):
            for end in jumper:
                self.use(g.view.screen(board.point(end)))
            self.assertIn(jumper, g.wires)

    def panel(self, rect):
        if not self.ui.panels and not self.ui.drawer:
            self.key(pg.K_F4)
        self.use(rect.center, delay=.8)

    def visit(self, state, *, paid=0, compare=False):
        g = self.g
        before = g.snapshot(), g.bits.copy(), g.stage, g.past.copy(), g.indication, g.best.copy()
        self.panel(HELP_BUTTON)
        visit = g.hint_visit
        self.assertTrue(visit.manual)
        self.assertEqual((visit.paid, len(visit.lines)), (bool(paid), 2 if paid else 1))
        hint = visit.illustration
        self.assertEqual(hint.state, state)
        if paid:
            self.assertEqual(visit.title, f"Hint {paid}")
            self.assertNotRegex(" ".join(visit.lines), r"\b[ABOPK] to [OPLR]|\bR[12] to")
            self.key(pg.K_3)
            self.assertEqual(hint.selected, 0)
        if compare:
            original = hint.reading
            for index, bits in ((1, (1, 0, 0)), (2, (1, 0, 1)), (3, (0, 0, 1)), (0, original.bits)):
                self.key(pg.K_1 + index)
                self.assertEqual((hint.selected, hint.reading.bits), (index, bits))
                self.assertEqual(hint.reading.lit, bool((bits[0] or bits[1]) and bits[2]))
                self.assertEqual(g.bits, before[1])
            self.assertEqual(hint.reading, original)
        for index in range(len(visit.lines)):
            self.frame(20)
            self.assertIs(g.hint_visit, visit)
            self.assertEqual(visit.page, index)
            self.key(pg.K_RETURN, .8)
        self.assertIsNone(g.hint_visit)
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.past, g.indication, g.best), before)
        return hint

    def check(self):
        self.key(pg.K_RETURN)
        self.frame(10)

    def test_open_button_repair_keeps_the_goal_and_specific_wrong_feed_steps(self):
        self.begin(27)
        g = self.g
        self.move((0, 0))

        def header():
            with patch.object(ui.board_text, "show", wraps=ui.board_text.show) as show:
                self.frame()
            return [call.args[2] for call in show.call_args_list
                    if pg.Rect(call.args[1]).topleft == (128, 28)]

        self.check()
        self.assertEqual(header(), [g.level.goal])
        saved = g.snapshot()
        self.click(ui.QUICK_EXPLAIN.center)
        self.assertIsNotNone(g.hint_visit)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.snapshot(), saved)

        self.use(g.case_wire_button.center)
        self.assertEqual(g.start, g.pins["PWR"])
        self.use(board.point(hole(0, 6, TOP_MINUS)))
        self.move((0, 0))
        self.check()
        self.assertTrue(g.circuit.wrong_feed("PWR", "+"))
        self.assertIn("Keep PWR in place", " ".join(header()))
        self.assertNotIn(27, g.best)

        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.check()
        self.assertEqual(header(), [g.level.goal])
        self.use(g.case_wire_button.center)
        end = hole(0, 2, TOP_PLUS)
        self.use(board.point(end))
        self.move((0, 0))
        self.check()
        self.assertEqual(tuple(g.wires), (normalized_wire(g.pins["PWR"], end),))
        self.assertEqual(g.checked_hole, g.pins["C+"])
        self.assertEqual(header(), [g.level.goal])

    def saved_repair(self, plan, state, wrong, repair, *, spare=False):
        self.begin(27)
        g = self.g
        if spare:
            self.app.settings["reduced_motion"] = g.c.reduced_motion = True
            self.key(pg.K_F2)
        self.connect(plan, spare=spare, supplies=True)
        self.check()
        self.assertTrue(g.circuit.error)
        for number in (1, 2):
            tip = self.visit(state, paid=number)
            self.assertEqual((g.hints, g.rating), (number, 3 - number))
        self.panel(ui.REVIEW[1])
        saved = g.snapshot()
        self.g = g = self.player.reopen_island()
        self.app = self.player.app
        self.app.attach_window()
        self.ui = self.app.workspace
        g.begin(27)
        self.assertTrue(g.drafts.restore(g))
        self.frame()
        self.assertEqual((g.snapshot(), g.shown_hint, g.hint_page, g.hints), (saved, 2, 1, 2))
        self.assertEqual(g.speech(), tip.lines[1])

        self.connect(wrong, spare=spare)
        if state == "signal":
            self.assertEqual(set(g.circuit.short_drivers), {"A", "B"})
            self.assertEqual(g.live_paid_hint(2).state, "short")
        else:
            self.assertEqual(g.circuit.bare_leds, {"L"})
            self.assertEqual(g.live_paid_hint(2).state, "bypass")
        self.assertNotEqual(g.speech(), tip.lines[1])
        self.check()
        self.assertNotIn(27, g.best)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), g.speech()), (saved, tip.lines[1]))
        self.connect(repair, spare=spare)
        self.assertTrue(g.has_task_help)
        self.assertFalse(g.trials)
        self.assertEqual("".join(row.actual for row in g.circuit.rows), "00010101")
        self.panel(ui.REVIEW[0])
        self.assertEqual((g.shown_hint, g.hint_page), (2, 1))
        self.assertIn("Check circuit", g.speech())
        self.assertNotIn("Done", g.speech())
        if self.ui.drawer:
            self.key(pg.K_ESCAPE)
        for key, lit in ((pg.K_1, False), (pg.K_3, True), (pg.K_1, False)):
            self.key(key)
            self.assertEqual(g.is_lit("L"), lit)
            reading = self.visit("ready").reading
            self.assertEqual(reading.lit, lit)
            self.assertEqual(reading.lamp_first, state == "signal")
        self.assertEqual((g.stage, g.hints), (0, 2))
        self.check()
        self.assertEqual((g.mode, g.best[27]), ("win", 1))

    def test_swapped_ports_do_not_need_a_second_source_on_the_same_input(self):
        self.saved_repair("B O1, A O2, C P1, P L, K R1, R2 -", "signal", "A O1", "O P2")

    def test_the_resistor_can_precede_the_lamp_on_spare_holes(self):
        self.saved_repair("A O1, B O2, O P2, C P1, P R1, K -", "load", "P L", "R2 L", spare=True)

    def test_reversed_resistor_and_live_truth_rows_cost_no_stars(self):
        self.begin(27)
        g = self.g
        self.connect("B O1, A O2, O P1, C P2, P R2, R1 L, K -", supplies=True)
        seen = set()
        for key in (None, pg.K_1, pg.K_2, pg.K_1, pg.K_3, pg.K_1, pg.K_2, pg.K_1):
            if key:
                self.key(key)
            a, b, c = (g.bits[pin] for pin in "ABC")
            seen.add((a, b, c))
            self.assertEqual(g.live.levels["O"], a or b)
            self.assertEqual(g.live.levels["P"], (a or b) and c)
            self.assertEqual(g.is_lit("L"), bool((a or b) and c))
            row = self.visit("ready", compare=(a, b, c) == (0, 1, 1)).reading
            self.assertEqual(row.bits, (a, b, c))
            self.assertEqual((row.calls.sources, row.calls.inputs, row.calls.output), (("B", "A"), (b, a), a or b))
            self.assertEqual((row.permit.sources, row.permit.inputs), (("O", "C"), (a or b, c)))
            self.assertEqual(row.permit.output, (a or b) and c)
            self.assertTrue(row.calls.supplied and row.permit.supplied)
            self.assertFalse(row.lamp_first)
            self.assertEqual(row.lit, g.is_lit("L"))
        self.assertEqual((len(seen), g.stage, g.hints), (8, 0, 0))
        self.check()
        self.assertEqual((g.mode, g.best[27]), ("win", 3))

    def test_extra_and_gate_can_check_each_dock_before_the_final_or(self):
        self.begin(27)
        g = self.g
        for key in (pg.K_g, pg.K_TAB, pg.K_RETURN, pg.K_RIGHT, pg.K_RETURN):
            self.key(key)
        self.assertEqual(g.extra_gates, ("AND",))
        self.connect("A P1, B G1a, C P2 G1b, O R1, R2 L, K -, P O2, G1 O1", supplies=True)
        self.key(pg.K_2)
        self.key(pg.K_3)
        self.assertEqual((g.live.levels["P"], g.live.levels["O"]), (0, 1))
        rating = g.rating
        row = self.visit("ready", compare=True).reading
        self.assertTrue(row.custom and row.lit)
        self.assertIs(row.lamp_first, False)
        self.assertEqual(row.lamp_source, "O")
        self.check()
        self.assertEqual(g.mode, "confirm")  # This build uses more than the minimum wire count.
        finish, = (rect for rect, action in g.c.targets if action == g.complete)
        self.click(finish.center)
        self.assertEqual(g.mode, "win")
        self.assertEqual((g.best[27], g.hints), (rating, 0))
