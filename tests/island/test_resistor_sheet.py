"""Exercise the ideal resistor loop without disturbing any live wiring or memory."""

from unittest.mock import patch

from battery_quest.island import island_polarity as loop, memory_rows
from battery_quest.island.island_sheet import has_board_view
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class ResistorSheet(BoardWindowFixture):
    def state(self):
        g = self.g
        return (g.snapshot(), g.start, g.bits.copy(), g.past[:], g.future[:],
                g.hints, g.drafts.path.read_bytes())

    def open_part(self, number, first):
        self.begin(number)
        g = self.g
        self.use(board.point(g.pins["+"]))
        self.assertEqual(g.start, g.pins["+"])
        before = self.state()
        g.datasheet(next(m for m in g.level.modules if m.pins[0] == first))
        self.frame()
        self.assertFalse(has_board_view(g, g.sheet_module))
        boxes = [r for r, _ in g.c.targets]
        for rect in (loop.FLIP, loop.SWITCH, loop.VOLTAGE):
            self.assertEqual(rect.collidelistall(boxes), [boxes.index(rect)])
        return before

    def check_loop(self, volts, ma, flipped=False):
        with (patch.object(loop, "center", wraps=loop.center) as label,
              patch.object(loop, "pulse", wraps=loop.pulse) as flow):
            self.frame()
        positions = {call.args[1]: call.args[2][0] for call in label.call_args_list}
        self.assertIn(volts, positions)
        self.assertIn(ma, positions)
        self.assertEqual(flow.called, ma != "0.00 mA")
        for call in flow.call_args_list:
            self.assertEqual(call.kwargs.get("steady", False), self.g.c.reduced_motion)
        first, second = self.g.sheet_module.pins
        self.assertEqual(positions[first], positions["End 1"])
        self.assertEqual(positions[second], positions["End 2"])
        self.assertEqual(positions[first] > positions[second], flipped)

    def test_orientation_voltage_and_switch_on_both_flag_match_resistors(self):
        for steady in (False, True):
            self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
            for pin, full, half in (("R1", "15.15 mA", "7.58 mA"), ("U1", "5.00 mA", "2.50 mA")):
                with self.subTest(pin=pin, steady=steady):
                    before = self.open_part(34, pin)
                    self.check_loop("5 V", full)
                    self.player.meter_key(pg.K_r)
                    if not steady:
                        self.assertEqual(self.g.c.press_point, loop.FLIP.center)
                    self.check_loop("5 V", full, True)
                    self.player.meter_key(pg.K_KP1)
                    if not steady:
                        self.assertEqual(self.g.c.press_point, loop.VOLTAGE.center)
                    self.check_loop("2.5 V", half, True)
                    self.click(loop.FLIP.center)
                    self.check_loop("2.5 V", half)
                    self.key(pg.K_SPACE)
                    self.check_loop("2.5 V", "0.00 mA")
                    self.click(loop.VOLTAGE.center)
                    self.check_loop("5 V", "0.00 mA")
                    self.click(loop.SWITCH.center)
                    self.check_loop("5 V", full)
                    self.key(pg.K_ESCAPE)
                    self.assertEqual(self.state(), before)

    def test_touch_the_part_supply_and_lever_then_visit_the_current_lab(self):
        before = self.open_part(7, "R1")
        self.click((670, 529))
        self.check_loop("5 V", "15.15 mA", True)
        self.click((145, 529))
        self.check_loop("2.5 V", "7.58 mA", True)
        self.click((230, 529))
        self.check_loop("2.5 V", "0.00 mA", True)
        self.key(pg.K_c)
        self.assertEqual(self.g.mode, "led_lab")
        self.key(pg.K_1)
        self.key(pg.K_ESCAPE)
        self.check_loop("2.5 V", "0.00 mA", True)
        self.key(pg.K_SPACE)
        self.check_loop("2.5 V", "7.58 mA", True)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.state(), before)

    def test_a_memory_row_never_replaces_the_selected_resistor_or_its_settings(self):
        before = self.open_part(50, "U1")
        self.key(pg.K_1)
        self.key(pg.K_r)
        for i in (7, 8, 15):
            self.click((849 + 226 * (i // 8), 225 + 28 * (i % 8)))
            self.assertEqual((self.g.mode, self.g.memory_rows.row), ("memory_rows", i))
            self.click(memory_rows.BACK.center)
            self.assertEqual(self.g.sheet_module.pins, ("U1", "U2"))
            self.check_loop("2.5 V", "7.58 mA", True)
            self.assertEqual(self.state(), before)
