"""Exercise the decoder's loaded patterns and real clock read from Signal Yard."""

import unittest
from unittest.mock import patch

from battery_quest.common.console import GOLD
from battery_quest.island import workshop_digit as digit
from tests.island import test_fpga_entry as entry

pg = entry.pg


class DecoderRouting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entry.FPGAEntry.setUpClass()
        cls.addClassCleanup(entry.FPGAEntry.doClassCleanups)

    def setUp(self):
        self.route = entry.FPGAEntry()
        self.route.setUp()
        self.addCleanup(self.route.doCleanups)
        self.key, self.click, self.frame = self.route.key, self.route.click, self.route.frame
        self.game = self.route.game

    def start(self, steady):
        g = self.game
        self.route.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        self.frame(.7)
        self.key(pg.K_f)
        self.frame(.7)
        self.key(pg.K_w)
        self.frame(.7)
        self.key(pg.K_3)
        self.frame(.7)
        return g.deck.workshop.board

    def pixels(self, box):
        return pg.image.tobytes(self.game.c.screen.subsurface(box), "RGB")

    def loaded_masks(self):
        with patch.object(digit, "loaded_digit", wraps=digit.loaded_digit) as glyph:
            self.frame(.05)
        return tuple(call.args[-1] for call in glyph.call_args_list)

    def test_load_paints_the_changed_decoder_row_before_tick_reads_it(self):
        d = self.start(steady=True)
        saved_campaign = self.route.map_state()
        original = d.active
        sign = digit.LIVE_SIGN.inflate(-8, -8)
        before = self.pixels(sign)
        self.key(pg.K_RIGHT)
        self.frame()
        self.click(digit.BARS[0].center)
        self.frame()
        self.assertEqual(self.loaded_masks(), original)
        self.assertEqual(d.preview, 1)
        self.assertNotEqual(d.draft[1], original[1])

        self.key(pg.K_l)
        self.assertEqual((d.copied_rows, d.q, d.checks), ((1,), 0, {}))
        self.assertEqual(self.loaded_masks(), (original[0], digit.GOALS[1], *original[2:]))
        self.assertEqual(self.pixels(sign), before)
        self.assertIn("Q still selects 00", d.advice()[1][0])
        row0, row1, *_ = digit.LOADED_ROWS
        self.assertEqual(self.game.c.screen.get_at(row1.topleft), pg.Color(GOLD))
        self.assertNotEqual(self.game.c.screen.get_at(row0.topleft), pg.Color(GOLD))

        self.click(digit.TICK.center)
        self.frame()
        self.assertEqual((d.preview, d.q, d.live, d.checks), (1, 1, digit.GOALS[1], {1: True}))
        self.assertNotEqual(self.pixels(sign), before)
        self.assertIn("Tick moved Q to 01", d.advice()[1][0])
        self.assertEqual(self.route.map_state(), saved_campaign)

    def test_copy_and_read_pulse_only_when_motion_is_enabled(self):
        # Watch only the traces on opposite sides of the loaded rows.
        row = digit.LOADED_ROWS[1]
        copying_path = pg.Rect(row.right, row.top, 18, digit.LOADED_ROWS[-1].bottom - row.top)
        reading_path = pg.Rect(digit.LIVE_SIGN.right, 205, row.left - digit.LIVE_SIGN.right, row.bottom - 205)
        for steady in (False, True):
            with self.subTest(steady=steady):
                if self.game.mode == "fpga":
                    self.key(pg.K_ESCAPE)
                    self.frame()
                    self.key(pg.K_ESCAPE)
                    self.frame()
                    self.key(pg.K_ESCAPE)
                    self.frame()
                self.start(steady)
                self.key(pg.K_r)
                self.frame()
                d = self.game.deck.workshop.board
                self.key(pg.K_RIGHT)
                self.key(pg.K_a)
                self.frame()
                self.key(pg.K_l)
                self.frame(.40)
                copying = self.pixels(copying_path)
                self.frame(.60)
                self.assertEqual(copying == self.pixels(copying_path), steady)
                self.key(pg.K_l)
                self.frame(.35)
                self.assertEqual(d.copied_rows, ())
                self.assertIn("already loaded", d.advice()[1][0])
                self.key(pg.K_t)
                self.frame(.14)
                reading = self.pixels(reading_path)
                self.frame(.60)
                self.assertEqual(reading == self.pixels(reading_path), steady)
                self.assertEqual(d.checks, {1: True})
