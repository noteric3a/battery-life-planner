"""Keep the practice loop readable and independent of the selected truth-table row."""

from unittest.mock import patch

from battery_quest.island import island_polarity as led, memory_rows
from battery_quest.island.island_labs import ALL_LEVELS
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class LedSheet(BoardWindowFixture):
    def state(self):
        g = self.g
        return (g.snapshot(), g.start, g.bits.copy(), g.past[:], g.future[:], g.hints,
                g.drafts.path.read_bytes())

    def open_lamp(self, number):
        self.begin(number)
        g = self.g
        self.use(board.point(g.pins["+"]))
        self.assertEqual(g.start, g.pins["+"])
        before = self.state()
        g.datasheet(next(m for m in reversed(g.level.modules) if m.led))
        self.frame()
        return before

    def check_reading(self, expected, steady):
        with (patch.object(led, "center", wraps=led.center) as label,
              patch.object(led, "pulse", wraps=led.pulse) as pulse,
              patch.object(led, "practice_pin", wraps=led.practice_pin) as pins):
            self.frame()
        self.assertIn(expected, [call.args[1] for call in label.call_args_list])
        self.assertEqual([call.args[2] for call in pins.call_args_list], list(self.g.sheet_module.pins))
        closed = expected != "0.0 mA"
        self.assertEqual(pulse.called, closed)
        for call in pulse.call_args_list:
            self.assertEqual(call.kwargs.get("steady", False), steady)
        for call in pins.call_args_list:
            self.assertEqual(call.args[4] is not None, closed and not steady)

    def test_controls_follow_the_visible_buttons_and_keep_a_real_lead_in_hand(self):
        for steady in (False, True):
            self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
            before = self.open_lamp(7)
            self.check_reading("9.4 mA", steady)
            self.player.meter_key(pg.K_r)
            if not steady:
                self.assertEqual(self.g.c.press_point, led.MOVE_RESISTOR.center)
            self.check_reading("9.4 mA", steady)
            self.assertFalse(self.g.pin_enabled)
            self.player.meter_key(pg.K_SPACE)
            if not steady:
                self.assertEqual(self.g.c.press_point, led.SWITCH.center)
            self.check_reading("0.0 mA", steady)
            self.click(led.MOVE_RESISTOR.center)
            self.assertTrue(self.g.pin_enabled)
            self.check_reading("0.0 mA", steady)
            self.click(led.SWITCH.center)
            self.check_reading("9.4 mA", steady)
            self.key(pg.K_ESCAPE)
            self.assertEqual(self.state(), before)

    def test_each_half_of_a_long_table_opens_the_actual_row_and_preserves_an_open_loop(self):
        before = self.open_lamp(50)
        self.key(pg.K_SPACE)
        self.key(pg.K_r)
        for index in (0, 7, 8, 15):
            x = 742 + 226 * (index // 8)
            row = pg.Rect(x, 211 + 28 * (index % 8), 214, 28)
            self.assertIn(row, [rect for rect, _ in self.g.c.targets])
            self.click(row.center)
            self.assertEqual((self.g.mode, self.g.memory_rows.row), ("memory_rows", index))
            self.click(memory_rows.BACK.center)
            self.assertEqual((self.g.mode, self.g.pin_setting, self.g.pin_enabled), ("sheet", 1, False))
            self.assertEqual(self.state(), before)

    def test_every_lamp_leaves_the_parts_rows_and_controls_accessible(self):
        g = self.g
        for n, level in enumerate(ALL_LEVELS):
            if not level.table:
                continue
            g.begin(n)
            for lamp in (m for m in level.modules if m.led):
                with self.subTest(number=n, lamp=lamp.pins):
                    g.datasheet(lamp)
                    self.frame()
                    boxes = [r for r, _ in g.c.targets]
                    for rect in (led.MOVE_RESISTOR, led.SWITCH):
                        self.assertIn(rect, boxes)
                        self.assertEqual(rect.collidelistall(boxes), [boxes.index(rect)])
                    for rect, action in g.c.targets:
                        if getattr(action, "func", None) in (g.open_memory_row, led.flip_pin):
                            self.assertEqual(rect.collidelistall(boxes), [boxes.index(rect)])
                    self.key(pg.K_ESCAPE)
