"""Keep nearby repeats with the FPGA page that received the first click."""

import unittest

from battery_quest.island import signal_deck, workshop, workshop_counter, workshop_yard
from tests.island import test_fpga_entry as entry


pg = entry.pg


class FPGARepeatChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entry.FPGAEntry.setUpClass()
        cls.addClassCleanup(entry.FPGAEntry.doClassCleanups)

    def setUp(self):
        self.fixture = entry.FPGAEntry()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.key, self.frame = self.fixture.key, self.fixture.frame
        self.frame(.45)
        self.key(pg.K_f)
        self.frame(.45)
        self.deck = self.fixture.game.deck

    def click(self, pos, clicks=None):
        fields = {"pos": pos, "button": 1}
        if clicks is not None:
            fields["clicks"] = clicks
        for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.fixture.app.event(pg.event.Event(event, **fields))

    def test_workshop_repeat_cannot_visit_or_lose_guard_to_an_unpainted_click(self):
        x, y = signal_deck.WORKSHOP.center
        self.assertEqual(signal_deck.WORKSHOP, workshop.GO)
        self.click((x, y), 1)
        yard = self.deck.workshop
        self.click((500, 95), 1)
        self.frame(.08)
        self.click((x + 8, y), 2)
        self.assertEqual(yard.page, "yard")
        self.assertEqual(yard.boards, {})

        # Visit now refers to a different station, though the button is in the same place.
        self.key(pg.K_RIGHT)
        self.assertEqual(yard.focus, 1)
        self.click((x, y), 1)
        self.assertIsInstance(yard.board, workshop.Counter)

    def test_station_sign_repeat_without_click_count_cannot_load_retained_draft(self):
        self.click(signal_deck.WORKSHOP.center, 1)
        self.frame()
        self.key(pg.K_2)
        self.frame()
        board = self.deck.workshop.board
        self.key(pg.K_2)
        self.assertTrue(board.dirty)
        self.key(pg.K_ESCAPE)
        self.frame()

        overlapping = workshop_yard.STOPS[1].clip(workshop_counter.LOAD)
        self.assertTrue(overlapping)
        x, y = overlapping.center
        self.click((x, y))
        self.frame(.08)
        self.click((x + 8, y))
        self.assertTrue(board.dirty)
        self.assertEqual(board.active, (0, 0, 0, 0))

        self.click((x - 8, y), 1)
        self.assertFalse(board.dirty)
        self.assertEqual(board.active, (1, 0, 0, 0))

    def test_station_back_repeat_keeps_yard_and_expires_promptly(self):
        self.click(signal_deck.WORKSHOP.center, 1)
        self.frame()
        self.key(pg.K_1)
        self.frame()
        yard = self.deck.workshop
        board = yard.board
        x, y = signal_deck.BACK.center
        self.click((x, y), 1)
        self.frame(.08)
        self.click((x + 8, y), 2)
        self.assertEqual(yard.page, "yard")
        self.assertIs(yard.boards[workshop.STATIONS[0].key], board)

        self.frame(.26)
        self.click((x, y))
        self.assertIsNone(yard.page)


if __name__ == "__main__":
    unittest.main()
