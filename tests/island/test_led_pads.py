"""Printed polarity is fixed. Only the actual circuit may animate current."""

from unittest.mock import patch

from battery_quest.common.console import WHITE
from battery_quest.island.island_labs import ALL_LEVELS
from tests.island.test_board_workspace import BoardWindowFixture, board, pg
from tests.island.test_island import build


class LampPads(BoardWindowFixture):
    def test_signed_contacts_leave_room_for_each_terminal_name(self):
        for level in ALL_LEVELS:
            for m in level.modules:
                if not m.led:
                    continue
                for i, pin in enumerate(m.pins):
                    with self.subTest(pin=pin):
                        face = board.led_pad(pin, i == 0, board.FOAM)
                        self.assertEqual(face.get_size(), (25, 25))
                        self.assertEqual(face.get_at((7, 6)), pg.Color(WHITE))
                        self.assertEqual(face.get_at((12, 3)) == pg.Color(WHITE), i == 0)
                        label = board.pin_text(pin).get_bounding_rect()
                        label.center = (12, 17)
                        self.assertTrue(pg.Rect(1, 11, 23, 13).contains(label))

    def test_only_led_pins_get_badges_and_clicks_still_start_wires(self):
        for n in (4, 44):
            self.begin(n, wired=True)
            g = self.g
            expected = {pin: i == 0 for m in g.level.modules if m.led for i, pin in enumerate(m.pins)}
            with patch.object(board, "draw_led_pad", wraps=board.draw_led_pad) as draw:
                self.frame()
            self.assertEqual({call.args[2]: call.args[3] for call in draw.call_args_list}, expected)
            before = g.snapshot(), g.bits.copy(), g.past[:], g.stage
            for pin in expected:
                x, y = board.point(g.pins[pin])
                for dx, dy in ((0, -6), (-10, -8), (10, 8)):
                    self.use((x + dx, y + dy))
                    self.assertEqual(g.start, g.pins[pin])
                    self.key(pg.K_ESCAPE)
                self.assertIsNone(board.mounted_contact(g, (x + 12, y + 12)))
            self.assertEqual(before, (g.snapshot(), g.bits.copy(), g.past[:], g.stage))

    def hover(self, g):
        i = next(i for i, m in enumerate(g.level.modules) if m.led)
        self.move(self.ui.project(board.body(g, i).center))
        self.frame()

    def incoming_trace(self):
        # Read only the incoming trace in Wide view, outside the animated fixture.
        return pg.image.tobytes(self.g.c.screen.subsurface((280, 702, 90, 16)), "RGB")

    def test_current_on_both_resistor_orders_but_no_false_flow_on_faults(self):
        self.begin(1)
        g = self.g
        for plan, alternate, caption in (
            ("+ R1, R2 A, K -", False, "Current flowing"),
            ("+ A, K R1, R2 -", True, "Current flowing"),
            ("+ K, A R1, R2 -", False, "Reversed"),
            ("+ K, A R1", True, "Off"),
            ("+ A, K -", True, "Use a resistor"),
            ("+ -", False, "Short"),
        ):
            with self.subTest(plan=plan):
                g.wires = dict.fromkeys(build(g.pins, plan, alternate), "Auto")
                g.update()
                before = g.snapshot(), g.hints, g.best.copy(), g.drafts.path.read_bytes()
                with patch.object(g.c, "text", wraps=g.c.text) as text:
                    self.hover(g)
                self.assertIn(caption, [call.args[0] for call in text.call_args_list])
                for still in (False, True):
                    self.app.settings["reduced_motion"] = g.c.reduced_motion = still
                    self.frame(1)
                    first = self.incoming_trace()
                    self.frame(.2)
                    self.assertEqual(first != self.incoming_trace(), not still and caption == "Current flowing")
                self.assertEqual(before, (g.snapshot(), g.hints, g.best.copy(), g.drafts.path.read_bytes()))

    def test_unknown_logic_lamp_and_active_tools(self):
        self.begin(26)
        g = self.g
        with patch.object(g.c, "text", wraps=g.c.text) as text:
            self.hover(g)
        self.assertIn("Signal ?", [call.args[0] for call in text.call_args_list])
        pin = next(m.pins[0] for m in g.level.modules if m.led)
        with patch.object(board, "draw_led_direction", wraps=board.draw_led_direction) as draw:
            self.use(board.point(g.pins[pin]))
            self.hover(g)
            self.assertEqual(g.start, g.pins[pin])
            draw.assert_not_called()

    def test_sandbox_distinguishes_low_from_floating_and_keeps_probe_prompt(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        g.replace_board("NOT with enable")
        self.frame()
        if g.tips is not None:
            self.key(pg.K_m)
        for bit, expected in ((None, "Current flowing"), (0, "Off"), (1, "Signal ?")):
            if bit is not None:
                self.use(g.input_rect(bit).center)
            with patch.object(g.c, "text", wraps=g.c.text) as text:
                self.hover(g)
            self.assertIn(expected, [call.args[0] for call in text.call_args_list])
        with patch.object(board, "draw_led_direction", wraps=board.draw_led_direction) as draw:
            self.key(pg.K_m)
            draw.reset_mock()
            self.hover(g)
            self.assertEqual(g.tips, [])
            x, y = board.point(g.pins["A1"])
            self.use((x - 10, y - 8))
            self.assertEqual(g.tips, [g.pins["A1"]])
            draw.assert_not_called()
