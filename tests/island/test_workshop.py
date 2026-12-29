"""Exercise Signal Yard through visible buttons, shared shortcuts and actual saves."""

import json
import unittest
from unittest.mock import patch

from battery_quest.common.console import font
from battery_quest.island import deck_guide, signal_deck, workshop, workshop_digit, workshop_swap, workshop_yard
from tests.island import test_fpga_entry as entry

pg = entry.pg


class WorkshopJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entry.FPGAEntry.setUpClass()
        cls.addClassCleanup(entry.FPGAEntry.doClassCleanups)

    def setUp(self):
        self.r = entry.FPGAEntry()
        self.addCleanup(self.r.doCleanups)
        self.r.setUp()
        self.game = self.r.game
        self.key, self.click, self.frame = self.r.key, self.r.click, self.r.frame
        self.frame(.5)

    def arrive(self, steady=False):
        g = self.game
        self.r.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        self.key(pg.K_f)
        self.frame()
        self.key(pg.K_w, repeat=True)
        self.key(pg.K_w, mod=pg.KMOD_CTRL)
        self.assertIsNone(g.deck.workshop)
        self.click(signal_deck.WORKSHOP.center)
        self.yard = g.deck.workshop
        self.key(pg.K_3)
        self.key(pg.K_ESCAPE)
        self.click(workshop_yard.STOPS[2].center)
        self.frame()
        self.assertEqual(self.yard.page, "yard")
        self.assertEqual(self.r.app.transition.scene, ("fpga", "yard"))
        if steady:
            self.assertIsNone(self.r.app.transition.outgoing)
        else:
            self.assertEqual(self.r.app.transition.outgoing.get_alpha(), 64)

    def keys(self, sequence):
        for k in sequence:
            self.key(pg.key.key_code(k))

    def test_returning_to_yard_explains_when_unfinished_practice_resets(self):
        self.arrive(steady=True)
        yard = self.yard

        def band():
            with patch.object(self.game.c, "text", wraps=self.game.c.text) as draw:
                self.frame()
            message, x, _, size, *_ = next(call.args for call in draw.call_args_list if call.args[1:3] == (362, 116))
            self.assertLessEqual(x + font(size).size(message)[0], 1205)
            return message

        self.assertIn("Hover or use Left / Right", band())
        self.win_swap()
        badges = yard.path.read_bytes()
        self.key(pg.K_ESCAPE)
        self.frame()
        self.key(pg.K_2)
        self.frame()
        self.keys("2lt")
        self.frame()
        route = yard.board
        self.assertEqual(route.q, 1)
        self.key(pg.K_ESCAPE)
        self.frame()
        self.assertIn("Practice resets when you close the game. Badges stay.", band())
        self.click(workshop_yard.STOPS[1].center)
        self.assertIs(yard.board, route)
        self.assertEqual((route.active, route.route), ((1, 0, 0, 0), [0, 1]))
        self.assertEqual(yard.path.read_bytes(), badges)

    def test_six_stations_preserve_the_five_mission_deck(self):
        before = self.r.map_state()
        self.arrive()
        y, deck = self.yard, self.game.deck
        self.key(pg.K_ESCAPE)
        self.key(pg.K_t)
        self.click(signal_deck.WORKSHOP.center)
        self.frame()
        self.assertEqual(self.r.app.transition.scene, ("fpga",))
        self.assertIsNone(y.page)
        self.keys("ata")
        self.frame()
        self.key(pg.K_RETURN)
        self.frame()
        self.keys("4la1")
        self.assertTrue(deck.board.dirty)
        original = deck.stage, deck.board.active, deck.board.draft, deck.board.inputs
        self.key(pg.K_w)
        self.frame()
        self.key(pg.K_KP_ENTER)
        self.keys("3t")
        self.assertEqual(y.board.saved, 1)
        self.frame()
        self.assertEqual(self.r.app.transition.scene, ("fpga", "fpga.swap-edge"))
        self.keys("1t")
        self.assertEqual(y.board.saved, 2)
        self.assertFalse(y.board.done)
        self.key(pg.K_h)
        self.key(pg.K_SPACE)
        self.assertEqual((y.clue, y.revealed), (1, True))
        with patch.object(deck_guide, "hover", wraps=deck_guide.hover) as hover:
            self.frame()
        hover.assert_called_once()
        self.keys("2t3t")
        self.assertTrue(y.board.done)
        self.key(pg.K_RETURN)
        self.click(workshop.GO.center)
        self.assertIsInstance(y.board, workshop.Swap)
        self.frame()
        self.key(pg.K_RETURN)
        self.key(pg.K_t)
        self.frame()
        self.assertEqual(y.board.route, [0])
        self.keys("t")
        self.assertTrue(y.board.repeated)
        self.frame()
        self.keys("2356lt")
        self.assertEqual(y.board.q, 1)
        self.keys("8")
        self.assertTrue(y.board.dirty)
        ferry = y.board
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.assertEqual(y.page, "yard")
        self.frame()
        self.key(pg.K_KP2)
        self.frame()
        self.assertIs(y.board, ferry)
        self.assertTrue(ferry.dirty)
        self.keys("8ttt")
        self.assertTrue(ferry.done)
        self.assertEqual(ferry.route, [0, 1, 2, 3, 0])
        self.frame()
        self.click(workshop.GO.center)
        self.frame()
        self.click(workshop_digit.TICK.center)
        self.frame()
        self.assertFalse(y.board.checks[1])
        for row, bar in enumerate((4, 0, 0, 5)):
            self.click(workshop_digit.ROWS[row].center)
            self.frame()
            self.click(workshop_digit.BARS[bar].center)
        self.assertEqual(y.board.q, 1)
        self.assertEqual(y.board.active, workshop_digit.START)
        self.click(workshop_digit.LOAD.center)
        for _ in range(4):
            self.click(workshop_digit.TICK.center)
        self.assertTrue(y.board.done)
        self.frame()
        self.key(pg.K_RETURN)
        self.frame()
        self.assertIsInstance(y.board, workshop.Shift)
        self.keys("1t0t1tpb1tp")
        self.assertTrue(y.board.done)
        self.frame()
        self.key(pg.K_RETURN)
        self.frame()
        self.assertIsInstance(y.board, workshop.Tower)
        self.keys("abbtttt")
        self.assertTrue(y.board.done)
        self.frame()
        self.key(pg.K_RETURN)
        self.frame()
        self.assertEqual(y.page, "fpga.firefly")
        for action in ("t", "kt", "jkt", "jt", "jt", "jkt", "jt", "t"):
            self.keys(action)
        self.assertTrue(y.board.done)
        self.frame()
        self.key(pg.K_RETURN)
        self.frame()
        self.assertEqual(y.page, "yard")
        badges = {s.key for s in workshop.STATIONS}
        self.assertEqual(workshop.read_badges(y.path), badges)
        self.assertEqual(workshop.Workshop(self.game).badges, badges)
        self.key(pg.K_ESCAPE)
        self.frame()
        self.assertEqual((deck.stage, deck.board.active, deck.board.draft, deck.board.inputs), original)
        self.key(pg.K_ESCAPE)
        self.frame()
        self.assertEqual(self.r.map_state(), before)
        self.assertFalse(self.game.path.exists())

    def test_steady_route_preserves_clock_lab_and_its_active_circuit(self):
        g = self.game
        g.begin(40)
        self.frame()
        self.key(pg.K_F2)
        self.frame(.45)
        self.r.player.place_wires(40, alternate=True)
        self.r.player.click((837, 35))
        self.frame()
        self.key(pg.K_c)
        self.frame()
        self.keys("1t")
        self.frame()
        lab = g.clock_lab
        original = g.snapshot(), g.bits.copy(), g.drafts.path.read_bytes(), lab.chip.history.copy()
        self.arrive(steady=True)
        y = self.yard
        self.key(pg.K_RIGHT)
        self.frame()
        self.click(workshop.GO.center)
        self.frame()
        self.keys("1278")
        self.key(pg.K_r)
        self.keys("lt")
        self.click(workshop.GO.center)
        self.frame()
        self.assertEqual((y.board.route, y.board.draft), ([0], (0, 0, 0, 0)))
        self.keys("ltt")
        self.frame()
        self.assertFalse(y.board.done)
        for _ in range(3):
            self.key(pg.K_ESCAPE)
            self.key(pg.K_t)
            self.frame()
        self.assertEqual(g.mode, "clock_lab")
        self.assertEqual((g.snapshot(), g.bits, g.drafts.path.read_bytes(), lab.chip.history), original)
        self.assertFalse(y.path.exists())

    def win_swap(self):
        self.click(workshop_yard.STOPS[0].center)
        self.frame()
        for choice in (2, 1):
            self.click(workshop_swap.PREDICTIONS[choice].center)
            self.click(workshop_swap.TICK.center)
            self.frame()
        self.assertTrue(self.yard.board.done)

    def test_hover_moves_the_train_and_a_new_error_keeps_the_badge_but_changes_the_clue(self):
        self.arrive()
        y = self.yard
        self.r.app.event(pg.event.Event(pg.MOUSEMOTION, pos=workshop_yard.HOUSES[1].center,
                                       rel=(30, 0), buttons=(0, 0, 0)))
        self.frame(.08)
        self.assertEqual(y.focus, 0)
        self.frame(.08)
        self.assertEqual(y.focus, 1)
        self.assertEqual(self.game.c.menu.slides["yard train"].target, workshop_yard.CENTERS[1])
        self.click(workshop_yard.HOUSES[0].center)
        self.frame()
        self.keys("3t2t")
        self.assertTrue(y.board.done)
        self.assertEqual(y.board.advice()[0], "cheer")
        self.keys("1t")
        self.frame()
        self.assertEqual(y.board.advice()[0], "oops")
        self.assertTrue(y.board.done)
        self.assertEqual(workshop.read_badges(y.path), {"fpga.swap-edge"})

    def test_failed_write_is_retryable_after_leaving_and_reset_cannot_erase_a_badge(self):
        self.arrive()
        y = self.yard
        with patch.object(workshop, "write_progress", return_value=False):
            self.win_swap()
        self.assertTrue(y.unsaved)
        self.assertIn(workshop.RETRY, [rect for rect, _ in self.game.c.targets])
        self.key(pg.K_r)
        self.frame()
        self.assertFalse(y.board.done)
        self.assertEqual(y.badges, {"fpga.swap-edge"})
        for _ in range(3):
            self.key(pg.K_ESCAPE)
            self.frame()
        self.assertEqual(self.game.mode, "map")
        self.assertIn("Signal Yard", dict(self.game.pending_progress_saves()))
        self.game.retry_progress()
        self.assertFalse(y.unsaved)
        self.assertEqual(workshop.read_badges(y.path), {"fpga.swap-edge"})
        self.assertEqual(workshop.Workshop(self.game).focus, 1)
        self.assertFalse(self.game.pending_progress_saves())

    def test_closing_settings_cannot_tick_a_hidden_chip_or_earn_a_badge(self):
        self.arrive()
        self.key(pg.K_1)
        self.frame()
        self.keys("3t2")
        self.frame()
        y = self.yard
        self.assertEqual(y.board.correct_starts, {1})
        self.key(pg.K_F10)
        self.frame()
        self.assertTrue(self.r.app.settings_open)
        self.key(pg.K_ESCAPE)
        self.assertFalse(self.r.app.settings_open)
        self.key(pg.K_t)
        self.click(workshop_swap.TICK.center)
        self.key(pg.K_ESCAPE)
        self.assertIsInstance(y.board, workshop.Swap)
        self.assertFalse(y.board.done)
        self.assertEqual(y.board.prediction, 1)
        self.assertFalse(y.path.exists())
        self.frame()
        self.key(pg.K_t)
        self.assertTrue(y.board.done)
        self.assertEqual(workshop.read_badges(y.path), {"fpga.swap-edge"})

    def test_double_click_on_station_sign_never_loads_the_digit_underneath(self):
        self.arrive()
        overlap = workshop_yard.STOPS[2].clip(workshop_digit.LOAD)
        self.assertTrue(overlap)
        pos = overlap.center
        self.click(pos)
        self.frame(.027)
        self.click(pos)
        display = self.yard.board
        self.assertIsNone(display.action)
        self.click(workshop_digit.LOAD.center)
        self.assertEqual(display.action, "load")

    def test_draft_bar_click_waits_for_the_selected_digit_to_be_visible(self):
        self.arrive()
        y = self.yard
        self.key(pg.K_3)
        self.frame()
        decoder = y.board
        # Fix row 01 by keyboard and verify its loaded digit on one edge.
        self.key(pg.K_RIGHT)
        self.keys("alt")
        self.assertEqual(decoder.checks, {1: True})
        self.key(pg.K_LEFT)
        self.frame()
        before = (decoder.draft.copy(), decoder.active, decoder.q, decoder.checks.copy())

        self.key(pg.K_RIGHT)
        self.click(workshop_digit.BARS[4].center)
        self.assertEqual((decoder.draft, decoder.active, decoder.q, decoder.checks), before)
        self.assertEqual((decoder.preview, decoder.action), (1, "row"))
        self.frame(.01)
        self.click(workshop_digit.BARS[4].center)
        self.assertEqual(decoder.draft[1], workshop_digit.GOALS[1] ^ (1 << 4))
        self.key(pg.K_e)

        self.click(workshop_digit.ROWS[2].center)
        self.click(workshop_digit.BARS[0].center)
        self.assertEqual((decoder.draft, decoder.active, decoder.q, decoder.checks), before)
        self.assertEqual((decoder.preview, decoder.action), (2, "row"))
        self.frame(.01)
        self.click(workshop_digit.BARS[0].center)
        self.key(pg.K_RIGHT)
        self.key(pg.K_f)
        self.key(pg.K_RIGHT)
        self.key(pg.K_e)
        self.assertEqual(tuple(decoder.draft), workshop_digit.GOALS)
        self.key(pg.K_l)
        self.assertEqual(decoder.checks, {1: True})
        self.keys("ttt")
        self.assertTrue(decoder.done)
        self.assertEqual(workshop.read_badges(y.path), {"fpga.digit-decoder"})

    def test_incompatible_or_unreadable_badges_survive_a_win_and_retry(self):
        self.arrive()
        y = self.yard
        future = b'{"version":2,"badges":["future"]}'
        y.path.write_bytes(future)
        self.win_swap()
        self.assertTrue(y.unsaved)
        self.assertEqual(y.path.read_bytes(), future)
        y.path.write_bytes(b'invalid')
        self.key(pg.K_s)
        self.assertEqual(y.path.read_bytes(), b'invalid')
        self.assertTrue(y.unsaved)
        y.path.write_text(json.dumps({"version": 1, "badges": ["fpga.digit-decoder"]}), encoding="utf-8")
        self.click(workshop.RETRY.center)
        self.assertFalse(y.unsaved)
        self.assertEqual(workshop.read_badges(y.path), {"fpga.swap-edge", "fpga.digit-decoder"})

    def test_two_queued_retries_cannot_mark_a_successful_write_as_failed(self):
        self.arrive()
        with patch.object(workshop, "write_progress", return_value=False):
            self.win_swap()
        self.assertTrue(self.yard.unsaved)
        with patch.object(workshop, "write_progress", wraps=workshop.write_progress) as save:
            self.click(workshop.RETRY.center)
            save.return_value = False
            self.click(workshop.RETRY.center)
        self.assertEqual(save.call_count, 1)
        self.assertFalse(self.yard.unsaved)
        self.assertEqual(workshop.read_badges(self.yard.path), {"fpga.swap-edge"})
