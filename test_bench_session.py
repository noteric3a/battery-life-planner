"""Mistakes should teach the player without marking the wrong measurement correct."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from bench_board import pad
from bench_session import Experiment
from meter_bay import scores
from wiring import hole


def probe_pair(session, pair):
    for name in pair:
        session.probe(pad(name))


class ExperimentTests(unittest.TestCase):
    def test_equivalent_holes_but_not_equal_values(self):
        s = Experiment(3)
        # The upper resistor drops 2.5 V too, but is not the midpoint-to-ground pair.
        probe_pair(s, "AB")
        self.assertAlmostEqual(s.read().value, 2.5)
        s.log()
        self.assertFalse(s.logged)
        s.probe(hole(0, pad("B")[2], 4))
        s.probe(pad("C"))
        s.log()
        self.assertTrue(s.logged)

    def test_wrong_direction_and_floating_contact(self):
        s = Experiment(1)
        s.log()
        self.assertFalse(s.logged)
        s.probe(hole(0, 20, 5))
        s.probe(pad("-"))
        self.assertIn("Floating", s.read().error)
        probe_pair(s, "-+")
        s.log()
        self.assertIn("reversed", s.message)
        self.assertFalse(s.logged)
        s.swap()
        s.log()
        s.log()
        self.assertEqual(s.history, ["5.00 V"])
        self.assertEqual(s.hints, 0)

    def test_offline_resistance_accepts_either_orientation(self):
        s = Experiment(8)
        s.select("Ω")
        self.assertEqual(s.mode, "V")
        self.assertIn("off", s.message)
        s.power()
        s.select("Ω")
        s.power()
        self.assertFalse(s.powered)
        probe_pair(s, "ED")
        s.log()
        self.assertEqual(s.history, ["500.00 Ω"])

    def test_current_requires_a_safe_gap_and_is_signed(self):
        s = Experiment(12)
        s.link()
        self.assertTrue(s.linked)
        s.select("mA")
        self.assertEqual(s.mode, "V")
        s.power()
        s.select("mA")
        probe_pair(s, "+A")
        s.power()
        self.assertFalse(s.powered)
        s.link()
        probe_pair(s, "+-")
        s.power()
        self.assertIn("Short", s.message)
        self.assertFalse(s.powered)
        probe_pair(s, "A+")
        s.power()
        s.clear()
        self.assertAlmostEqual(s.read().value, -2.5)
        s.log()
        self.assertFalse(s.logged)
        s.power()
        s.swap()
        s.power()
        s.log()
        self.assertTrue(s.logged)

    def test_open_return_link_invalidates_voltage_measurement(self):
        s = Experiment(13)
        s.power()
        s.link()
        s.power()
        probe_pair(s, "AC")
        s.log()
        self.assertFalse(s.logged)
        self.assertIn("close", s.message)

    def test_scope_ground_hold_and_timebase(self):
        s = Experiment(15)
        s.select("Scope")
        self.assertEqual(s.mode, "V")
        s = Experiment(20)
        s.select("Scope")
        probe_pair(s, "BA")
        s.freeze()
        self.assertFalse(s.frozen)
        self.assertIn("ground", s.read().error)
        probe_pair(s, "B-")
        s.log()
        self.assertIn("ms/div", s.message)
        s.scale = 1
        s.log()
        self.assertIn("Freeze", s.message)
        s.freeze()
        before = s.read()
        for action in (s.clear, s.swap, s.power, s.generator, s.cycle_scale):
            action()
            self.assertEqual(s.read(), before)
        s.log()
        self.assertTrue(s.logged)
        s.advance()
        self.assertFalse(s.frozen)
        s.log()
        self.assertIn("2,000", s.message)
        self.assertFalse(s.logged)
        s.generator()
        self.assertLess(s.read().amplitude, before.amplitude)

    def test_hints_are_charged_once_per_task(self):
        s = Experiment(2)
        s.hint()
        s.hint()
        self.assertEqual(s.hints, 1)
        probe_pair(s, "AB")
        s.log()
        s.advance()
        s.hint()
        self.assertEqual(s.hints, 2)

    def test_scope_hint_accounts_for_frozen_trace_and_the_required_tool(self):
        s = Experiment(18)
        s.select("Scope")
        probe_pair(s, "A-")
        s.freeze()
        s.hint()
        self.assertIn("Resume", s.message)
        self.assertIn("Meter", s.message)
        s.freeze()
        s.select("V")
        s.log()
        self.assertTrue(s.logged)
        s = Experiment(20)
        s.select("Scope")
        probe_pair(s, "B-")
        s.scale = 1
        s.freeze()
        s.log()
        s.advance()
        s.freeze()
        s.log()
        self.assertIn("Resume", s.message)
        self.assertIn("2,000", s.message)
        s.hint()
        self.assertIn("Resume", s.message)
        self.assertIn("0.1 ms/div", s.message)
        self.assertIn("2,000 Hz", s.message)
        self.assertEqual(s.hints, 1)

    def test_unlocks_require_valid_contiguous_scores(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "scores.json"
            for data in ("not json", "[]", '{"1":true}', '{"1":4}', '{"3":3}'):
                path.write_text(data)
                self.assertEqual(scores(path), {})
            path.write_text(json.dumps({1: 3, 2: 1, 4: 3}))
            self.assertEqual(scores(path), {1: 3, 2: 1})
