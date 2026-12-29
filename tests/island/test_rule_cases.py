"""Exercise application feedback through real truth-table controls."""

import unittest
from unittest.mock import patch

from battery_quest.common.console import font
from battery_quest.island import island_table as table
from battery_quest.island.island_board import point
from tests.island import test_campaign as play
from tests.island.test_island import BUILDS, build
from tests.island.test_lagoon_levels import ALTERNATES

pg = play.pg


class RuleCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.app, self.g = self.player.app, self.player.g
        _, _, self.rows = table.table_layout(8)

    def open(self, level, plan, *, steady=False, feed=True):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
        self.g.begin(level)
        self.player.click((1171, 44))
        for wire in build(self.g.pins, plan, alternate=True, power_buttons=feed):
            for end in wire:
                self.player.click(point(end))
            self.assertIn(wire, self.g.wires)
        self.player.click(table.TABLE_BUTTON.center)
        self.assertEqual(self.g.mode, "table")
        self.card()

    def state(self):
        g = self.g
        return g.snapshot(), g.bits.copy(), tuple(g.past), g.stage, g.hints, g.best.copy()

    def card(self, delay=.06):
        self.app.advance(delay)
        with patch.object(table, "center", wraps=table.center) as labels:
            self.app.draw()
        shown = []
        for call in labels.call_args_list:
            _, label, pos, size, _, *style = call.args
            if table.CASE_PANEL.collidepoint(pos):
                bounds = pg.Rect((0, 0), font(size, bool(style and style[0])).size(str(label)))
                bounds.center = pos
                self.assertTrue(table.CASE_PANEL.contains(bounds), label)
                shown.append(str(label))
        return shown

    def hover(self, i):
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=self.rows[i].center, buttons=(0, 0, 0), rel=(0, 0)))
        return self.card()

    def test_birds_preview_and_sweep_show_only_current_case(self):
        for steady in (False, True):
            with self.subTest(reduced_motion=steady):
                self.open(37, ALTERNATES[37], steady=steady)
                before = self.state()
                labels = self.hover(3)
                self.assertIn("Preview  011", labels)
                self.assertIn("2 of 3 yes", labels)
                self.assertIn("Matches goal", labels)
                pixels = pg.image.tobytes(self.g.c.screen.subsurface(table.CASE_PANEL), "RGB")
                self.card(.81)
                settled = pg.image.tobytes(self.g.c.screen.subsurface(table.CASE_PANEL), "RGB")
                self.assertEqual(pixels == settled, steady)
                self.player.meter_key(pg.K_SPACE)
                labels = self.card(.39)
                if not steady:
                    self.assertIn("Testing  001", labels)
                    self.assertNotIn("2 of 3 yes", labels)
                self.card(3)
                self.assertEqual(self.g.tested_cases, 8)
                self.assertEqual(self.state(), before)
                self.player.click(self.rows[6].center)
                self.assertEqual((self.g.mode, self.g.live.inputs, self.g.live.actual), ("table", "110", "1"))

    def test_low_selected_route_and_wrong_unknown_or_unsafe_readings(self):
        plan = BUILDS[14]
        self.open(14, plan, steady=True)
        before = self.state()
        labels = self.hover(5)
        self.assertIn("C = 1 picks B", labels)
        self.assertEqual(labels.count("0"), 2)
        self.assertIn("Matches goal", labels)
        self.assertEqual(self.state(), before)
        for changed, feed, symbol, verdict in (
            (plan.replace("O L", "T L"), True, "0", "Lamp differs"),
            (plan.replace("O L, ", ""), True, "?", "L unknown"),
            (plan.replace("K R1, R2 -", "K -"), True, "!", "L unsafe"),
            (plan, False, "?", "L unknown"),
        ):
            with self.subTest(verdict=verdict, powered=feed):
                self.open(14, changed, steady=True, feed=feed)
                before = self.state()
                labels = self.hover(4)
                self.assertEqual((self.g.circuit.rows[4].target, self.g.circuit.rows[4].actual), ("1", symbol))
                self.assertIn("C = 0 picks A", labels)
                self.assertIn(verdict, labels)
                self.assertIn(symbol, labels)
                if not feed:
                    self.assertIn("No power at A B C", labels)
                self.assertEqual(self.state(), before)
                if not feed:
                    self.player.click(self.rows[7].center)
                    self.assertEqual((self.g.mode, self.g.live.inputs, self.g.live.actual), ("table", "111", "?"))
                    labels = self.card()
                    self.assertIn("Inputs set  111", labels)
                    self.assertIn("No power at A B C", labels)
                    self.assertIn("L unknown", labels)

    def test_recorder_uses_each_cases_motors_and_hides_untested_output(self):
        def outcomes(index):
            with patch.object(self.g.c, "text", wraps=self.g.c.text) as labels:
                self.app.draw()
            y = self.rows[index].centery - 10
            result = []
            for call in labels.call_args_list:
                if len(call.args) < 5:
                    continue
                label, x, top, size, _ = call.args[:5]
                if top == y and 630 <= x <= 840:
                    self.assertLessEqual(font(size).size(label)[0], call.kwargs["width"])
                    result.append(label)
            return result

        plan = BUILDS[30]
        for circuit, motors, quiet in (
            (plan, "Idle", "Recording"),
            (plan.replace("P L", "C L"), "Interference", "Recording"),
            (plan.replace("P L, ", ""), "No signal", "No signal"),
            (plan.replace("K R1, R2 -", "K -"), "No signal", "Fault"),
        ):
            with self.subTest(circuit=circuit):
                self.open(30, circuit, steady=True)
                before = self.state()
                self.assertEqual(self.g.live.inputs, "000")
                self.assertEqual(outcomes(5), ["Idle", motors])
                self.assertEqual(outcomes(3), ["Idle", motors])
                self.assertEqual(outcomes(1), ["Recording", quiet])
                self.assertEqual(self.state(), before)
                self.player.meter_key(pg.K_DOWN)
                self.assertEqual((self.g.test_focus, self.state()), (1, before))

        self.open(30, plan.replace("P L", "C L"))
        before = self.state()
        self.player.meter_key(pg.K_SPACE)
        self.assertEqual(outcomes(5), ["Idle"])
        self.app.advance(3)
        self.assertEqual(outcomes(5), ["Idle", "Interference"])
        self.assertEqual(self.state(), before)
