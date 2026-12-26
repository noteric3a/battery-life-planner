"""Read the selected case on the first memory boards, including a missing lamp."""

from unittest.mock import patch

from battery_quest.island import island_table as table
from tests.island.test_board_workspace import BoardWindowFixture, pg


class PicturedCases(BoardWindowFixture):
    def open(self, number):
        self.begin(number, wired=True)
        self.key(pg.K_F4)
        self.use(table.TABLE_BUTTON.center)
        self.assertEqual(self.g.mode, "table")

    def card(self):
        with patch.object(table, "center", wraps=table.center) as draw:
            self.frame()
        return [str(args[1]) for args, _ in draw.call_args_list if table.CASE_PANEL.collidepoint(args[2])]

    def test_preview_holds_switch_and_lamp_apart_without_changing_the_board(self):
        self.open(40)
        g = self.g
        before = g.snapshot(), g.bits.copy(), g.hints, g.stage
        self.key(pg.K_DOWN)
        self.assertEqual(g.test_focus, 1)
        labels = self.card()
        self.assertEqual(labels[:6], ["Case 2", "Preview only", "A", "Off", "L", "On"])
        self.assertIn("Your next bit", labels)
        self.assertEqual((g.snapshot(), g.bits, g.hints, g.stage), before)
        self.key(pg.K_SPACE)
        self.assertTrue(g.testing)
        self.assertEqual(self.card(), [])
        self.frame(4)
        self.assertIn("Live row", self.card())

    def test_no_switch_or_two_switches_and_paired_lamps_use_row_order(self):
        for number, names in ((41, ["L"]), (42, ["A", "B", "L"]),
                              (45, ["A", "L1", "L0"]), (49, ["L1", "L0"])):
            with self.subTest(number=number):
                self.open(number)
                self.key(pg.K_UP)
                labels = self.card()
                self.assertEqual(labels[2:2 + 2 * len(names):2], names)
                self.assertIn("Preview only", labels)
                self.key(pg.K_ESCAPE)

    def test_open_lamp_is_unknown_even_when_the_goal_is_off(self):
        self.begin(40, wired=True)
        g = self.g
        g.remove(next(wire for wire in g.wires if g.pins["L"] in wire))
        self.frame()
        self.key(pg.K_F4)
        self.use(table.TABLE_BUTTON.center)
        labels = self.card()
        self.assertEqual(labels[4:6], ["L", "?"])
        self.assertIn("Unknown signal", labels)

    def test_missing_data_names_the_next_input_and_keeps_stored_values_visible(self):
        for number, pin, held in ((40, "D0", "Q0 stays at 0"), (50, "D1", "Q1 Q0 stay at 00")):
            with self.subTest(number=number):
                self.begin(number, wired=True)
                g = self.g
                g.remove(next(w for w in g.wires if g.pins[pin] in w))
                self.frame()
                self.key(pg.K_F4)
                self.use(table.TABLE_BUTTON.center)
                with patch.object(table, "wrap", wraps=table.wrap) as footer, \
                        patch.object(g.c, "text", wraps=g.c.text) as words:
                    self.frame()
                self.assertIn(f"No signal at {pin}. Tick waits. {held}.",
                              [call.args[0] for call in words.call_args_list])
                self.assertIn(f"{pin} is the next input", footer.call_args.args[1])
                self.assertIsNone(g.next_memory)
                self.key(pg.K_ESCAPE)
