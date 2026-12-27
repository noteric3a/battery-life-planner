"""Read the circuit under test, including loads with no resistor heating."""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.island.island_flow import trace
from battery_quest.island.trace_key import draw_legend, replay_key
from tests.island.test_board_workspace import BoardWindowFixture, pg
from tests.sandbox.test_sandbox_circuit import board


class SandboxKey(TestCase):
    def check_board(self, parts, wiring, bit=1, alternate=False):
        circuit = board(parts, wiring, alternate=alternate, A=bit)
        row = circuit.rows[0]
        flow = trace(circuit, row)
        self.assertTrue(flow.active)
        return SimpleNamespace(circuit=circuit, flow=flow, live=row, bits=circuit.inputs,
                               c=SimpleNamespace(reduced_motion=False))

    def test_unloaded_input_sees_a_high_through_either_end_of_two_resistors(self):
        for plan in ("A R1, T1 T2, R2 X1", "A T1, R1 R2, T2 X1"):
            for alternate in (False, True):
                with self.subTest(plan=plan, alternate=alternate):
                    g = self.check_board("button not r330 r680", plan, alternate=alternate)
                    self.assertEqual(g.live.levels["X1"], 1)
                    self.assertEqual(len(g.flow.signal_parts), 2)
                    self.assertEqual(replay_key(g).icon, "voltage")

    def test_low_output_can_sink_current_and_light_a_lamp(self):
        g = self.check_board("button nand r330 red", "A X1 Y1, + R1, T1 A1, K1 O1")
        self.assertEqual(g.live.levels["O1"], 0)
        self.assertIn("A1", g.live.lit)
        self.assertEqual(replay_key(g).icon, "heat")
        g.c.reduced_motion = True
        self.assertEqual(replay_key(g).icon, "resistor")

    def test_unsafe_lamp_takes_priority_over_a_separate_conducting_resistor(self):
        g = self.check_board("button not r330 red r680", "A X1, O1 A1, K1 -, + R2, T2 -", bit=0)
        self.assertEqual(replay_key(g).title, "Unsafe")

    def test_missing_and_disabled_outputs_are_distinct_without_a_campaign_target(self):
        missing = self.check_board("button and r330 red", "A X1, O1 A1, K1 T1, R1 -")
        disabled = self.check_board("button not r330 red", "A O1-, A X1, O1 A1, K1 T1, R1 -")
        self.assertEqual(replay_key(missing).title, "Unknown")
        self.assertEqual(replay_key(disabled).title, "Gate off")


class CampaignKey(BoardWindowFixture):
    def test_same_lamp_with_a_missing_input_a_low_and_a_high(self):
        self.begin(8, wired=True)
        g = self.g
        self.key(pg.K_1)
        for expected in ("Low", "Heat", "Unknown"):
            with self.subTest(expected=expected):
                if expected == "Heat":
                    self.key(pg.K_2)
                elif expected == "Unknown":
                    g.remove(next(w for w in g.wires if g.pins["P2"] in w))
                    self.frame()
                before = g.snapshot(), g.bits.copy(), g.stage, g.hints
                self.key(pg.K_RETURN, .02)
                self.assertEqual(g.mode, "flow")
                self.assertEqual(replay_key(g).title, expected)
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), before)

    def test_input_strip_does_not_advertise_an_unpowered_button_as_zero(self):
        self.begin(8, wired=True)
        g = self.g
        g.remove(next(w for w in g.wires if g.pins["PWR"] in w))
        self.frame()
        g.flow = trace(g.circuit, g.live)
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            draw_legend(g, 639)
        self.assertEqual([call.args[2] for call in labels.call_args_list][-4:], ["A", "?", "B", "?"])

    def test_heat_icon_moves_and_reduced_current_symbol_stays_still_in_both_layouts(self):
        self.begin(1, wired=True)
        g = self.g
        for guide in (False, True):
            if guide:
                self.key(pg.K_F2)
            area = (34, 700, 174, 36) if guide else (22, 34, 174, 28)
            for steady in (False, True):
                with self.subTest(guide=guide, steady=steady):
                    self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                    self.key(pg.K_RETURN, .02)
                    self.assertEqual(replay_key(g).title, "Current" if steady else "Heat")
                    badge = g.c.screen.subsurface(area)
                    before = pg.image.tobytes(badge, "RGB")
                    self.frame(.16)
                    self.assertEqual(pg.image.tobytes(badge, "RGB") == before, steady)
                    self.key(pg.K_ESCAPE)
