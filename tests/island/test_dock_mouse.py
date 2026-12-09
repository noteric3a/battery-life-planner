"""Mouse-only recovery during the guided dock build."""

import unittest

from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, normalized_wire
from battery_quest.island.island_board import block, card, contact, point, target_at
from tests.island import test_campaign as play


class DockMouseTests(unittest.TestCase):
    """Follow the dock tutorial with pointer input alone."""

    @classmethod
    def setUpClass(cls):
        """Share the campaign's mouse test display and register its cleanup."""
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        """Start the dock lesson with a component selected for placement."""
        session = play.CampaignChecks()
        self.addCleanup(session.doCleanups)
        session.setUp()
        self.g = session.g
        self.click = session.click
        self.g.begin(0)
        self.click(card(self.g, 0).center)
        self.click(block(2).center)
        self.click(card(self.g, 1).center)

    def test_cancel_conflicting_placement_and_loose_wire(self):
        """Recover from an occupied bay and a canceled jumper without moving either part."""
        g = self.g
        self.click(block(2).center)
        self.assertIsNotNone(g.indication)
        self.click(block(2).center, 3)
        self.assertEqual(g.slots, [2, None])
        self.assertIsNone(g.moving)
        self.click(card(g, 1).center)
        self.click(block(8).center)
        self.click((52, 641))  # Undo
        self.click((132, 641))  # Redo
        self.click(point(hole(0, 18, 0)))
        self.assertIn("Right-click", g.dock.next_step().action)
        self.click(point(g.pins["A"]), 3)
        self.assertIsNone(g.start)
        self.assertFalse(g.wires)
        self.assertEqual(g.slots, [2, 8])

    def test_body_miss_points_to_the_guided_pin_and_preserves_the_first_end(self):
        """Preserve the loose lead and guide a missed part click back to the target pin."""
        g = self.g
        self.click(block(8).center)
        self.click(point(g.pins["+"]))
        # Miss on the R2 side, then hit the LED body instead of the resistor.
        for pos in ((block(2).right - 10, block(2).centery), block(8).center):
            self.click(pos)
            self.assertEqual(g.start, g.pins["+"])
            self.assertEqual(g.indication[0], point(g.pins["R1"]))
        self.click(g.indication[0])
        self.assertIn(normalized_wire(g.pins["+"], g.pins["R1"]), g.wires)
        self.assertIsNone(g.indication)
        self.assertEqual(g.dock.next_step().pin, "R2")

    def test_supply_terminals_start_and_finish_jumpers_on_real_rail_holes(self):
        """Resolve clicks on the supply symbols to physical holes at either jumper end."""
        g = self.g
        self.click(block(8).center)
        self.click((1100, 740))  # Skip undo practice and tracing.
        self.click((1100, 740))
        self.assertIn("hole on the top red", g.dock.next_step().action)
        plus, minus = ((34, point(g.pins[p])[1]) for p in ("+", "-"))
        for pos, rail in ((plus, TOP_PLUS), (minus, TOP_MINUS)):
            self.assertEqual(target_at(g, pos), (hole(0, 0, rail), None))
            self.assertIsNone(contact(pos, 1))
        self.click(plus)
        self.assertEqual(g.start, hole(0, 0, TOP_PLUS))
        for pin in ("R1", "R2", "A", "K"):
            self.click(point(g.pins[pin]))
        self.assertIn("hole on the top blue", g.dock.next_step().action)
        self.click(minus)
        self.assertTrue(g.ready and g.is_lit("A"))
        self.assertEqual(len(g.wires), 3)

    def test_hand_meter_reads_the_supply_terminals_without_adding_wires(self):
        """Touch both supply symbols with the meter while leaving the wiring unchanged."""
        g = self.g
        g.begin(5)
        self.click((837, 35))
        for pin in ("+", "-"):
            self.click((34, point(g.pins[pin])[1]))
        self.assertEqual(g.manual_reading[0], 5)
        self.assertFalse(g.wires)

    def test_shared_strip_replaces_one_wire_and_survives_undo(self):
        """Use an unsuggested placement to join R2 directly to the LED's anode."""
        g = self.g
        spot = (0, 15, 0)
        self.assertNotEqual(g.dock.next_step().focus, block(spot))
        self.click(block(spot).center)
        self.assertEqual(g.slots, [2, spot])
        self.click((52, 641))
        self.assertIsNone(g.slots[1])
        self.click((132, 641))
        step = g.dock.next_step()
        self.assertEqual((step.number, step.pin), (4, "R2"))
        self.assertIn("R2 and A", step.why)
        self.click(point(g.pins["R2"]))
        self.assertTrue(g.dock.traced)
        self.click(point(g.pins["R2"]), 3)  # Cancel the loose lead after tracing.
        for pin in ("+", "R1", "K", "-"):
            self.assertEqual(g.dock.next_step().pin, pin)
            self.click(point(g.pins[pin]))
        self.assertEqual(len(g.wires), 2)
        self.assertTrue(g.ready and g.is_lit("A"))
        self.click((52, 641))
        self.assertEqual(g.dock.next_step().pin, "K")
        self.click((132, 641))
        self.assertEqual(g.dock.next_step().number, 6)

    def test_conflicting_wire_on_shared_strip_has_a_way_back(self):
        """Recover from wiring a shared cathode to ground, then finish LED first."""
        g = self.g
        self.click(block((0, 9, 0)).center)
        self.click((1100, 740))
        self.click((1100, 740))
        self.assertIn("R1 and K", g.dock.next_step().why)
        for pin in ("K", "-"):
            self.click(point(g.pins[pin]))
        step = g.dock.next_step()
        self.assertIn("move the LED", step.action)
        self.assertIn("R1 and K", step.why)
        self.click((52, 641))
        for pin in ("+", "A", "R2", "-"):
            self.assertEqual(g.dock.next_step().pin, pin)
            self.click(point(g.pins[pin]))
        self.assertTrue(g.ready and g.is_lit("A"))
