"""Exercise the parcel register at the clock edge and through Signal Yard."""

import json
import unittest
from itertools import product
from unittest.mock import patch

from battery_quest.common.console import RED
from battery_quest.island import signal_deck, workshop, workshop_shift as shift, workshop_yard
from tests.island import test_workshop as journey

pg = journey.pg


class ShiftModel(unittest.TestCase):
    def test_each_delivery_order_can_take_four_ticks_but_never_fewer(self):
        # A Send consumes no bits. Dispatching at the first possible match cannot cost an edge.
        orders = set()
        for stream in product((0, 1), repeat=shift.SHORTEST):
            board = shift.Shift()
            order = []
            for tick, bit in enumerate(stream, 1):
                board.set_input(bit)
                board.tick()
                for ferry, target in enumerate(shift.TARGETS):
                    if board.saved == target and ferry not in order:
                        self.assertEqual(board.ready, ferry)
                        board.select(1 - ferry)
                        board.send()
                        self.assertIn("other ferry", board.advice()[1][0])
                        self.assertEqual(board.saved, target)
                        board.select(ferry)
                        board.send()
                        order.append(ferry)
                        self.assertIsNone(board.ready)
                if tick < shift.SHORTEST:
                    self.assertFalse(board.done)
            if board.done:
                orders.add(tuple(order))
                self.assertIn("shortest", board.advice()[1][0])
                board.tick()
                board.send()
                self.assertEqual((board.ticks, board.finished_in), (5, 4))
        self.assertEqual(orders, {(0, 1), (1, 0)})

    def test_rebuilding_a_departed_ferrys_code_cannot_offer_to_send_it_again(self):
        for ferry, target in enumerate(shift.TARGETS):
            board = shift.Shift()
            board.select(ferry)
            for _ in range(2):
                for bit in reversed(shift.bits(target)):
                    board.set_input(bit)
                    board.tick()
                board.send()
                self.assertEqual(board.sent, {ferry})
                self.assertIsNone(board.ready)
                self.assertIn("sailed", board.advice()[1][0])
            self.assertEqual(board.last_send.result, "already")

    def test_each_stage_copies_the_previous_value_on_the_same_edge(self):
        for before in range(8):
            for serial in (0, 1):
                with self.subTest(before=before, serial=serial):
                    board = shift.Shift()
                    for bit in reversed(shift.bits(before)):
                        board.set_input(bit)
                        board.tick()
                    self.assertEqual(board.saved, before)
                    board.set_input(serial)
                    self.assertEqual(board.saved, before)
                    board.tick()
                    old_high, old_middle, _ = shift.bits(before)
                    self.assertEqual(shift.bits(board.saved), (serial, old_high, old_middle))
                    self.assertEqual(board.last_tick, (serial, before, board.saved))

    def test_mismatch_expires_once_the_saved_word_or_ferry_changes(self):
        board = shift.Shift()
        board.send()
        board.set_input(0)
        board.tick()
        board.select(0)
        self.assertEqual(board.mismatched_bits, 0b101)
        board.select(1)
        board.select(0)
        self.assertEqual(board.mismatched_bits, 0)
        board.send()
        rejected = board.last_send
        for bit in (1, 0, 0, 0):
            board.set_input(bit)
            board.tick()
            self.assertEqual(board.mismatched_bits, 0)
        self.assertEqual(board.saved, 0)
        self.assertIs(board.last_send, rejected)


class ShiftPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        journey.WorkshopJourney.setUpClass()
        cls.addClassCleanup(journey.WorkshopJourney.doClassCleanups)

    def setUp(self):
        self.route = journey.WorkshopJourney()
        self.addCleanup(self.route.doCleanups)
        self.route.setUp()
        self.game = self.route.game
        self.frame, self.click, self.key, self.keys = self.route.frame, self.route.click, self.route.key, self.route.keys

    def test_keyboard_recovers_from_wrong_dispatch_and_can_ship_pier_first(self):
        self.route.arrive()
        y = self.route.yard
        self.key(pg.K_KP4)
        self.keys("1tp")
        board = y.board
        self.assertEqual((board.serial, board.saved, board.last_send), (0, 0, None))
        self.frame()
        self.key(pg.K_KP1)
        self.assertEqual(board.saved, 0)
        self.key(pg.K_t, repeat=True)
        self.key(pg.K_t, mod=pg.KMOD_CTRL)
        self.assertEqual(board.saved, 0)
        self.keys("tp")
        self.assertEqual(board.last_send, (0, 0b100, "mismatch"))
        self.assertEqual((board.saved, board.sent), (0b100, set()))
        self.assertFalse(y.path.exists())
        self.keys("h")
        self.key(pg.K_SPACE)
        self.assertEqual((y.clue, y.revealed), (1, True))
        self.key(pg.K_KP0)
        self.keys("t1tp")
        self.assertEqual((board.saved, board.sent), (0b101, {0}))
        departure = board.last_send
        self.keys("p")
        self.assertIs(board.last_send, departure)
        with patch.object(workshop, "write_progress", return_value=False):
            self.keys("btp")
        self.assertEqual((board.saved, board.sent), (0b110, {0, 1}))
        self.assertTrue(board.done)
        self.assertTrue(y.unsaved)
        self.key(pg.K_KP_ENTER)
        self.assertIs(y.board, board)
        self.frame()
        sent = board.last_send
        self.key(pg.K_s)
        self.assertFalse(y.unsaved)
        self.assertIs(board.last_send, sent)
        self.key(pg.K_KP_ENTER)
        self.assertIsInstance(y.board, workshop.Tower)
        self.frame()
        self.key(pg.K_ESCAPE)
        self.assertEqual(y.page, "yard")
        self.assertEqual(workshop.read_badges(y.path), {workshop.STATIONS[3].key})

    def test_pointer_ships_reef_first_and_preserves_an_older_three_badge_save(self):
        g = self.game
        g.c.reduced_motion = self.route.r.app.settings["reduced_motion"] = True
        path = g.path.with_name("fpga-workshop.json")
        old = {s.key for s in workshop.STATIONS[:3]} | {"another.badge"}
        legacy = json.dumps({"version": 1, "badges": sorted(old)}).encode()
        path.write_bytes(legacy)
        self.key(pg.K_f)
        self.frame()
        self.click(signal_deck.WORKSHOP.center)
        self.frame()
        y = g.deck.workshop
        self.assertEqual(y.focus, 3)
        self.assertEqual(path.read_bytes(), legacy)
        self.click(workshop_yard.HOUSES[3].center)
        self.frame()
        board = y.board
        self.click(shift.FERRIES[1].center)
        self.click(shift.INPUTS[1].center)
        self.click(shift.TICK.center)
        self.click(shift.TICK.center)
        self.click(shift.SEND.center)
        self.assertEqual((board.saved, board.sent), (0b110, {1}))
        self.click(shift.SEND.center)
        self.assertEqual(board.last_send.result, "sent")
        self.frame()
        self.click(shift.SEND.center)
        self.assertEqual(board.last_send.result, "already")
        self.assertEqual(path.read_bytes(), legacy)
        self.key(pg.K_ESCAPE)
        self.frame()
        self.click(workshop_yard.STOPS[3].center)
        self.frame()
        self.assertIs(y.board, board)
        self.click(shift.FERRIES[0].center)
        self.click(shift.INPUTS[0].center)
        self.click(shift.TICK.center)
        self.click(shift.INPUTS[1].center)
        self.click(shift.TICK.center)
        self.click(shift.SEND.center)
        self.assertEqual((board.saved, board.sent), (0b101, {0, 1}))
        self.assertEqual(workshop.read_badges(path), old | {workshop.STATIONS[3].key})
        self.key(pg.K_r)
        self.frame()
        self.assertEqual((y.board.saved, y.board.serial, y.board.sent), (0, 0, set()))
        self.assertEqual(workshop.read_badges(path), old | {workshop.STATIONS[3].key})

    def test_clock_motion_shows_in_flight_parcels_or_the_settled_equivalent(self):
        self.route.arrive()
        y = self.route.yard
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.game.c.reduced_motion = self.route.r.app.settings["reduced_motion"] = steady
                if y.page == "yard":
                    self.key(pg.K_4)
                else:
                    self.key(pg.K_r)
                self.frame(.7)
                self.keys("1t")
                self.frame(.15)
                pos = pg.Rect(100, 293, 709, 67)
                pixels = lambda: pg.image.tobytes(self.game.c.screen.subsurface(pos), "RGB")
                during = pixels()
                self.frame(.6)
                self.assertEqual(y.board.saved, 0b100)
                self.assertEqual(during == pixels(), steady)
                self.keys("0t1tp")
                self.frame(.14)
                lane = pg.Rect(875, 446, 277, 26)
                sailing = pg.image.tobytes(self.game.c.screen.subsurface(lane), "RGB")
                self.frame(.65)
                self.assertEqual(y.board.sent, {0})
                self.assertEqual(sailing == pg.image.tobytes(self.game.c.screen.subsurface(lane), "RGB"), steady)

    def test_a_quick_second_click_on_the_fourth_sign_does_not_advance_the_ferry(self):
        self.route.arrive()
        overlap = workshop_yard.STOPS[3].clip(shift.TICK)
        self.assertTrue(overlap)
        self.click(overlap.center)
        self.frame(.027)
        self.click(overlap.center)
        self.assertIsNone(self.route.yard.board.last_tick)
        self.assertIsNone(self.route.yard.board.last_send)
        self.frame(.55)
        self.click(shift.SEND.center)
        self.assertEqual(self.route.yard.board.last_send, (0, 0b000, "mismatch"))

    def test_d_changes_leave_the_same_saved_bits_marked_without_repeating_the_shake(self):
        self.route.arrive()
        self.key(pg.K_4)
        self.frame(.55)
        y = self.route.yard
        screen = self.game.c.screen
        dock = pg.Rect(864, 442, 300, 39)
        for steady in (False, True):
            self.game.c.reduced_motion = self.route.r.app.settings["reduced_motion"] = steady
            self.key(pg.K_r)
            self.frame()
            board = y.board
            self.key(pg.K_p)
            self.frame(.06)
            self.assertEqual(board.mismatched_bits, 0b101)
            self.key(pg.K_1)
            self.frame(.06)
            self.assertEqual((board.serial, board.saved, board.mismatched_bits), (1, 0, 0b101))
            self.assertEqual(board.advice()[0], "think")
            self.assertIn("marked Saved bits", board.advice()[1][0])
            still = pg.image.tobytes(screen.subsurface(dock), "RGB")
            self.frame(.08)
            self.assertEqual(pg.image.tobytes(screen.subsurface(dock), "RGB"), still)

            def marked():
                deck = tuple(screen.get_at((shift.SCENE.x + x * 3, 377)) == pg.Color(RED)
                             for x in shift.BERTHS[1:4])
                manifest = tuple(screen.get_at((1019 + 44 * i, 363)) == pg.Color(RED) for i in range(3))
                return deck, manifest

            self.assertEqual(marked(), ((True, False, True),) * 2)
            self.key(pg.K_t)
            self.frame(.08)
            self.assertEqual((board.saved, board.mismatched_bits), (0b100, 0))
            self.assertEqual(marked(), ((False, False, False),) * 2)
            self.key(pg.K_p)
            self.frame(.06)
            self.assertEqual(marked(), ((False, False, True),) * 2)
            self.assertFalse(y.path.exists())
