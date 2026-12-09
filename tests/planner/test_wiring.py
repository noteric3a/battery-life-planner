"""Check physical breadboard connections, valid pin use and saved wiring migration."""

import json
import tempfile
import unittest
from pathlib import Path

from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, Nets, Wiring, hole, normalized_wire, pin_end
from battery_quest.planner.breadboard import (
    Board,
    Socket,
    default_supplies,
    load_catalog,
    read_board,
    save_board,
    simulate,
)


class BreadboardConnections(unittest.TestCase):
    """Check physical connectivity and power delivery across board strips."""

    def setUp(self):
        """Power a Pico beside an unconnected LED and TMP117 sensor."""
        catalog = load_catalog()
        self.board = Board(
            {
                ref: Socket(name, catalog[name])
                for ref, name in (
                    ("U1", "Raspberry Pi Pico"),
                    ("D1", "Kingbright WP7113ID"),
                    ("U2", "TI TMP117"),
                )
            }
        )
        self.board.wiring = Wiring({"U1": (0, 2, 2), "D1": (0, 24, 8), "U2": (0, 24, 2)})
        self.jump(hole(0, 1, TOP_PLUS), pin_end("U1", "right0"))
        self.jump(hole(0, 1, TOP_MINUS), pin_end("U1", "right2"))

    def jump(self, a, b):
        """Add a normalized jumper and return its key for disconnection."""
        wire = normalized_wire(a, b)
        self.board.wiring.wires.add(wire)
        return wire

    def test_gpio_led_via_tie_strips_and_center_gap(self):
        """Verify GPIO current follows connected strips and stops across the center gap."""
        pico_watts = simulate(self.board, default_supplies(), 24)[0].load_w
        # GP15 is at H22. I22 is on its strip. The LED anode is I25.
        self.jump(hole(0, 21, 8), hole(0, 24, 5))
        wrong = self.jump(hole(0, 25, 2), hole(0, 2, TOP_MINUS))
        self.assertNotIn("D1", Nets(self.board, self.board.wiring).powered)
        self.board.wiring.wires.remove(wrong)
        self.jump(hole(0, 25, 5), hole(0, 2, TOP_MINUS))
        watts = simulate(self.board, default_supplies(), 24)[0].load_w
        self.assertAlmostEqual(watts - pico_watts, 0.0165)
        self.board.wiring.positions["D1"] = (0, 27, 8)
        self.assertEqual(simulate(self.board, default_supplies(), 24)[0].load_w, pico_watts)

    def test_i2c_requires_distinct_gpio_on_powered_controller(self):
        """Require separate data and clock pins on a powered controller."""
        self.jump(pin_end("U1", "right4"), pin_end("U2", "VDD"))
        self.jump(pin_end("U1", "left17"), pin_end("U2", "GND"))
        self.jump(pin_end("U1", "left5"), pin_end("U2", "SDA"))
        same = self.jump(pin_end("U1", "left5"), pin_end("U2", "SCL"))
        nets = Nets(self.board, self.board.wiring)
        self.assertIn("U2", nets.powered)
        self.assertNotIn("U2", nets.signal_ready)
        self.board.wiring.wires.remove(same)
        self.jump(pin_end("U1", "left6"), pin_end("U2", "SCL"))
        self.assertIn("U2", Nets(self.board, self.board.wiring).signal_ready)
        self.board.wiring.wires.remove(normalized_wire(hole(0, 1, TOP_PLUS), pin_end("U1", "right0")))
        self.assertFalse(Nets(self.board, self.board.wiring).powered)

    def test_shorts_and_isolated_lower_bus(self):
        """Keep the lower bus isolated and report a direct supply short."""
        self.jump(hole(0, 1, 11), pin_end("D1", "K"))
        self.jump(pin_end("U1", "left19"), pin_end("D1", "A"))
        self.assertNotIn("D1", Nets(self.board, self.board.wiring).powered)
        self.jump(hole(0, 0, 11), hole(0, 3, TOP_MINUS))
        self.assertIn("D1", Nets(self.board, self.board.wiring).powered)
        self.jump(hole(0, 4, TOP_PLUS), hole(0, 3, 11))
        with self.assertRaisesRegex(ValueError, "short"):
            simulate(self.board, default_supplies(), 24)

    def test_positions_and_rewiring_round_trip(self):
        """Restore physical placement and jumpers, rejecting corrupt endpoints."""
        self.jump(pin_end("U1", "left19"), pin_end("D1", "A"))
        self.jump(hole(0, 0, TOP_MINUS), pin_end("D1", "K"))
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "board.json"
            save_board(file, self.board, default_supplies(), 24)
            restored, supplies, target = read_board(file)
            self.assertEqual(restored.wiring, self.board.wiring)
            self.assertEqual(simulate(restored, supplies, target), simulate(self.board, supplies, target))
            data = json.loads(file.read_text())
            data["wiring"]["jumpers"].append([["pin", "D1", "missing"], ["hole", 0, 0, -1]])
            file.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "endpoint"):
                read_board(file)

    def test_old_board_switches_migrate_without_new_loads(self):
        """Preserve disabled loads when converting legacy switches to wiring."""
        self.board["D1"].ground = False
        self.board["U2"].positive = False
        self.board.wiring = Wiring.from_parallel(self.board)
        self.assertEqual(Nets(self.board, self.board.wiring).powered, {"U1"})
        encoded = self.board.wiring.encoded()
        self.assertEqual(Wiring.decode(encoded, self.board).positions, self.board.wiring.positions)

    def test_footprints_cannot_overlap_or_run_off_the_board(self):
        """Reject overlaps and edge overhangs while allowing another board."""
        layout = self.board.wiring
        for at in ((0, 3, 2), (0, 29, 2), (0, 2, 8)):
            self.assertFalse(layout.fits(self.board, "pico", at))
        self.assertTrue(layout.fits(self.board, "pico", (1, 1, 2)))

    def test_controller_variants_drive_only_output_capable_pins(self):
        """Distinguish output-capable GPIOs from input-only pins on each controller."""
        catalog = load_catalog()
        variants = [
            ("Arduino Nano Classic", "right0", "left9"),  # D12 and analog-only A6
            ("ESP32-DevKitC V4", "right1", "left4"),  # GPIO23 and input-only GPIO34
        ]
        for name, output_pin, input_pin in variants:
            self.board["U1"] = Socket(name, catalog[name])
            self.board.wiring = Wiring.from_parallel(self.board)
            self.board.wiring.wires = {w for w in self.board.wiring.wires if pin_end("D1", "A") not in w}
            wire = self.jump(pin_end("U1", input_pin), pin_end("D1", "A"))
            self.assertNotIn("D1", Nets(self.board, self.board.wiring).powered)
            self.board.wiring.wires.remove(wire)
            self.jump(pin_end("U1", output_pin), pin_end("D1", "A"))
            self.assertIn("D1", Nets(self.board, self.board.wiring).powered)

    def test_replace_sensor_footprint_disconnects_matching_wires(self):
        """Disconnect sensor leads when the replacement changes its footprint."""
        self.jump(pin_end("U1", "left5"), pin_end("U2", "SDA"))
        self.jump(pin_end("U1", "left6"), pin_end("U2", "SCL"))
        self.jump(pin_end("U1", "right4"), pin_end("U2", "VDD"))
        self.jump(pin_end("U1", "left17"), pin_end("U2", "GND"))
        self.board.wiring.disconnect("pin", "U2")
        self.board["U2"] = Socket("BME280", load_catalog()["Bosch BME280"])
        self.assertNotIn("U2", Nets(self.board, self.board.wiring).signal_ready)

    def test_removing_part_keeps_hole_terminated_jumpers(self):
        """Retain loose hole-to-hole wires when deleting the sensor."""
        self.jump(pin_end("U1", "left5"), pin_end("U2", "SDA"))
        loose = self.jump(hole(0, 24, 2), hole(0, 2, 10))
        self.board.wiring.forget("U2")
        del self.board["U2"]
        self.assertIn(loose, self.board.wiring.wires)
        self.assertEqual(Nets(self.board, self.board.wiring).powered, {"U1"})
