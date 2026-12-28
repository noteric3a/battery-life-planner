"""Real button positions and isolated button signals on the Mini datasheet."""

from unittest.mock import patch

from battery_quest.common.wiring import normalized_wire
from battery_quest.island import button_sheet, island_guide
from battery_quest.island.gate_display import TRACE
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class ButtonPractice(BoardWindowFixture):
    def state(self):
        g = self.g
        return (g.snapshot(), g.bits.copy(), g.start, g.past[:], g.future[:], g.hints, g.drafts.path.read_bytes())

    def open_bank(self, power="PWR"):
        g = self.g
        module = next(m for m in g.level.modules if m.is_button and m.power == power)
        g.datasheet(module)
        self.frame()
        self.top = island_guide.practice_area(g.level).top + 64
        self.cards = button_sheet.cards(self.top, module)
        for rect in self.cards:
            self.assertIn(rect, [r for r, _ in g.c.targets])
            self.assertGreaterEqual(min(rect.size), 150)
            self.assertEqual(rect.collidelistall(self.cards), [self.cards.index(rect)])

    def copy_target(self):
        return next((rect for rect, fn in self.g.c.targets if fn == self.g.copy_buttons), None)

    def check_lanes(self, target):
        self.assertEqual(len(target), len(self.cards))
        for expected, rect in zip(target, self.cards):
            low, high = button_sheet.levels(rect)
            self.assertLess(high.bottom, low.top)
            for bit, box in enumerate((low, high)):
                actual = self.g.c.screen.get_at((box.x + 5, box.y + 5))
                self.assertEqual(actual == pg.Color(TRACE[bit]), bit == expected)

    def test_numbers_point_to_individual_outputs_and_only_the_changed_signal_moves(self):
        self.begin(12, wired=True)
        before = self.state()
        self.open_bank()
        g = self.g
        self.check_lanes((0, 0, 0))
        for i, key in enumerate((pg.K_1, pg.K_KP2, pg.K_3)):
            self.player.meter_key(key)
            self.assertEqual(g.c.press_point, self.cards[i].center)
            self.frame(.04)
            with patch.object(button_sheet, "moving_bit", wraps=button_sheet.moving_bit) as pulse:
                self.frame(.23)
            self.assertEqual(pulse.call_count, 1)
            self.assertEqual(pulse.call_args.args[1][-1], button_sheet.levels(self.cards[i])[1].midleft)
            self.check_lanes([int(j <= i) for j in range(3)])
            self.frame(.35)
        self.key(pg.K_p, repeat=True)
        self.key(pg.K_p, mod=pg.KMOD_CTRL)
        self.assertTrue(g.pin_enabled)
        self.key(pg.K_p)
        self.check_lanes((None, None, None))
        with patch.object(button_sheet, "moving_bit") as pulse:
            self.click(self.cards[1].center)
            self.frame(.22)
            pulse.assert_not_called()
        self.assertEqual((g.pin_setting, g.pin_enabled), (5, False))
        self.check_lanes((None, None, None))
        self.click(button_sheet.power(self.top).center)
        self.check_lanes((1, 0, 1))
        self.click(self.copy_target().center)
        self.check_lanes((0, 0, 0))
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.state(), before)

    def test_b_only_copies_a_displayed_difference_in_buttons_and_power(self):
        self.begin(8, wired=True)
        g = self.g
        self.key(pg.K_1)
        before = self.state()
        self.open_bank()
        self.check_lanes((1, 0))
        self.assertIsNone(self.copy_target())
        key = self.player.meter_key
        key(pg.K_2)
        key(pg.K_b)  # Copy has not been drawn yet.
        self.assertEqual(g.pin_setting, 3)
        self.key(pg.K_p)
        self.check_lanes((None, None))
        copy = self.copy_target()
        key(pg.K_b, mod=pg.KMOD_CTRL)
        key(pg.K_b, repeat=True)
        self.assertEqual((g.pin_setting, g.pin_enabled), (3, False))
        key(pg.K_b)
        self.assertEqual(g.c.press_point, copy.center)
        self.frame()
        self.assertEqual((g.pin_setting, g.pin_enabled), (2, True))
        self.check_lanes((1, 0))
        self.assertIsNone(self.copy_target())
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.state(), before)

    def test_unmounted_bank_and_conflict_have_no_keyboard_copy(self):
        self.begin(8)
        g = self.g
        index = next(i for i, m in enumerate(g.level.modules) if m.is_button)
        self.use(board.body(g, index).center, button=3)
        self.assertIsNone(g.slots[index])
        self.open_bank()
        self.key(pg.K_1)
        self.assertIsNone(self.copy_target())
        self.key(pg.K_b)
        self.check_lanes((1, 0))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertIsNotNone(g.slots[index])
        for pin in ("+", "-"):
            self.use(board.point(g.pins[pin]))
        self.assertTrue(g.circuit.short)
        before = self.state()
        self.open_bank()
        self.key(pg.K_1)
        self.assertIsNone(self.copy_target())
        self.key(pg.K_b)
        self.check_lanes((1, 0))
        self.assertEqual(self.state(), before)

    def test_real_held_button_without_its_separate_feed_stays_undriven(self):
        self.begin(34, wired=True)
        g = self.g
        self.key(pg.K_3)
        self.assertEqual(g.bits["C"], 1)
        g.remove(normalized_wire(g.pins["C+"], g.pins["+"]))
        self.frame()
        before = self.state()
        self.open_bank("C+")
        self.assertIn(g.sheet_module, g.circuit.unpowered_buttons)
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, False))
        self.check_lanes((None,))
        self.key(pg.K_p)
        self.check_lanes((1,))
        self.key(pg.K_3)
        self.check_lanes((1,))
        self.key(pg.K_KP1)
        self.check_lanes((0,))
        with patch.object(button_sheet, "center", wraps=button_sheet.center) as labels:
            self.frame()
        real = [call.args[1] for call in labels.call_args_list if call.args[2][0] > 742]
        self.assertIn("Held", real)
        self.assertEqual(real.count("?"), 2)
        self.assertNotIn("0 V", real)
        self.key(pg.K_b)
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, False))
        self.check_lanes((None,))
        self.assertEqual(self.state(), before)

    def test_grounded_power_pin_reads_zero_but_neither_button_can_drive(self):
        self.begin(8)
        g = self.g
        for pin in ("-", "PWR"):
            self.use(board.point(g.pins[pin]))
        self.assertFalse(g.circuit.short)
        self.assertEqual(g.live.levels["PWR"], 0)
        before = self.state()
        self.open_bank()
        self.check_lanes((None, None))
        with patch.object(button_sheet, "center", wraps=button_sheet.center) as labels:
            self.frame()
        readings = [call.args[1] for call in labels.call_args_list if call.args[2][0] == 1132]
        self.assertEqual(readings, ["0 V", "?", "?"])
        self.assertIn(g.power_note("PWR", "+"), [call.args[1] for call in labels.call_args_list])
        self.key(pg.K_p)
        self.check_lanes((0, 0))
        self.assertEqual(self.state(), before)

    def test_all_sets_are_reachable_in_lesson_with_static_reduced_motion(self):
        self.begin(9)
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        g.teach()
        self.frame()
        before = g.example.bits.copy()
        self.open_bank()
        with patch.object(button_sheet, "moving_bit") as pulse:
            for word in (1, 2, 3, 4, 5, 6, 7, 0):
                self.click(button_sheet.advance(self.top).center)
                self.assertIsNone(self.copy_target())
                self.key(pg.K_b)
                self.check_lanes([(word >> i) & 1 for i in (2, 1, 0)])
                strip = g.c.screen.subsurface(self.cards[0].unionall(self.cards))
                still = pg.image.tobytes(strip, "RGB")
                self.frame(.23)
                self.assertEqual(pg.image.tobytes(strip, "RGB"), still)
            pulse.assert_not_called()
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.example.bits), ("lesson", before))

    def test_return_from_picker_waits_for_the_new_bank_before_power_or_number_keys(self):
        self.begin(50)
        g = self.g
        g.datasheet()
        self.frame()
        self.key(pg.K_F3)
        self.press(dict(g.part_picker.cards())[0].center)
        self.release(dict(g.part_picker.cards())[0].center)
        self.assertTrue(g.sheet_module.is_button)
        before = g.pin_setting, g.pin_enabled
        self.player.meter_key(pg.K_p)
        self.player.meter_key(pg.K_1)
        self.assertEqual((g.pin_setting, g.pin_enabled), before)
        self.frame()
        self.key(pg.K_1)
        self.assertEqual((g.pin_setting, g.pin_enabled), (before[0] ^ 2, before[1]))
