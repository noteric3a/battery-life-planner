"""Play the FPGA missions through their rendered buttons and shortcuts."""

import unittest
from unittest.mock import patch

from tests.island import test_campaign as play

from battery_quest.island import deck_board, signal_deck
from battery_quest.island.campaign import FPGA_MAP


pg = play.pg


class SignalDeckPlay(unittest.TestCase):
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

    def frame(self, seconds=.31):
        self.app.advance(seconds)
        self.app.draw()

    def key(self, key, *, repeat=False, mod=0):
        for kind in (pg.KEYDOWN, pg.KEYUP):
            self.app.event(pg.event.Event(kind, key=key, repeat=repeat, mod=mod))

    def use(self, rect, key):
        if self.pointer:
            self.player.click(rect.center)
        else:
            self.key(key)
        self.frame()

    def map_state(self):
        g = self.game
        files = {path.name: path.read_bytes() for path in g.drafts.path.parent.iterdir() if path.is_file()}
        return g.world, g.focus, g.best.copy(), g.drafts.boards.copy(), files

    def open_from_map(self, *, pointer, steady=False):
        self.pointer = pointer
        self.app.settings["reduced_motion"] = self.game.c.reduced_motion = steady
        self.frame()
        self.assertEqual(self.game.mode, "map")
        self.assertIn(FPGA_MAP, [rect for rect, _ in self.game.c.targets])
        baseline = self.map_state()
        self.use(FPGA_MAP, pg.K_f)
        self.assertEqual(self.game.mode, "fpga")
        self.deck = self.game.deck
        self.assertEqual(self.deck.stage, 0)
        return baseline

    def choose(self, row):
        for bit, rect, key in zip((2, 1), deck_board.SWITCHES, (pg.K_a, pg.K_b), strict=True):
            if (self.deck.board.inputs ^ row) & bit:
                self.use(rect, key)
        self.assertEqual(self.deck.board.inputs, row)

    def edit(self, *rows):
        for row in rows:
            self.use(deck_board.EDITS[row], pg.K_1 + row)

    def load(self):
        self.use(deck_board.LOAD, pg.K_l)

    def check(self, row):
        self.choose(row)
        self.use(deck_board.CHECK, pg.K_c)

    def tick(self):
        self.use(deck_board.TICK, pg.K_t)

    def next_mission(self, stage):
        self.assertTrue(self.deck.done)
        self.use(signal_deck.NEXT, pg.K_KP_ENTER)
        self.assertEqual(self.deck.stage, stage)
        self.assertFalse(self.deck.done)
        self.assertEqual((self.deck.board.inputs, self.deck.board.q, self.deck.board.tested), (0, 0, set()))

    def freeze_light(self, with_row):
        self.assertFalse(self.deck.board.live)
        self.assertNotIn(deck_board.EDITS[0], [rect for rect, _ in self.game.c.targets])
        self.choose(with_row)
        self.assertEqual((self.deck.board.live, self.deck.board.q), (1, 0))
        self.tick()
        self.assertEqual((self.deck.board.live, self.deck.board.q), (1, 1))
        self.assertFalse(self.deck.done)
        self.choose(0)
        self.assertEqual((self.deck.board.live, self.deck.board.q), (0, 1))
        self.next_mission(1)

    def miss_pulse(self, capture_row, pulse_row):
        self.assertEqual(self.deck.trial.phase, "catch")
        self.choose(capture_row)
        self.tick()
        self.choose(0)
        self.assertEqual((self.deck.trial.phase, self.deck.board.q), ("clear", 1))
        self.tick()
        self.assertEqual((self.deck.trial.phase, self.deck.board.q), ("pulse", 0))
        self.choose(pulse_row)
        self.assertEqual((self.deck.trial.phase, self.deck.board.live, self.deck.board.q), ("sample", 1, 0))
        self.choose(0)
        self.assertFalse(self.deck.done)
        self.tick()
        self.assertEqual((self.deck.trial.phase, self.deck.board.live, self.deck.board.q), ("won", 0, 0))
        self.assertTrue(self.deck.done)

    def test_pointer_repairs_and_replays_all_five_missions(self):
        baseline = self.open_from_map(pointer=True)
        self.freeze_light(1)
        self.edit(1, 3)
        self.assertEqual(self.deck.board.active, 0)
        self.load()
        for row in (3, 0, 1):
            self.check(row)
        self.assertEqual(self.deck.board.matched(self.deck.target), {0, 3})
        self.assertFalse(self.deck.done)
        self.choose(3)
        self.tick()
        self.edit(1)
        self.check(2)
        self.assertEqual(self.deck.board.tested, {0, 1, 3})
        self.load()
        self.assertEqual(self.deck.board.tested, {0, 3})
        self.assertEqual(self.deck.board.q, 1)
        for row in (2, 1):
            self.check(row)
        self.next_mission(2)

        self.edit(2)
        self.load()
        for row in (2, 3, 0, 1):
            self.check(row)
        self.assertEqual(self.deck.board.matched(self.deck.target), {0, 2, 3})
        self.edit(1)
        self.load()
        self.check(1)
        self.next_mission(3)

        self.edit(2)
        self.load()
        for row in (2, 1, 0):
            self.check(row)
        self.choose(2)
        self.tick()
        self.assertEqual(self.deck.board.q, 1)
        self.assertFalse(self.deck.captured)
        self.check(3)
        self.assertTrue(self.deck.verified)
        self.assertFalse(self.deck.done)
        self.tick()
        self.assertEqual(self.deck.board.q, 0)
        self.assertFalse(self.deck.captured)
        self.choose(2)
        self.tick()
        self.assertTrue(self.deck.captured)
        self.choose(0)
        self.assertFalse(self.deck.done)
        self.choose(2)
        self.choose(3)
        self.assertEqual((self.deck.board.live, self.deck.board.q), (0, 1))
        self.next_mission(4)
        self.miss_pulse(capture_row=1, pulse_row=2)
        with patch.object(signal_deck, "control", wraps=signal_deck.control) as buttons:
            self.frame()
        self.assertIn((signal_deck.NEXT, "Replay all", "Enter"),
                      [(call.args[1], call.args[2], call.args[4]) for call in buttons.call_args_list])
        self.next_mission(0)
        self.use(signal_deck.BACK, pg.K_ESCAPE)
        self.assertEqual(self.game.mode, "map")
        self.assertEqual(self.map_state(), baseline)

    def test_clear_survives_draft_load_and_failed_checks_on_both_combinational_missions(self):
        baseline = self.open_from_map(pointer=False, steady=True)
        self.freeze_light(2)
        for stage, correct, changed in ((1, (3,), 3), (2, (1, 2), 1)):
            d, b = self.deck, self.deck.board
            self.assertEqual(d.stage, stage)
            self.edit(*correct)
            self.load()
            for row in (3, 0, 2, 1):
                self.check(row)
            self.assertTrue(d.done and d.verified)
            self.choose(changed)
            self.edit(changed)
            self.assertEqual((b.live, b.q), (1, 0))
            self.assertIn("Load your Draft", d.advice()[2][0])
            self.check(changed)
            self.assertEqual(b.matched(d.target), {0, 1, 2, 3})
            self.assertIn("Load your Draft", d.advice()[2][0])
            self.load()
            self.assertEqual((b.live, b.q), (0, 0))
            self.assertIn("Now is 0. Check this row", d.advice()[2][0])
            self.check(changed)
            self.assertIn("This row missed. Now is 0", d.advice()[2][0])
            self.choose(0)
            self.assertIn("This row passed", d.advice()[2][0])
            self.assertTrue(d.done)
            self.assertFalse(d.verified)
            self.assertIn(signal_deck.NEXT, [rect for rect, _ in self.game.c.targets])
            self.next_mission(stage + 1)
        self.use(signal_deck.BACK, pg.K_ESCAPE)
        self.assertEqual(self.map_state(), baseline)

    def test_keyboard_solves_in_another_order_with_reduced_motion(self):
        self.open_from_map(pointer=False, steady=True)
        self.key(pg.K_a, mod=pg.KMOD_CTRL)
        self.key(pg.K_a, repeat=True)
        self.key(pg.K_t, repeat=True)
        self.assertEqual((self.deck.board.inputs, self.deck.board.q), (0, 0))
        self.freeze_light(2)
        self.use(deck_board.EDITS[3], pg.K_KP4)
        self.load()
        for row in (2, 0, 1, 3):
            self.check(row)
        self.next_mission(2)
        self.edit(1, 2)
        self.load()
        for row in (1, 3, 2, 0):
            self.check(row)
        self.next_mission(3)
        self.edit(2)
        self.load()
        for row in (1, 0, 3, 2):
            self.check(row)
        self.tick()
        self.choose(3)
        self.assertTrue(self.deck.done)
        self.assertEqual((self.deck.board.live, self.deck.board.q), (0, 1))
        self.next_mission(4)
        self.miss_pulse(capture_row=2, pulse_row=3)
        pixels = pg.image.tobytes(self.player.surface, "RGB")
        self.frame(.7)
        self.assertEqual(pg.image.tobytes(self.player.surface, "RGB"), pixels)
        self.next_mission(0)

    def test_clues_advance_and_reset_restarts_just_the_current_mission(self):
        baseline = self.open_from_map(pointer=False)
        self.freeze_light(2)

        def clue_label():
            with patch.object(self.game.c, "text", wraps=self.game.c.text) as text:
                self.frame()
            return next(call.args[0] for call in text.call_args_list if str(call.args[0]).startswith("Clue"))

        self.assertEqual(clue_label(), "Clue 1 of 3")
        self.use(signal_deck.HELP, pg.K_h)
        self.assertEqual(clue_label(), "Clue 2 of 3")
        self.key(pg.K_SPACE)
        self.assertTrue(self.deck.revealed)
        self.player.click(signal_deck.HELP.center)
        self.assertEqual(clue_label(), "Clue 3 of 3")
        self.use(signal_deck.HELP, pg.K_h)
        self.assertEqual(clue_label(), "Clue 1 of 3")
        self.edit(3)
        self.load()
        self.check(3)
        self.tick()
        self.assertEqual((self.deck.board.active, self.deck.board.q, self.deck.board.tested), (8, 1, {3}))
        self.use(signal_deck.BACK, pg.K_ESCAPE)
        self.assertEqual(self.map_state(), baseline)
        self.use(FPGA_MAP, pg.K_f)
        self.assertIs(self.game.deck, self.deck)
        self.assertEqual((self.deck.stage, self.deck.board.active), (1, 8))
        self.player.click(signal_deck.RESET.center)
        self.frame()
        self.assertEqual(self.deck.stage, 1)
        board = self.deck.board
        self.assertEqual((board.inputs, board.draft, board.active, board.q, board.tested), (0, 0, 0, 0, set()))

    def test_rapid_keys_keep_the_last_painted_mission_in_control(self):
        self.frame()
        baseline = self.map_state()
        self.key(pg.K_f, repeat=True)
        self.key(pg.K_f, mod=pg.KMOD_CTRL)
        self.assertEqual(self.game.mode, "map")
        self.key(pg.K_f)
        self.deck = self.game.deck
        for key in (pg.K_a, pg.K_t, pg.K_h):
            self.key(key)
        self.assertEqual((self.deck.board.inputs, self.deck.board.q, self.deck.help_page), (0, 0, 1))

        self.frame()
        for key in (pg.K_a, pg.K_t, pg.K_a):
            self.key(key)
        self.assertTrue(self.deck.done)
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(kind, pos=signal_deck.HELP.center, button=1))
        self.assertEqual(self.deck.help_page, 1)
        self.key(pg.K_RETURN)
        self.assertEqual(self.deck.stage, 0)

        self.frame()
        self.key(pg.K_KP_ENTER)
        self.assertEqual(self.deck.stage, 1)
        program_and_check = (pg.K_4, pg.K_l, pg.K_a, pg.K_b, pg.K_c)
        for key in program_and_check:
            self.key(key)
        self.assertEqual((self.deck.board.inputs, self.deck.board.draft, self.deck.board.active), (0, 0, 0))
        self.assertFalse(self.deck.board.tested)

        self.frame()
        for key in program_and_check:
            self.key(key)
        self.assertEqual((self.deck.board.active, self.deck.board.tested), (8, {3}))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_RIGHT)
        self.assertEqual(self.game.mode, "map")
        self.assertEqual(self.map_state(), baseline)
