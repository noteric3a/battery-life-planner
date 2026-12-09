"""Mouse-only recovery during the guided dock build."""

import unittest

import test_campaign as play
from island_board import block, card, contact, point, target_at
from wiring import TOP_MINUS, TOP_PLUS, hole, normalized_wire


class DockMouseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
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
        g = self.g
        g.begin(5)
        self.click((837, 35))
        for pin in ("+", "-"):
            self.click((34, point(g.pins[pin])[1]))
        self.assertEqual(g.manual_reading[0], 5)
        self.assertFalse(g.wires)
