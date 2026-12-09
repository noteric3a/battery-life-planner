"""Check the part catalog, pin numbering, and static 74HC circuits."""

import tempfile
import unittest
from itertools import product
from pathlib import Path

from battery_quest.common.wiring import (
    LOGIC,
    TOP_MINUS,
    TOP_PLUS,
    Nets,
    Wiring,
    hole,
    locations,
    normalized_wire,
    pin_end,
    pins,
)
from battery_quest.planner.breadboard import (
    Board,
    Profile,
    Socket,
    demo_board,
    load_catalog,
    read_board,
    save_board,
    simulate,
)
from battery_quest.planner.kicad_import import import_board
from battery_quest.planner.power_model import Supply


class CatalogChecks(unittest.TestCase):
    """Check catalog entries against their board footprints and profiles."""

    @classmethod
    def setUpClass(cls):
        """Load the shared catalog of component presets."""
        cls.catalog = load_catalog()

    def test_all_presets_can_be_wired_saved_and_simulated(self):
        """Round-trip a board of every preset and compare its wiring and runtime."""
        board = demo_board(self.catalog)
        board.wiring = Wiring.from_parallel(board)
        self.assertGreaterEqual(len(board), 83)
        for socket in board.values():
            with self.subTest(part=socket.label):
                self.assertTrue(socket.profile.source.startswith("https://"))
                contacts = pins(socket.profile.art)
                self.assertEqual(len({p.key for p in contacts}), len(contacts))
                self.assertTrue({"vin", "ground"}.issubset(p.role for p in contacts))
        estimate = simulate(board, Supply(), 96, strict=True)[0]
        self.assertEqual(len(estimate.components), len(board))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "parts.json"
            save_board(path, board, Supply(), 96)
            restored, pack, target = read_board(path)
        self.assertEqual(restored.wiring, board.wiring)
        self.assertEqual(simulate(restored, pack, target, strict=True)[0], estimate)

    def test_kicad_aliases_and_legacy_capacitor(self):
        """Resolve KiCad aliases and supply a capacitance for older profiles."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "parts.xml"
            path.write_text(
                '<export><components><comp ref="U1"><value>SN74HC08N</value></comp>'
                '<comp ref="U2"><value>MPU-6050</value></comp>'
                '<comp ref="U3"><value>SSD1306</value></comp></components></export>'
            )
            parts = import_board(path, self.catalog)
        self.assertEqual([s.profile.art for s in parts.values()], ["74hc08", "mpu6050", "ssd1306"])
        legacy = Profile.from_fields({"art": "capacitor", "active_ma": 0, "sleep_ma": 0, "duty": 1})
        self.assertEqual(legacy.capacitance_nf, 100)

    def test_servo_and_one_wire_power_pins(self):
        """Check servo and sensor pin names and require a ground return."""
        board = demo_board(self.catalog, ["SG92R servo", "DS18B20 temp"])
        board.wiring = Wiring.from_parallel(board)
        self.assertEqual([p.name for p in pins("sg92r")], ["GND", "V+", "PWM"])
        self.assertEqual([p.name for p in pins("ds18b20")], ["GND", "DQ", "VDD"])
        case = simulate(board, Supply(), 96, strict=True)[0]
        self.assertAlmostEqual(
            case.load_w, (250 * 0.25 + 8 * 0.75) * 0.005 + (1.5 * 0.1 + 0.001 * 0.9) * 0.0033
        )
        board.wiring.disconnect("pin", "P1")
        with self.assertRaisesRegex(ValueError, "GND"):
            simulate(board, Supply(), 96, strict=True)


class LogicChecks(unittest.TestCase):
    """Exercise the supported chip functions and their pin mappings."""

    @classmethod
    def setUpClass(cls):
        """Index catalog sockets by artwork ID for logic-circuit fixtures."""
        cls.by_art = {p.art: Socket(name, p) for name, p in load_catalog().items()}

    def circuit(self, art="74hc08"):
        """Place the chosen logic chip across the gap and wire its supply pins."""
        self.board = Board(U1=self.by_art[art])
        self.layout = self.board.wiring = Wiring({"U1": (0, 3, 4)})
        self.high = hole(0, 0, TOP_PLUS)
        self.low = hole(0, 0, TOP_MINUS)
        self.wire("VCC", self.high)
        self.wire("GND", self.low)

    def wire(self, pin, end):
        """Connect a named U1 pin and return the normalized jumper for later edits."""
        wire = normalized_wire(pin_end("U1", pin), end)
        self.layout.wires.add(wire)
        return wire

    def test_dip14_rows_and_package_specific_pins(self):
        """Check gate pin numbering and DIP placement in both orientations."""
        first_gate = {
            "quad": [1, 2, 3],
            "quad_nor": [2, 3, 1],
            "hex": [1, 2],
            "dual": [1, 2, 4, 5, 6],
            "triple": [1, 2, 13, 12],
        }
        for art, spec in LOGIC.items():
            with self.subTest(art=art):
                labels = [p.key for p in pins(art)]
                self.assertEqual([labels[6], labels[13]], ["GND", "VCC"])
                group = sorted(label for label in labels if label.startswith("1"))
                self.assertEqual([labels.index(label) + 1 for label in group], first_gate[spec["layout"]])
                pos = (0, 3, 4)
                self.assertTrue(Wiring().fits({}, art, pos))
                self.assertFalse(Wiring().fits({}, art, (0, 3, 1)))
                self.assertFalse(Wiring().fits({}, art, pos, turns=1))
                self.assertEqual(locations(art, pos)["VCC"], hole(0, 3, 4))
                self.assertEqual(locations(art, pos, 2)["VCC"], hole(0, 9, 5))

    def test_all_gate_truth_tables(self):
        """Compare each gate's output with its expected input combinations."""
        expected = {
            "00": "1110",
            "02": "1000",
            "04": "10",
            "08": "0001",
            "32": "0111",
            "86": "0110",
            "14": "10",
            "10": "11111110",
            "11": "00000001",
            "27": "10000000",
            "20": "1" * 15 + "0",
            "21": "0" * 15 + "1",
        }
        for code, table in expected.items():
            art = "74hc" + code
            inputs = [p.key for p in pins(art) if p.role == "input" and p.key.startswith("1")]
            self.assertEqual(len(table), 2 ** len(inputs))
            for bits, result in zip(product([0, 1], repeat=len(inputs)), table):
                with self.subTest(art=art, bits=bits):
                    self.circuit(art)
                    for key, bit in zip(inputs, bits):
                        self.wire(key, self.high if bit else self.low)
                    nets = Nets(self.board, self.layout)
                    self.assertEqual(nets.logic_state("U1", "1Y"), "HIGH" if result == "1" else "LOW")

    def test_cascade_changes_led_and_runtime_without_rewiring_load(self):
        """Switch cascaded gates and verify LED state and power draw change together."""
        self.circuit("74hc04")
        self.board["D1"] = self.by_art["yellow_led"]
        self.board["R1"] = Socket("1k", load_catalog()["1,000 Ω resistor"])
        self.layout.positions.update(D1=(0, 18, 7), R1=(0, 15, 6))
        self.wire("2Y", pin_end("U1", "1A"))
        self.wire("1Y", pin_end("R1", "1"))
        self.layout.wires.add(normalized_wire(pin_end("D1", "K"), self.low))
        with self.assertRaisesRegex(ValueError, "unknown"):
            simulate(self.board, Supply(), 96, strict=True)
        control = self.wire("2A", self.low)
        off = simulate(self.board, Supply(), 96, strict=True)[0]
        self.assertAlmostEqual(off.load_w, 0.000010)
        self.assertFalse(Nets(self.board, self.layout).power_led_on("D1"))
        self.layout.wires.remove(control)
        self.wire("2A", self.high)
        on = simulate(self.board, Supply(), 96, strict=True)[0]
        self.assertAlmostEqual(on.load_w - off.load_w, (5 - 1.95) / 1000 * 5 * 0.5)
        self.assertLess(on.runtime_h, off.runtime_h)
        self.assertTrue(Nets(self.board, self.layout).power_led_on("D1"))

    def test_output_can_sink_a_branch_from_vcc(self):
        """Confirm that a low output can light an LED fed from the positive rail."""
        self.circuit("74hc04")
        self.board["D1"] = self.by_art["blue_led"]
        self.layout.positions["D1"] = (0, 16, 5)
        self.layout.wires.add(normalized_wire(self.high, pin_end("D1", "A")))
        self.wire("1Y", pin_end("D1", "K"))
        control = self.wire("1A", self.low)
        off = simulate(self.board, Supply(), 96, strict=True)[0]
        self.assertFalse(Nets(self.board, self.layout).power_led_on("D1"))
        self.layout.wires.remove(control)
        self.wire("1A", self.high)
        on = simulate(self.board, Supply(), 96, strict=True)[0]
        self.assertTrue(Nets(self.board, self.layout).power_led_on("D1"))
        self.assertAlmostEqual(on.load_w - off.load_w, 0.05)

    def test_bad_supply_output_conflict_and_feedback(self):
        """Reject unsupported voltages, conflicting drivers and unresolved feedback."""
        self.circuit("74hc04")
        with self.assertRaisesRegex(ValueError, "2–6 V"):
            simulate(self.board, Supply(rail_v=9), 96, strict=True)
        short = self.wire("1Y", self.low)
        with self.assertRaisesRegex(ValueError, "Separate the drivers"):
            simulate(self.board, Supply(), 96, strict=True)
        self.layout.wires.remove(short)
        self.wire("1Y", pin_end("U1", "1A"))
        with self.assertRaisesRegex(ValueError, "unknown"):
            simulate(self.board, Supply(), 96, strict=True)
