"""Mistakes should teach the player without marking the wrong measurement correct."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from battery_quest.common.wiring import hole
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.bench_session import Experiment
from battery_quest.meter_bay.meter_bay import scores


def probe_pair(session, pair):
    """Place red then black on the two named bench pads."""
    for name in pair:
        session.probe(pad(name))


class ExperimentTests(unittest.TestCase):
    """Check the lab sequence from probe placement to recorded answers."""

    def test_closed_current_link_and_unsafe_pair_do_not_get_a_landing_ring(self):
        """Suppress probe targets until the ammeter can safely bridge a gap."""
        s = Experiment(11)
        probe_pair(s, "+-")
        s.select("mA")
        self.assertIsNone(s.red)
        self.assertIsNone(s.black)
        self.assertIn("lifts the tips", s.message)
        s.link()
        probe_pair(s, "+A")
        s.move_tip("red")
        self.assertIsNone(s.next_pad())
        s.power()
        self.assertFalse(s.powered)
        self.assertIn("Open the link", s.message)

    def test_single_tip_resistance_guide_accepts_a_reversed_parallel_branch(self):
        """Guide the second tip from the opposite end of a parallel network."""
        s = Experiment(8)
        s.power()
        s.select("Ω")
        probe_pair(s, "EB")
        s.hint()
        s.move_tip("black")
        self.assertEqual(s.next_pad(), "A")
        s.probe(pad("D"))
        s.log()
        self.assertEqual(s.history, ["500.00 Ω"])
        self.assertEqual(s.hints, 1)

    def test_guided_resistance_follows_the_red_net_even_across_a_jumper(self):
        """Resolve equivalent red contacts before recommending the black probe."""
        for number, red, black in ((6, "A", "B"), (6, "B", "A"), (8, "E", "A"), (9, "F", "B")):
            with self.subTest(lab=number, start=red):
                s = Experiment(number)
                s.power()
                s.select("Ω")
                s.probe(pad(red))
                if number != 6:
                    self.assertIsNone(s.next_pad())
                    s.hint()
                    self.assertIn(f"black to {black}", s.message)
                self.assertEqual(s.next_pad(), black)
                s.probe(pad(black))
                self.assertIsNone(s.next_pad())
                s.log()
                self.assertTrue(s.logged)

    def test_guide_never_highlights_red_again_on_signed_or_incomplete_setups(self):
        """Avoid directing the black tip back to a misplaced red probe."""
        for n, mode, first in ((1, "V", "-"), (11, "mA", "A"), (16, "Scope", "-")):
            s = Experiment(n)
            s.select(mode)
            s.probe(pad(first))
            self.assertIsNone(s.next_pad())
            self.assertIn("Clear tips", s.probe_prompt())
        s = Experiment(11)
        s.select("mA")
        s.link()
        s.probe(pad("+"))
        self.assertIsNone(s.next_pad())
        self.assertIn("open the link", s.probe_prompt())
        s.link()
        self.assertEqual(s.next_pad(), "A")

    def test_voltage_hint_recovers_from_a_powered_ammeter_at_the_return_link(self):
        """Guide the user from a live current setup back to a closed voltage loop."""
        s = Experiment(13)
        s.power()
        s.link()
        s.select("mA")
        probe_pair(s, "C-")
        s.power()
        self.assertTrue(s.powered)
        s.hint()
        self.assertIn("Turn power off. Choose V. Close the link. Turn power on.", s.message)
        s.power()
        s.select("V")
        s.link()
        s.power()
        probe_pair(s, "AC")
        s.log()
        self.assertEqual(s.history, ["5.00 V"])
        self.assertEqual(s.hints, 1)

    def test_equivalent_holes_but_not_equal_values(self):
        """Require the target nets even when a different pair reads the same voltage."""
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
        """Reject reversed and floating probes before logging a positive voltage."""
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
        """Require power off and accept either probe polarity for resistance."""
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
        """Require series insertion and the requested current direction before logging."""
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
        """Require a closed return path before accepting a voltage reading."""
        s = Experiment(13)
        s.power()
        s.link()
        s.power()
        probe_pair(s, "AC")
        s.log()
        self.assertFalse(s.logged)
        self.assertIn("close", s.message)

    def test_scope_ground_hold_and_timebase(self):
        """Check scope availability, grounding, frozen controls and time-base changes."""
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
        """Charge repeated hints only once for each measurement."""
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
        """Tailor scope instructions to the active instrument and trace state."""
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
        # Fix the generator first. Choosing the correct time base is the student's task.
        self.assertIn("generator", s.message)
        self.assertNotIn("ms/div", s.message)
        self.assertIn("2,000 Hz", s.message)
        self.assertEqual(s.hints, 1)

    def test_unlocks_require_valid_contiguous_scores(self):
        """Ignore invalid ratings and stop unlocking labs at the first score gap."""
        with TemporaryDirectory() as folder:
            path = Path(folder) / "scores.json"
            for data in ("not json", "[]", '{"1":true}', '{"1":4}', '{"3":3}'):
                path.write_text(data)
                self.assertEqual(scores(path), {})
            path.write_text(json.dumps({1: 3, 2: 1, 4: 3}))
            self.assertEqual(scores(path), {1: 3, 2: 1})
