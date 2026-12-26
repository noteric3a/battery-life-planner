"""Follow real Testbench button taps without animating a hypothetical row."""

import unittest
from unittest.mock import patch

from battery_quest.island import island_table as table
from tests.island import test_table_keys as play

pg = play.pg


class TestbenchTaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.TestbenchKeys.setUpClass()
        cls.addClassCleanup(play.TestbenchKeys.doClassCleanups)

    def setUp(self):
        self.player = play.TestbenchKeys()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.g = self.player.g
        self.key, self.click = self.player.key, self.player.click
        top, _, self.rows = table.table_layout(16)
        self.cap = table.live_switch_rect(table.TABLE_INPUT_X, top + 18, 0)

    def open_table(self, **options):
        self.player.build_board(**options)
        self.click(play.BENCH)
        self.player.paint(.42)
        self.assertEqual(self.g.mode, "table")

    def pixels(self, area):
        return pg.image.tobytes(self.g.c.screen.subsurface(area), "RGB")

    def first_and_settled(self, index):
        def draw(delay):
            self.player.paint(delay)
            return self.pixels(self.cap), self.pixels(self.rows[index]), self.pixels(table.CASE_PANEL)

        return draw(.032), draw(.24)

    def test_cap_and_only_real_row_react_while_a_different_row_stays_previewed(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.open_table(steady=steady)
                self.key(pg.K_DOWN)
                self.player.paint()
                preview = self.pixels(table.CASE_PANEL)
                self.key(pg.K_KP1)
                self.assertEqual((self.g.live.inputs, self.g.test_focus), ("1000", 1))
                first, settled = self.first_and_settled(8)
                self.assertEqual(first[0] == settled[0], steady)
                self.assertEqual(first[1] == settled[1], steady)
                self.assertEqual(first[2], preview)
                self.assertEqual(settled[2], preview)

    def test_batched_keys_and_mouse_flash_the_final_values_without_swallowing_inputs(self):
        self.open_table()
        self.key(pg.K_1)
        self.key(pg.K_KP2)
        self.key(pg.K_1)
        self.assertEqual(self.g.live.inputs, "0100")
        with patch.object(table, "pulse_live_bit", wraps=table.pulse_live_bit) as pulses:
            self.player.paint(.032)
        self.assertEqual([(args[1], args[3]) for args, _ in pulses.call_args_list],
                         [(self.rows[4], "0"), (self.rows[4], "1")])
        self.click(self.cap.center)
        self.assertEqual(self.g.live.inputs, "1100")
        first, settled = self.first_and_settled(12)
        self.assertNotEqual(first[:2], settled[:2])
        original = self.g.bits.copy()
        self.key(pg.K_SPACE)
        self.key(pg.K_1)
        with patch.object(table, "pulse_live_bit", wraps=table.pulse_live_bit) as pulses:
            self.player.paint(.032)
        pulses.assert_not_called()
        self.assertEqual(self.g.bits, original)

    def test_unpowered_mouse_press_has_a_cap_but_never_a_signal_flash(self):
        self.open_table(unpowered=True)
        self.key(pg.K_1)
        self.assertFalse(self.g.bits["A"])
        self.click(self.cap.center)
        self.assertTrue(self.g.bits["A"])
        first, settled = self.first_and_settled(8)
        self.assertNotEqual(first[0], settled[0])
        self.assertEqual(first[1], settled[1])
        self.assertNotIn("A", self.g.live.levels)

    def test_old_taps_do_not_replay_on_reentry_or_after_an_interrupted_sweep(self):
        self.open_table()
        board_presses = self.g.motion.input_presses.copy()
        self.key(pg.K_1)
        self.player.paint(0)
        self.assertIsNotNone(table.table_switch_age(self.g, "A"))
        self.assertEqual(self.g.motion.input_presses, board_presses)  # Includes the Nano forecast's animation source.
        start = self.g.time
        self.key(pg.K_ESCAPE)
        self.player.paint(0)
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.player.app.event(pg.event.Event(kind, pos=play.BENCH, button=1))
        self.player.paint(0)
        self.assertEqual(self.g.time, start)
        self.assertEqual(self.g.live.inputs, "1000")
        self.assertIsNone(table.table_switch_age(self.g, "A"))

        self.key(pg.K_1)
        self.key(pg.K_SPACE)
        self.key(pg.K_SPACE)
        self.player.paint(0)
        self.assertEqual(self.g.time, start)
        self.assertFalse(self.g.testing)
        self.assertEqual(self.g.live.inputs, "0000")
        self.assertIsNone(table.table_switch_age(self.g, "A"))
