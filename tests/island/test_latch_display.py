"""Keep the live input, last captured bit and clock status visibly distinct."""

import unittest
from unittest.mock import patch

from battery_quest.island import gate_display
from tests.island import test_gate_display as live_display

pg = live_display.pg


class LatchDisplayPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        live_display.GateDisplayTests.setUpClass()
        cls.addClassCleanup(live_display.GateDisplayTests.doClassCleanups)

    def setUp(self):
        self.route = live_display.GateDisplayTests()
        self.addCleanup(self.route.doCleanups)
        self.route.setUp()
        self.g = self.route.g

    def inspected(self, number):
        i, part, case = self.route.mounted(number, "D flip-flop")
        self.route.hover(case.center)
        self.route.frame(gate_display.PANEL, .45)
        self.assertEqual(self.g.inspected_gate, i)
        return part, case

    def readouts(self, age):
        with patch.object(gate_display, "center", wraps=gate_display.center) as draw:
            self.route.frame(gate_display.PANEL, age)
        return [call.args[1] for call in draw.call_args_list]

    def test_feedback_can_change_live_d_without_rewriting_the_sample_label(self):
        part, _ = self.inspected(41)
        before = self.readouts(.08)
        for label in ("Incoming", "D0 = 1", "Saved", "Q0 = 0", "Rising edge"):
            self.assertIn(label, before)
        self.route.key(pg.K_t)
        for elapsed in (.06, .65):
            after = self.readouts(elapsed)
            for label in ("D0 = 0", "Q0 = 1", "Sampled D0 = 1"):
                self.assertIn(label, after)
        self.assertEqual(gate_display.gate_values(self.g, part)[0], (0, 1))
        self.g.c.reduced_motion = True
        self.route.key(pg.K_t)
        after = self.readouts(.05)
        for label in ("D0 = 1", "Q0 = 0", "Sampled D0 = 0"):
            self.assertIn(label, after)
        first = self.route.frame(gate_display.PANEL, 0)
        self.assertEqual(first, self.route.frame(gate_display.PANEL, .5))

    def test_another_open_d_pauses_a_locally_valid_chip_without_any_capture(self):
        part, case = self.inspected(50)
        self.route.key(pg.K_1)
        self.assertEqual(gate_display.gate_values(self.g, part)[0], (1, 0))
        link = next(w for w in self.g.wires if self.g.pins["D1"] in w)
        self.g.remove(link)
        self.route.hover(case.center)
        self.route.frame(gate_display.PANEL, .43)
        before = self.g.bits.copy()
        self.route.key(pg.K_t)
        with patch.object(gate_display, "moving_bit", wraps=gate_display.moving_bit) as pulse:
            labels = self.readouts(.07)
        pulse.assert_not_called()
        self.assertIn("Clock paused", labels)
        self.assertIn("D0 = 1", labels)
        self.assertIn("Q0 = 0", labels)
        self.assertFalse(any(str(label).startswith("Sampled ") for label in labels))
        self.assertEqual(self.g.bits, before)
