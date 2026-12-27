"""Compare chip readings at a frozen moment without altering a jumper or a trial."""

from itertools import product
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from battery_quest.island import replay_gates as gates
from battery_quest.island.gate_display import gate_values
from battery_quest.island.island_flow import trace
from battery_quest.island.trace_key import replay_key
from tests.island.test_board_workspace import BoardWindowFixture, board, pg
from tests.sandbox.test_sandbox_circuit import board as circuit


class MountedGates(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = False

    def start_selector(self):
        self.begin(14, wired=True)
        for key in (pg.K_1, pg.K_2, pg.K_3):
            self.key(key)
        self.key(pg.K_RETURN, .02)

    def check_diagram(self, gate, expected):
        self.assertEqual(gates.focus(self.g), gate)
        with patch.object(gates, "pin", wraps=gates.pin) as pins:
            self.app.draw()
        self.assertTrue(pins.called)
        for call in pins.call_args_list:
            label, bit = call.args[2:]
            self.assertEqual(expected[label], bit)
        self.assertEqual({call.args[2] for call in pins.call_args_list}, set(expected))

    def test_click_the_other_branch_without_advancing_then_step_to_or(self):
        self.start_selector()
        g = self.g
        before = g.snapshot(), g.bits.copy(), g.stage, g.hints
        chips = {m.pins[-1]: m for m in g.circuit.blocks}
        for _ in range(4):
            self.key(pg.K_RIGHT, .03)
        self.check_diagram(chips["T"], {"T1": 1, "T2": 1, "T": 1})
        phase = g.flow_phase
        inactive = board.body(g, g.level.modules.index(chips["P"]))
        self.use(inactive.center)
        self.check_diagram(chips["P"], {"P1": 1, "P2": 0, "P": 0})
        self.frame(15)
        self.assertEqual(g.flow_phase, phase)
        self.key(pg.K_RIGHT)
        self.assertIsNone(gates.focus(g))
        self.key(pg.K_RIGHT)
        self.check_diagram(chips["O"], {"O1": 0, "O2": 1, "O": 1})
        self.key(pg.K_p)
        self.assertIsNone(gates.focus(g))
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), before)

    def test_tab_wraps_even_when_the_trace_would_select_the_last_gate(self):
        self.start_selector()
        g = self.g
        for _ in range(6):
            self.key(pg.K_RIGHT, .02)
        start = gates.focus(g)
        self.key(pg.K_TAB, repeat=True)
        self.key(pg.K_TAB, mod=pg.KMOD_CTRL)
        self.assertEqual(gates.focus(g), start)
        for mods in (0, pg.KMOD_SHIFT):
            seen = set()
            for _ in g.circuit.blocks:
                self.key(pg.K_TAB, mod=mods)
                seen.add(gates.focus(g))
            self.assertEqual(seen, set(g.circuit.blocks))
            self.assertEqual(gates.focus(g), start)

    def test_steady_low_is_readable_without_a_pulse_and_does_not_cover_the_case(self):
        self.begin(7, wired=True)
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_F2, .72)
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        self.key(pg.K_RETURN)
        self.key(pg.K_p)
        gate, = g.circuit.blocks
        self.assertNotIn((gate.power, "N"), g.flow.parts)
        self.assertIsNone(gates.focus(g))
        area = board.body(g, g.level.modules.index(gate))
        image = g.c.screen.subsurface(area)
        original = pg.image.tobytes(image, "RGB")
        self.key(pg.K_TAB)
        self.check_diagram(gate, {"IN": 1, "OUT": 0})
        self.assertEqual(pg.image.tobytes(image, "RGB"), original)
        self.use(board.point(g.pins["N1"]))
        self.assertEqual(gates.focus(g), gate)
        self.key(pg.K_TAB)
        self.assertIsNone(gates.focus(g))
        self.assertEqual(replay_key(g).title, "Low")

    def test_old_case_and_tab_do_not_choose_a_chip_on_an_unseen_step(self):
        self.start_selector()
        g = self.g
        self.key(pg.K_p)
        gate = gates.choices(g)[0]
        hit = self.ui.project(board.body(g, g.level.modules.index(gate)).center)
        self.player.meter_key(pg.K_RIGHT)
        self.press(hit)
        self.release(hit)
        self.player.meter_key(pg.K_TAB)
        self.frame()
        self.assertIsNone(g.replay_gate)
        self.click(hit)
        self.assertEqual(gates.focus(g), gate)


class FreePlayGates(TestCase):
    regular = "B X1, A Y1, O1 R1, T1 A1, K1 -, + R2, T2 -"
    inverter = "A X1, B O1-, O1 R1, T1 A1, K1 -, + R2, T2 -"

    def paused(self, op, plan, a, b):
        c = circuit(f"button button {op} r330 red r680", plan, A=a, B=b)
        row = c.rows[0]
        replay = trace(c, row)
        self.assertTrue(replay.active)
        return SimpleNamespace(circuit=c, pins=c.pins, page=0, live=row, mode="flow", flow=replay,
                               flow_paused=True, replay_gate=None, flow_phase=.02, c=SimpleNamespace(reduced_motion=False))

    def test_each_truth_row_follows_swapped_inputs_including_a_real_zero(self):
        for op, truth in (("and", "0001"), ("or", "0111"), ("xor", "0110"), ("nand", "1110"), ("nor", "1000")):
            for a, b in product((0, 1), repeat=2):
                with self.subTest(op=op, a=a, b=b):
                    g = self.paused(op, self.regular, a, b)
                    gates.cycle(g, 1)
                    gate = gates.focus(g)
                    self.assertEqual(gate.op, op.upper())
                    self.assertEqual(gate_values(g, gate)[0], (b, a, int(truth[2 * a + b])))

    def test_the_return_path_of_an_active_low_lamp_is_a_real_crossing(self):
        g = self.paused("and", "B X1, A Y1, + R1, T1 A1, K1 O1, + R2, T2 -", 1, 0)
        self.assertIn("A1", g.live.lit)
        self.assertEqual(g.live.levels["O1"], 0)
        g.flow_phase = g.flow.parts["O1", "O1-"] - .15
        self.assertEqual(gates.focus(g).pins[-1], "O1")

    def test_unpowered_backfed_pin_does_not_count_as_a_gate_output(self):
        g = self.paused("not", self.inverter + ", O1+ X1, A O1", 1, 1)
        self.assertEqual(g.live.levels["O1"], 1)
        self.assertFalse(gates.choices(g))

    def test_warnings_win_even_when_another_branch_conducts(self):
        for op, wiring, status in (("not", self.inverter, "Gate off"),
                                   ("and", self.regular.replace("B X1, ", ""), "Unknown"),
                                   ("or", "A X1, B Y1, O1 A1, K1 -, + R2, T2 -", "Unsafe")):
            with self.subTest(op=op):
                g = self.paused(op, wiring, 1, 1)
                gates.cycle(g, 1)
                self.assertIsNone(gates.focus(g))
                self.assertEqual(replay_key(g).title, status)
