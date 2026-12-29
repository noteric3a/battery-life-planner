"""Read the circuit under test, including loads with no resistor heating."""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.common.wiring import strip
from battery_quest.island.island_board import point
from battery_quest.island.island_flow import trace
from battery_quest.island.trace_key import draw_legend, replay_key
from tests.island.test_board_workspace import BoardWindowFixture, pg
from tests.island.test_island import build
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
    def test_known_radio_lamp_names_the_open_gate_input_in_both_check_layouts(self):
        self.begin(17)  # Radio relay
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        # The Nano drives the lamp directly. The emergency OR is powered and
        # installed, with its two inputs still open.
        for wire in build(g.pins, "+ V, - G, A I, B J, E L, K R1, R2 -", alternate=True):
            for contact in wire:
                self.use(point(contact))
        g.toggle("C")
        for guide, state in ((False, "0"), (True, "1")):
            with self.subTest(guide=guide, lamp=state):
                if guide:
                    self.key(pg.K_F2)
                    g.toggle("A")
                self.assertEqual(g.live.actual, state)
                self.assertNotIn("O1", g.live.levels)
                before = g.snapshot(), g.bits.copy(), g.stage, g.hints
                self.key(pg.K_RETURN, .02)
                self.assertEqual(g.mode, "flow")
                self.assertEqual(replay_key(g).pin, "O1")
                with patch.object(board_text, "show", wraps=board_text.show) as labels:
                    self.frame(.02)
                copy = [call.args[2] for call in labels.call_args_list]
                self.assertIn("Open input", copy)
                self.assertIn("No signal at O1. Check this input first.", copy)
                self.assertEqual(g.live.actual, state)
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), before)

        direct = {strip(g.pins[pin]) for pin in ("E", "L")}
        g.remove(next(wire for wire in g.wires if {strip(h) for h in wire} == direct))
        self.frame()
        self.key(pg.K_RETURN, .02)
        self.assertEqual(g.live.actual, "?")
        self.assertEqual((replay_key(g).title, replay_key(g).pin), ("Unknown", None))

    def test_open_duet_clock_names_missing_inputs_and_keeps_the_saved_pair(self):
        self.begin(43, wired=True)
        g = self.g
        for key in (pg.K_1, pg.K_2, pg.K_t, pg.K_1):
            self.key(key)
        self.assertEqual((g.live.levels["D0"], g.bits["Q1"], g.bits["Q0"]), (0, 1, 1))

        for pin, text in (("D1", "D1"), ("D0", "D1 and D0")):
            g.remove(next(wire for wire in g.wires if g.pins[pin] in wire))
            self.frame()
            before = g.snapshot(), g.bits.copy(), g.stage, g.hints
            for guide in (False, True):
                if guide != self.ui.panels:
                    self.key(pg.K_F2)
                self.app.settings["reduced_motion"] = g.c.reduced_motion = guide
                with self.subTest(pins=text, guide=guide):
                    self.key(pg.K_RETURN, .02)
                    self.assertEqual(g.mode, "flow")
                    self.assertEqual(replay_key(g)[:3],
                                     ("?", "Tick paused", f"No signal at {text}. Saved Q stays at 11."))
                    with patch.object(board_text, "show", wraps=board_text.show) as labels:
                        self.frame(.02)
                    copy = [call.args[2] for call in labels.call_args_list]
                    self.assertIn(f"No signal at {text}. Saved Q stays at 11.", copy)
                    if guide:
                        self.assertIn("Saved", copy)
                        self.assertIn("Tick waits until each D input has a signal.", copy)
                    self.key(pg.K_ESCAPE)
                    self.key(pg.K_t)
                    self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), before)

    def test_closed_and_unmounted_duet_clock_keep_the_existing_trace_keys(self):
        self.begin(43, wired=True)
        g = self.g
        self.key(pg.K_RETURN, .02)
        self.assertEqual(replay_key(g).title, "Low")
        self.key(pg.K_ESCAPE)

        chip = next(i for i, part in enumerate(g.level.modules) if "D1" in part.pins)
        g.put_back(chip)
        self.frame()
        self.key(pg.K_RETURN, .02)
        self.assertEqual(replay_key(g).title, "Unknown")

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
