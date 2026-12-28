from types import SimpleNamespace
from unittest.mock import patch

from battery_quest.island.parcel_sorter import BACK, LOAD, ROUTE, SEND, SPLIT_CHANNEL
from tests.island.test_board_workspace import BoardWindowFixture, pg


class ParcelSorterChecks(BoardWindowFixture):
    def open_sorter(self):
        self.begin(SPLIT_CHANNEL, wired=True)
        g = self.g
        for pattern, _ in g.trials:
            for i, pin in enumerate(g.bits):
                if g.bits[pin] != int(pattern[i]):
                    self.key(pg.K_1 + i)
            g.resolve_check()
        self.assertTrue(g.ready)
        g.resolve_check()
        self.frame(4)
        self.assertEqual(g.mode, "win")
        self.key(pg.K_DOWN)
        self.key(pg.K_RETURN)
        self.assertEqual(g.mode, "parcel_sorter")
        return g.parcel_sorter

    def test_empty_wrong_and_correct_sends_leave_the_finished_board_intact(self):
        sorter = self.open_sorter()
        g = self.g
        original = g.snapshot(), g.bits.copy(), g.path.read_bytes(), g.drafts.path.read_bytes()
        self.assertEqual(sorter.signals, ("0", "0"))
        self.key(pg.K_RETURN)
        self.assertIn("Load", sorter.message)
        self.click(LOAD.center)
        self.click(SEND.center)
        self.assertEqual(sorter.sorted, 0)
        self.assertNotEqual(sorter.receipt[0], sorter.receipt[1])
        self.assertTrue(sorter.loaded)
        self.click(ROUTE.center)
        self.key(pg.K_RETURN)
        self.assertEqual(sorter.sorted, 1)
        self.assertFalse(sorter.loaded)
        self.key(pg.K_2)
        self.key(pg.K_1)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_KP_ENTER, mod=0))
        self.press(SEND.center)
        self.release(SEND.center)
        self.press(LOAD.center)
        self.release(LOAD.center)
        self.assertTrue(sorter.complete)
        self.assertFalse(sorter.loaded)
        self.frame()
        self.key(pg.K_RETURN)
        self.assertEqual(sorter.sorted, 0)
        self.click(BACK.center)
        self.assertEqual(g.mode, "win")
        self.assertEqual(original, (g.snapshot(), g.bits, g.path.read_bytes(), g.drafts.path.read_bytes()))

    def test_a_send_uses_the_actual_output_instead_of_assuming_the_selected_bay(self):
        sorter = self.open_sorter()
        self.key(pg.K_2)
        self.key(pg.K_1)
        self.assertEqual(sorter.route, sorter.order[0])
        for row, message in ((None, "no signal"), ("!0", "Unsafe"), ("11", "Both"), ("00", "Neither")):
            reading = SimpleNamespace(actual=row) if row is not None else None
            with self.subTest(row=row), patch.object(self.g, "row_for", return_value=reading):
                self.key(pg.K_RETURN)
                self.assertIn(message, sorter.message)
                self.assertEqual(sorter.sorted, 0)
                self.assertIsNone(sorter.receipt)
        self.key(pg.K_RETURN)
        self.assertEqual(sorter.sorted, 1)
