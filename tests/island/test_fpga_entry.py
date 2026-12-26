"""Open FPGA practice from both shipped entry points and return to the same work."""

import unittest
from unittest.mock import patch

from battery_quest.island import clock_lab
from battery_quest.island.campaign import FPGA_MAP
from tests.island import test_campaign as play

pg = play.pg


class FPGAEntry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.app, self.game = self.player.app, self.player.g
        self.app.attach_window()

    def key(self, key, *, mod=0, repeat=False):
        self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=mod, repeat=repeat))
        self.app.event(pg.event.Event(pg.KEYUP, key=key, mod=mod))

    def click(self, pos):
        for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(event, pos=pos, button=1))

    def frame(self, elapsed=.03):
        self.app.advance(elapsed)
        self.app.present(elapsed)

    def map_state(self):
        g = self.game
        return g.world, g.focus, g.map_view.offset, g.best.copy(), g.drafts.boards.copy()

    def test_map_practice_stays_independent_and_returns_to_the_current_marker(self):
        g = self.game
        self.frame(.45)
        self.assertEqual((g.mode, g.focus), ("map", 0))
        self.assertIsNone(g.number)
        world, guide = g.active_world, g.guide
        self.assertTrue(any(rect == FPGA_MAP and action == g.open_deck for rect, action in g.c.targets))
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=-2, precise_y=-2))
        self.frame(.45)
        before = self.map_state()
        deck = None

        for steady in (False, True):
            with self.subTest(steady=steady):
                self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                if steady:
                    self.key(pg.K_f)
                else:
                    self.click(FPGA_MAP.center)
                self.assertEqual((g.mode, g.drawn_mode), ("fpga", "map"))
                self.assertEqual((g.active_world, g.guide), (world, guide))
                if deck is None:
                    deck = g.deck
                else:
                    self.assertIs(g.deck, deck)
                inputs = g.deck.board.inputs
                switch = pg.K_b if steady else pg.K_a
                with patch.object(g.deck, "key", wraps=g.deck.key) as deck_key:
                    self.key(switch)
                    self.key(pg.K_ESCAPE)
                    deck_key.assert_not_called()
                    self.frame()
                    self.assertEqual(self.app.transition.scene, ("fpga",))
                    if steady:
                        self.assertIsNone(self.app.transition.outgoing)
                    else:
                        self.assertEqual(self.app.transition.outgoing.get_alpha(), 64)
                    self.key(switch, mod=pg.KMOD_CTRL)
                    self.key(switch, repeat=True)
                    deck_key.assert_not_called()
                    self.assertEqual(g.deck.board.inputs, inputs)
                    self.key(switch)
                    deck_key.assert_called_once_with(g, switch)
                    self.assertEqual(g.deck.board.inputs, 3 if steady else 2)
                back = next(rect for rect, action in g.c.targets if action == g.back)
                self.click(back.center)
                self.assertEqual((g.mode, g.drawn_mode), ("map", "fpga"))
                self.key(pg.K_RETURN)
                self.key(pg.K_ESCAPE)
                self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=-2, precise_y=-2))
                self.assertIsNone(g.entry)
                self.assertEqual(self.app.view, "island")
                self.assertEqual(self.map_state(), before)
                self.frame()
                self.assertEqual(self.app.transition.scene, ("map",))
                self.assertIsNotNone(g.deck)
        self.key(pg.K_RETURN)
        self.assertIsNotNone(g.entry)

    def test_clock_lab_keeps_chip_and_circuit_state_through_fpga_practice(self):
        g = self.game
        g.begin(40)
        self.frame()
        self.key(pg.K_F2)
        self.frame(.45)
        self.player.place_wires(40, alternate=True)
        self.player.click((837, 35))
        self.frame()
        self.assertEqual(g.mode, "sheet")
        self.key(pg.K_c)
        self.frame()
        self.assertEqual(g.mode, "clock_lab")
        self.click(clock_lab.TABS[2].center)
        self.frame()
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.frame()
        lab, chip = g.clock_lab, g.clock_lab.chip
        before = g.snapshot(), g.bits.copy(), g.stage, g.hints, g.past.copy(), g.drafts.path.read_bytes()
        history = chip.history.copy()
        world, guide = g.active_world, g.guide
        self.assertTrue(history)
        self.assertTrue(any(rect == clock_lab.FPGA and action == g.open_deck for rect, action in g.c.targets))

        self.key(pg.K_f)
        self.key(pg.K_t)
        self.assertEqual((g.mode, g.drawn_mode), ("fpga", "clock_lab"))
        self.assertEqual((g.active_world, g.guide), (world, guide))
        self.frame()
        self.assertIsNotNone(self.app.transition.area)
        self.assertEqual(self.app.transition.outgoing.get_alpha(), 64)
        self.key(pg.K_2)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.drawn_mode), ("clock_lab", "fpga"))
        self.key(pg.K_t)
        self.click(clock_lab.TICK.center)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "clock_lab")
        self.assertIs(g.clock_lab, lab)
        self.assertIs(lab.chip, chip)
        self.assertEqual((lab.index, chip.inputs, chip.history), (2, 2, history))
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints, g.past, g.drafts.path.read_bytes()), before)

        self.frame()
        self.key(pg.K_t)
        self.assertEqual(len(chip.history), len(history) + 1)
        self.click(clock_lab.FPGA.center)
        self.frame()
        self.assertEqual(g.mode, "fpga")
        self.key(pg.K_ESCAPE)
        self.frame()
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "sheet")

    def test_map_modal_and_modified_shortcuts_cannot_open_fpga_practice(self):
        g = self.game
        self.frame()
        self.key(pg.K_f, mod=pg.KMOD_CTRL)
        self.key(pg.K_f, repeat=True)
        self.assertIsNone(g.deck)
        self.key(pg.K_RETURN)
        self.assertIsNotNone(g.entry)
        self.frame()
        self.key(pg.K_f)
        self.click(FPGA_MAP.center)
        self.assertIsNone(g.deck)
        self.assertEqual(g.mode, "map")

    def test_star_book_and_ferry_keep_ownership_of_map_actions(self):
        g = self.game
        self.app.settings["entry_animation"] = True
        self.frame()
        self.key(pg.K_s)
        self.frame()
        book = g.star_book
        self.assertIsNotNone(book)
        self.key(pg.K_f)
        self.click(FPGA_MAP.center)
        self.assertIs(g.star_book, book)
        self.assertIsNone(g.deck)
        self.key(pg.K_ESCAPE)
        self.frame(.45)
        self.click((804, 34))  # Meter Bay's world tab on the story map.
        voyage = g.travel
        self.assertIsNotNone(voyage)
        self.frame()
        self.key(pg.K_f)
        self.click(FPGA_MAP.center)
        self.assertIs(g.travel, voyage)
        self.assertIsNone(g.deck)
        self.key(pg.K_ESCAPE)
        self.frame(.45)
        self.assertEqual((g.mode, g.world), ("map", 3))
        self.assertFalse(any(rect == FPGA_MAP for rect, _ in g.c.targets))
        self.key(pg.K_f)
        self.assertIsNone(g.deck)
