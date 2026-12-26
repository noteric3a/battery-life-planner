"""Compare Cargo count's picked inputs and actual lamps in the live truth table."""

import unittest
from unittest.mock import patch

from battery_quest.common.console import RED, font
from battery_quest.island import island_table as table
from battery_quest.island.island_board import point
from tests.island import test_campaign as play
from tests.island.test_island import BUILDS, build

pg = play.pg


class CargoLiveCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.g = self.player.g
        _, _, self.rows = table.table_layout(4)

    def enter(self, plan, *, steady=False, alternate=False):
        self.player.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
        self.g.begin(table.CARGO_COUNT)
        self.player.click((1171, 44))
        for wire in build(self.g.pins, plan, alternate):
            for end in wire:
                self.player.click(point(end))
            self.assertIn(wire, self.g.wires)
        self.player.click(table.TABLE_BUTTON.center)
        self.assertEqual(self.g.mode, "table")

    def stable_board(self):
        g = self.g
        return g.snapshot(), g.bits.copy(), tuple(g.past), g.stage, g.hints, g.best.copy()

    def hover(self, i):
        self.player.app.event(pg.event.Event(
            pg.MOUSEMOTION, pos=self.rows[i].center, buttons=(0, 0, 0), rel=(0, 0)))

    def draw(self, delay=.03):
        self.player.app.advance(delay)
        with patch.object(table, "center", wraps=table.center) as words:
            self.player.app.draw()
        labels = []
        for args, _ in words.call_args_list:
            _, label, pos, size, *_ = args
            if table.CASE_PANEL.collidepoint(pos):
                w, h = font(size, len(args) == 6 and args[5]).size(str(label))
                self.assertTrue(table.CASE_PANEL.contains(pg.Rect(pos[0] - w // 2, pos[1] - h // 2, w, h)), label)
                labels.append(str(label))
        return labels

    def mismatch_paint(self):
        """Read the actual per-place underline in the Your board row."""
        return tuple(self.g.c.screen.get_at((table.CASE_PANEL.centerx + dx, 558)) == pg.Color(RED)
                     for dx in (-43, 43))

    def test_two_crate_preview_marks_the_two_crossed_lamps_and_leaves_the_board_intact(self):
        plan = BUILDS[table.CARGO_COUNT].replace("X L0, P L1", "X L1, P L0")
        self.enter(plan)
        before = self.stable_board()
        self.assertIn("Live row  00", self.draw())
        self.hover(3)
        labels = self.draw()
        for label in ("Preview row  11", "A = 1", "B = 1", "2 crates to count", "L1 · Twos",
                      "L0 · Ones", "Both places differ"):
            self.assertIn(label, labels)
        self.assertEqual(self.mismatch_paint(), (True, True))
        self.assertEqual(self.stable_board(), before)
        self.player.meter_key(pg.K_UP)
        self.assertIn("Preview row  10", self.draw())
        self.assertEqual(self.stable_board(), before)
        self.player.meter_key(pg.K_KP_ENTER)
        self.assertEqual((self.g.mode, self.g.live.inputs, self.g.live.actual), ("play", "10", "10"))
        self.assertEqual(self.g.snapshot(), before[0])

    def test_single_wrong_place_preserves_the_matching_lamp(self):
        # B drives the Ones lamp directly. The Twos lamp still uses A AND B.
        plan = "A X1 P1, B X2 P2 L0, P L1, K0 R1, R2 -, K1 U1, U2 -"
        self.enter(plan, steady=True)
        self.hover(2)
        self.assertEqual((self.g.circuit.rows[2].target, self.g.circuit.rows[2].actual), ("01", "00"))
        self.assertIn("L0 differs", self.draw())
        self.assertEqual(self.mismatch_paint(), (False, True))

    def test_an_open_or_unsafe_lamp_is_never_reported_as_a_zero(self):
        valid = BUILDS[table.CARGO_COUNT]
        for plan, symbol, verdict in (
            (valid.replace("X L0, ", ""), "?", "Unknown signal"),
            (valid.replace("K0 R1, R2 -", "K0 -"), "!", "Unsafe lamp"),
        ):
            with self.subTest(symbol=symbol):
                self.enter(plan, steady=True)
                before = self.stable_board()
                self.hover(1)
                self.assertEqual(self.g.circuit.rows[1].actual, f"0{symbol}")
                labels = self.draw()
                self.assertIn(verdict, labels)
                self.assertIn(symbol, labels)
                self.assertEqual(self.mismatch_paint(), (False, True))
                self.assertEqual(self.stable_board(), before)

    def test_alternate_solution_animates_only_when_enabled_and_sweeps_without_setting_switches(self):
        plan = "A P2 X2, B P1 X1, R2 L0, X R1, K0 -, U2 L1, P U1, K1 -"
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.enter(plan, steady=steady, alternate=True)
                before = self.stable_board()
                self.draw()
                self.hover(3)
                self.assertIn("Both places match", self.draw())
                pixels = pg.image.tobytes(self.g.c.screen.subsurface(table.CASE_PANEL), "RGB")
                self.draw(.81)
                settled = pg.image.tobytes(self.g.c.screen.subsurface(table.CASE_PANEL), "RGB")
                self.assertEqual(pixels == settled, steady)
                self.player.meter_key(pg.K_SPACE)
                labels = self.draw(.39)
                if not steady:
                    self.assertIn("Testing 01", labels)
                self.draw(2)
                self.assertEqual(self.g.tested_cases, 4)
                self.assertEqual(self.stable_board(), before)
                self.player.click(self.rows[3].center)
                self.assertEqual((self.g.mode, self.g.live.inputs, self.g.live.actual), ("play", "11", "10"))
                self.assertEqual(self.g.snapshot(), before[0])
