"""Play the timing mission with real switches, ticks and page handoffs."""

import unittest
from unittest.mock import patch

from battery_quest.island import deck_board, deck_trace, signal_deck
from tests.island import test_signal_deck as deck_play


pg = deck_play.pg


class EdgeTrialPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        deck_play.SignalDeckPlay.setUpClass()
        cls.addClassCleanup(deck_play.SignalDeckPlay.doClassCleanups)

    def setUp(self):
        self.route = deck_play.SignalDeckPlay()
        self.addCleanup(self.route.doCleanups)
        self.route.setUp()

    def reach_launch(self, *, pointer=False, steady=False):
        r = self.route
        baseline = r.open_from_map(pointer=pointer, steady=steady)
        r.freeze_light(2)
        for stage, rows in ((1, (3,)), (2, (2, 1)), (3, (2,))):
            self.assertEqual(r.deck.stage, stage)
            r.edit(*rows)
            r.load()
            for row in (1, 0, 3, 2):
                r.check(row)
            if stage < 3:
                r.next_mission(stage + 1)
        r.tick()
        r.choose(3)
        self.assertTrue(r.deck.done)
        return baseline

    def click_before_draw(self, rect):
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.route.app.event(pg.event.Event(kind, pos=rect.center, button=1))

    def trial_state(self, phase, live, saved):
        deck = self.route.deck
        self.assertEqual((deck.trial.phase, deck.board.live, deck.board.q), (phase, live, saved))

    def test_launch_handoff_and_one_batch_of_intentional_edges(self):
        self.reach_launch()
        r = self.route
        r.key(pg.K_KP_ENTER)
        self.assertEqual(r.deck.stage, 4)
        self.assertEqual(r.deck.board.active, 0b1110)
        for key in (pg.K_a, pg.K_t, pg.K_b, pg.K_t):
            r.key(key)
        self.click_before_draw(deck_board.SWITCHES[1])
        self.trial_state("catch", 0, 0)
        self.assertEqual(list(r.deck.trial.samples), [("Start", 0, 0)])

        r.frame()
        for rect in (*deck_board.EDITS, deck_board.LOAD, deck_board.CHECK):
            self.assertNotIn(rect, [control for control, _ in r.game.c.targets])
            self.click_before_draw(rect)
        for key in (pg.K_4, pg.K_l, pg.K_c):
            r.key(key)
        r.key(pg.K_b, repeat=True)
        r.key(pg.K_t, mod=pg.KMOD_CTRL)
        self.assertEqual(r.deck.board.active, 0b1110)
        self.assertFalse(r.deck.board.dirty)
        self.assertFalse(r.deck.board.tested)
        self.assertEqual(list(r.deck.trial.samples), [("Start", 0, 0)])

        for key in (pg.K_b, pg.K_t, pg.K_b, pg.K_t, pg.K_b, pg.K_b, pg.K_t):
            r.key(key)
        self.trial_state("won", 0, 0)
        self.assertEqual(list(r.deck.trial.samples), [
            ("B", 1, 0), ("Tick", 1, 1), ("B", 0, 1), ("Tick", 0, 0),
            ("B", 1, 0), ("B", 0, 0), ("Tick", 0, 0),
        ])
        r.key(pg.K_RETURN)
        self.click_before_draw(signal_deck.HELP)
        self.assertEqual(r.deck.stage, 4)
        r.frame()
        r.next_mission(0)

    def test_early_high_tick_requires_clearing_again_and_history_keeps_its_left_state(self):
        self.reach_launch(pointer=True)
        r = self.route
        r.next_mission(4)
        r.tick()
        r.choose(3)
        r.choose(0)
        self.trial_state("catch", 0, 0)
        self.assertFalse(r.deck.done)

        r.choose(1)
        r.tick()
        for word in (3, 2, 3, 1, 3, 2, 3):
            r.choose(word)
        self.trial_state("catch", 1, 1)
        self.assertEqual(len(r.deck.trial.samples), 7)
        self.assertTrue(all(action != "Tick" and live == saved == 1 for action, live, saved in r.deck.trial.samples))
        with patch.object(deck_trace, "center", wraps=deck_trace.center) as held:
            r.frame()
        self.assertIn("Saved holds 1", [call.args[1] for call in held.call_args_list])
        r.choose(0)
        self.trial_state("clear", 0, 1)
        r.tick()
        r.tick()
        self.trial_state("pulse", 0, 0)
        self.assertFalse(r.deck.done)

        r.choose(2)
        r.tick()
        self.trial_state("clear", 1, 1)
        r.choose(0)
        r.tick()
        self.trial_state("pulse", 0, 0)
        r.choose(1)
        r.choose(3)
        r.choose(2)
        self.trial_state("sample", 1, 0)
        r.choose(0)
        self.trial_state("sample", 0, 0)
        self.assertFalse(r.deck.done)
        r.tick()
        self.trial_state("won", 0, 0)
        self.assertTrue(r.deck.done)
        self.assertEqual(list(r.deck.trial.samples), [
            ("A", 0, 1), ("Tick", 0, 0), ("B", 1, 0), ("A", 1, 0),
            ("B", 1, 0), ("A", 0, 0), ("Tick", 0, 0),
        ])
        with patch.object(deck_trace, "center", wraps=deck_trace.center) as labels:
            r.frame()
        text = [call.args[1] for call in labels.call_args_list]
        self.assertEqual([label for label in text if label in ("Tick", "Switch A", "Switch B")],
                         ["Tick", "Switch B", "Switch A", "Switch B", "Switch A", "Tick"])
        self.assertIn("Last Tick saved 0", text)

    def test_unfinished_trace_survives_map_and_reset_clears_only_the_trial(self):
        baseline = self.reach_launch(steady=True)
        r = self.route
        r.next_mission(4)
        r.choose(2)
        r.tick()
        r.choose(0)
        r.tick()
        r.choose(1)
        self.trial_state("sample", 1, 0)
        before = list(r.deck.trial.samples)
        deck = r.deck
        r.use(signal_deck.BACK, pg.K_ESCAPE)
        self.assertEqual(r.game.mode, "map")
        self.assertEqual(r.map_state(), baseline)

        r.key(pg.K_f)
        r.key(pg.K_b)
        r.key(pg.K_t)
        r.frame()
        self.assertIs(r.game.deck, deck)
        self.assertEqual(r.game.mode, "fpga")
        self.trial_state("sample", 1, 0)
        self.assertEqual(list(r.deck.trial.samples), before)
        pixels = pg.image.tobytes(r.player.surface.subsurface(deck_trace.CARD), "RGB")
        r.frame(.7)
        self.assertEqual(pg.image.tobytes(r.player.surface.subsurface(deck_trace.CARD), "RGB"), pixels)

        r.player.click(signal_deck.RESET.center)
        r.frame()
        self.assertEqual(r.deck.stage, 4)
        self.assertEqual(r.deck.board.active, 0b1110)
        self.trial_state("catch", 0, 0)
        self.assertEqual(list(r.deck.trial.samples), [("Start", 0, 0)])
        r.use(signal_deck.BACK, pg.K_ESCAPE)
        self.assertEqual(r.map_state(), baseline)
