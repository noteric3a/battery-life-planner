"""Exercise the live and hypothetical cases from a temporary campaign."""

import unittest

from tests.island import test_campaign as play
from battery_quest.island.gate_display import CASE_TRACE, signal_inks
from battery_quest.island.island_board import fault_part, point
from battery_quest.island.island_editor import WIRE_ENDS
from battery_quest.island.island_problem import BUILD, BUTTONS
from battery_quest.island.island_table import reviewed_row, table_layout

pg = play.pg


class TestbenchChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.g, self.app, self.click = self.player.g, self.player.app, self.player.click

    def key(self, key, **options):
        self.app.event(pg.event.Event(pg.KEYDOWN, key=key, **options))

    def wrong_board(self, number, plan):
        g = self.g
        g.begin(number)
        g.place_all()
        g.wires = dict.fromkeys(play.build(g.pins, plan), "Auto")
        g.update()
        if g.level.programmable:
            self.click((1100, 376))
            self.click((371, 376))
        self.assertTrue(g.circuit.failed_cases, g.circuit.error)

    def table(self):
        self.click((1094, 606))
        self.assertEqual(self.g.mode, "table")
        self.app.draw()
        return table_layout(len(self.g.circuit.rows))[2]

    def board_state(self):
        g = self.g
        return g.snapshot(), g.bits.copy(), g.stage, g.hints, len(g.past), g.start

    def test_problem_previews_use_the_goal_and_leave_the_real_board_alone(self):
        g = self.g
        for number in (27, 34, 39, 20):
            with self.subTest(number=number):
                g.begin(number)
                g.problem()
                before = self.board_state()
                example = g.preview
                self.click(BUTTONS[2 if number in (27, 20) else 1].center)
                if number == 20:
                    self.assertEqual((example.outputs["L1"], example.outputs["L0"]), ("0", "1"))
                    self.key(pg.K_t)
                    self.assertEqual((example.bits["Q1"], example.bits["Q0"]), (1, 0))
                else:
                    self.assertEqual(example.outputs["L"], "1")
                    self.key(pg.K_3)
                    self.assertEqual(example.outputs["L"], "0")
                previous = example.bits.copy()
                self.key(pg.K_1, repeat=True)
                self.key(pg.K_KP2, mod=pg.KMOD_CTRL)
                self.assertEqual(example.bits, previous)
                self.click(BUILD.center)
                self.assertEqual((g.mode, self.board_state()), ("play", before))

    def test_check_keeps_the_chosen_failure_or_offers_to_replay_another(self):
        g = self.g
        self.wrong_board(27, play.BUILDS[27].replace("C P2", "+ P2"))
        original = g.snapshot()
        self.assertEqual(set(g.circuit.failed_cases), {"010", "100", "110"})
        self.click(self.table()[6].center)
        self.assertEqual((g.mode, g.live.inputs), ("table", "110"))
        self.assertIsNone(g.marked_case)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.live.inputs, g.marked_case.inputs), ("110", "110"))
        self.player.check_circuit()
        case = g.circuit.failed_cases["110"]
        self.assertEqual(g.message, f"{case.tested} {case.result}")
        self.assertIn(case.clue, g.indication[2])
        self.assertNotIn(case.advice, g.message + g.indication[2])
        self.assertEqual(g.indication[0], point(g.pins["C"]))
        self.click(self.table()[7].center)
        self.assertTrue(g.live.passed)
        self.key(pg.K_ESCAPE)
        self.player.check_circuit()
        self.assertEqual((g.live.inputs, g.marked_case.inputs), ("111", "010"))
        self.click((641, 693))
        self.assertEqual((g.live.inputs, g.marked_case.inputs), ("010", "010"))
        self.assertEqual((g.snapshot(), g.stage, g.hints, g.best), (original, 0, 0, {}))

    def test_pick_and_exchange_spare_holes_on_crossed_loads_as_one_edit(self):
        g = self.g
        for number, pair in ((13, "L"), (36, "L"), (43, "D"), (49, "D")):
            with self.subTest(number=number):
                g.begin(number)
                g.place_all()
                crossed = play.BUILDS[number].replace(pair + "0", "@").replace(pair + "1", pair + "0")
                wires = play.build(g.pins, crossed.replace("@", pair + "1"), True)
                g.wires = {w: ("Red" if i % 2 else "Blue") for i, w in enumerate(wires)}
                g.update()
                before = self.board_state()
                self.player.check_circuit()
                case = g.marked_case
                self.assertEqual(g.drafts.boards[number]["tested_inputs"], case.inputs)
                lead = g.circuit.case_wire(case)
                self.assertEqual(lead.pin, pair + "1")
                self.assertNotEqual(lead.hole, g.pins[lead.pin])
                self.click(g.case_wire_button.center)
                self.assertEqual(g.selected, lead.wire)
                self.click(WIRE_ENDS[lead.wire.index(lead.fixed)].center)
                self.assertIsNone(g.swap_offer)
                self.key(pg.K_ESCAPE)
                self.assertIs(g.marked_case, case)
                for cancel in (True, False):
                    self.click(g.case_wire_button.center)
                    self.click(WIRE_ENDS[lead.wire.index(lead.hole)].center)
                    self.assertEqual(g.swap_offer.second.pin, pair + "0")
                    self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=g.case_wire_button.center,
                                                  rel=(0, 0), buttons=(0, 0, 0)))
                    self.app.draw()
                    offer = g.preview_swap
                    self.assertEqual(list(g.wires), wires)
                    if cancel:
                        self.key(pg.K_ESCAPE)
                        g.swap_leads(offer)  # Stale button from before Escape.
                        self.assertEqual(before, self.board_state())
                        self.assertTrue(g.indication and g.marked_case)
                self.click(g.case_wire_button.center)
                self.assertFalse(g.circuit.error or g.hints or g.marked_case)
                self.assertNotIn("tested_inputs", g.drafts.boards[number])
                self.assertEqual(g.bits, before[1])
                self.assertEqual(list(g.wires.items()), list(offer.apply(before[0][0]).items()))
                self.assertEqual(len(g.past), before[4] + 1)
                self.click((52, 642))
                self.assertEqual(g.snapshot(), before[0])
                self.assertTrue(g.circuit.failed_cases)

    def test_select_wire_never_guesses_between_branches_or_uses_a_stale_row(self):
        g = self.g
        self.wrong_board(50, play.BUILDS[50].replace("E P1 T1", "E T1, A P1"))
        self.player.check_circuit()
        case = g.marked_case
        self.assertEqual(g.circuit.case_wire(case).pin, "P1")
        self.key(pg.K_ESCAPE)
        g.select_case_wire(case)
        self.assertIsNone(g.selected)
        spare = play.hole(1, 17, 0)
        g.pages = 2
        g.wires[play.normalized_wire(g.pins["P1"], spare)] = "Blue"
        g.update()
        self.player.check_circuit()
        self.assertTrue(g.marked_case)
        self.assertIsNone(g.circuit.case_wire(g.marked_case))
        self.assertIsNone(g.circuit.case_wire(case))

    def test_switching_rows_moves_the_marker_to_the_correct_branch(self):
        g = self.g
        self.wrong_board(36, "A N1, B P1 T1, N P2 T2, P L0, T L1, K0 R1, R2 -, K1 U1, U2 -")
        for index, pin, lamp in ((1, "T", "L1"), (2, "P", "L0")):
            self.table()
            self.key(pg.K_DOWN)
            self.assertEqual(g.test_focus, index)
            self.key(pg.K_KP_ENTER)
            self.assertEqual(g.mode, "table")
            self.key(pg.K_ESCAPE)
            self.assertIn(lamp, g.marked_case.result)
            self.assertEqual(g.marked_hole, g.pins[pin])
            self.assertEqual(g.indication[0], point(g.pins[pin]))
            self.assertEqual(signal_inks(g), {g.circuit.nodes[lamp]: CASE_TRACE})
            self.assertIn(pin, g.level.modules[fault_part(g)].pins)
            self.assertEqual((g.stage, g.hints), (0, 0))

    def test_trace_lamp_then_data_input_without_moving_stored_bits(self):
        g = self.g
        self.wrong_board(50, "+ V, - G, A I, B J, E P1 T1, Q1 N1 L1 L0, N P2, P D1, "
                            "Q0 T2, T D0, K0 R1, R2 -, K1 U1, U2 -")
        before = self.board_state()
        for index, pin, subject in ((1, "Q1", "Lamp L0"), (8, "D1", "D1")):
            rows = self.table()
            self.click(rows[0].center)
            self.assertEqual(g.mode, "table")
            self.click(rows[index].center)
            self.assertEqual((g.mode, g.marked_case.inputs), ("play", format(index, "04b")))
            self.assertIn(subject, g.marked_case.result)
            self.assertFalse(self.g.view.crop.collidepoint(g.pointer))
            pos = point(g.pins[pin])
            self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
            self.assertEqual(g.pointer, pos)
            self.assertEqual(g.indication[0], point(g.pins[pin]))
            if pin == "D1":
                self.assertIn("P drives D1", g.marked_case.advice)
                self.assertEqual(signal_inks(g), {g.circuit.nodes["P"]: CASE_TRACE})
            self.click((641, 693))
            self.assertEqual(self.board_state(), before)

    def test_sweep_preserves_the_missed_sample_and_then_a_different_picked_case(self):
        g = self.g
        self.wrong_board(50, play.BUILDS[50].replace("E P1 T1", "E P1, A T1"))
        g.toggle("A")
        g.tick()
        g.tick()
        g.toggle("B")
        g.tick()
        before = self.board_state()
        self.assertTrue(g.live.passed)
        self.assertEqual((g.live.inputs, g.missed_tick.inputs), ("1110", "1111"))
        self.table()
        self.assertIs(reviewed_row(g), g.missed_tick)
        g.c.reduced_motion = True
        self.key(pg.K_SPACE)
        self.assertEqual(g.tested_cases, 16)
        self.app.draw()
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.marked_case.inputs, "1111")
        self.assertEqual(self.board_state(), before)
        rows = self.table()
        self.click(rows[13].center)
        self.assertEqual(g.marked_case.inputs, "1101")
        self.table()
        self.assertIs(reviewed_row(g), g.circuit.rows[13])
        self.click((941, table_layout(16)[0] + 36))
        self.assertEqual((g.mode, g.marked_case.inputs), ("play", "1101"))
        self.assertEqual(self.board_state(), before)
        self.table()
        self.click((589, table_layout(16)[0] + 36))  # B changes the actual inputs.
        self.assertIsNone(reviewed_row(g))

    def test_run_stop_and_return_keep_a_loose_wire(self):
        g = self.g
        self.wrong_board(8, "A P1 P2, P L, K R1, R2 -")
        self.click(point(g.pins["B"]))
        self.assertEqual(g.start, g.pins["B"])
        before = self.board_state()
        g.c.reduced_motion = False
        self.table()
        self.key(pg.K_SPACE)
        self.assertTrue(g.testing)
        self.key(pg.K_DOWN)
        self.key(pg.K_RETURN)
        self.assertEqual((g.mode, g.test_focus), ("table", None))
        self.key(pg.K_SPACE)
        self.assertIsNone(g.tested_cases)
        g.c.reduced_motion = True
        self.key(pg.K_SPACE)
        self.assertEqual(g.tested_cases, 4)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, self.board_state()), ("play", before))
        self.click(self.table()[2].center)
        self.assertEqual((g.mode, g.live.inputs, g.start), ("table", "10", g.pins["B"]))
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.live.inputs, g.start), ("play", "10", g.pins["B"]))
        self.assertIsNone(g.indication)
