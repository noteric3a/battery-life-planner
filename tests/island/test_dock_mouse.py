"""Mouse-only recovery during the guided dock build."""

import unittest

from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, normalized_wire, strip
from battery_quest.island.island_board import block, card, contact, point, target_at
from battery_quest.island.island_tutorial import shown_loop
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
        self.player = session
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

    def test_dock_picture_follows_either_first_part_and_the_exact_conflicting_pin(self):
        g = self.g
        self.click(block(8).center)
        self.click((1100, 740))
        self.click((1100, 740))
        self.click(point(g.pins["+"]))
        original = g.snapshot()

        def hover(pin):
            self.player.app.event(play.pg.event.Event(play.pg.MOUSEMOTION, pos=point(g.pins[pin])))
            self.player.app.draw()
            return g.dock.next_step()

        for pin in ("A", "R2", "R1"):
            step = hover(pin)
            self.assertEqual(step.link, ("+", pin))
            self.assertFalse(step.conflict)
            self.assertEqual(shown_loop(g, step)[0][0], step.link)
        for pin in ("-", "K"):
            step = hover(pin)
            self.assertEqual(step.conflict, pin)
            self.assertEqual(step.link, ("+", "R1"))
        self.assertEqual(g.snapshot(), original)
        self.click(point(g.pins["R1"]))
        self.click(point(g.pins["R2"]))
        step = hover("R1")
        self.assertEqual(step.conflict, "R1")
        self.assertIn("skip the resistor", step.why)
        self.assertEqual(len(shown_loop(g, step)[1]), 2)

    def test_dock_diagram_locates_the_other_board_and_retains_the_loose_jumper(self):
        g = self.g
        self.click((905, 641))
        self.click(block(8).center)
        self.click((1100, 740))
        self.click((1100, 740))
        self.assertEqual(g.pins["A"][1], 1)
        for i, (pin, x) in enumerate(zip(("+", "R1", "R2", "A", "K", "-"),
                                          (974, 1019, 1078, 1123, 1182, 1227), strict=True)):
            before = g.start, g.wires.copy(), g.slots.copy(), len(g.past)
            self.click((x, 302))
            self.assertEqual((g.start, g.wires, g.slots, len(g.past)), before)
            self.assertEqual(g.page, g.pins[pin][1])
            self.assertGreater(g.view.zoom, 1.8)
            self.assertTrue(g.view.crop.contains(play.pg.Rect(point(g.pins[pin]), (1, 1)).inflate(24, 24)))
            self.click(g.view.screen(point(g.pins[pin])))
            self.assertEqual(len(g.wires), (i + 1) // 2)
        self.assertTrue(g.ready)
        self.assertFalse(shown_loop(g, g.dock.next_step())[1])
        self.click((51, 641))
        self.assertEqual(shown_loop(g, g.dock.next_step())[1], (("K", "-"),))

    def test_shared_strip_counts_as_a_link_and_no_wire_is_drawn_in_its_place(self):
        g = self.g
        self.click(block((0, 15, 0)).center)
        self.click((1100, 740))
        self.click((1100, 740))
        step = g.dock.next_step()
        plan, missing = shown_loop(g, step)
        self.assertEqual(plan[1], ("R2", "A"))
        self.assertEqual(missing, (("+", "R1"), ("K", "-")))
        self.assertFalse(g.wires)
        g.c.reduced_motion = True
        frames = []
        for delay in (.07, .49, .84):
            self.player.app.advance(delay)
            self.player.app.draw()
            surface = self.player.surface.subsurface((954, 233, 294, 119))
            frames.append(play.pg.image.tobytes(surface, "RGB"))
        self.assertEqual(len(set(frames)), 1)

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

    def test_spare_strip_can_start_the_first_wire(self):
        g = self.g
        self.click(block(8).center)
        self.click((1100, 740))  # Skip Undo practice.
        self.click((1100, 740))  # Skip strip tracing.
        spare = hole(0, 16, 7)
        neighbor = hole(0, 16, 8)
        self.assertEqual(strip(spare), strip(neighbor))
        self.click(point(spare))
        self.assertEqual(g.start, spare)
        self.assertFalse(g.wires)
        self.assertIn("second pin or hole to connect", g.dock.next_step().action)
        self.click(point(g.pins["+"]))
        self.assertIn(normalized_wire(spare, g.pins["+"]), g.wires)
        self.click(point(neighbor))
        for pin in ("R1", "R2", "A", "K", "-"):
            self.click(point(g.pins[pin]))
        self.assertTrue(g.ready and g.is_lit("A"))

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
        self.assertIn("Check circuit", step.action)
        self.assertIn("R1 and K", step.why)
        self.click((52, 641))
        for pin in ("+", "A", "R2", "-"):
            self.assertEqual(g.dock.next_step().pin, pin)
            self.click(point(g.pins[pin]))
        self.assertTrue(g.ready and g.is_lit("A"))

    def test_check_during_undo_redo_and_tracing_keeps_the_current_step_visible(self):
        """Checking halfway through practice must not send players back to the library or a stale pin."""
        g = self.g
        self.click(block(8).center)
        for coord, name in (((52, 641), "Undo"), ((132, 641), "Redo")):
            before = g.snapshot()
            self.player.check_circuit()
            self.assertEqual(g.snapshot(), before)
            step = g.dock.next_step()
            self.assertIn(name, step.action)
            self.assertTrue(step.focus.collidepoint(coord))
            self.assertIsNone(g.indication)
            self.click(coord)
        self.player.check_circuit()
        self.assertEqual(g.tutorial_targets(), {strip(g.pins["R1"])})
        self.player.app.event(play.pg.event.Event(play.pg.MOUSEMOTION, pos=point(g.pins["R1"])))
        self.assertEqual(g.tutorial_targets(), {strip(g.pins["+"])})
        self.assertFalse(g.alert or g.indication or g.message)
        self.assertFalse(g.wires or g.hints)

    def test_setup_and_vertical_resistor_recovery(self):
        """Release an early loose lead and fix a resistor whose legs share a clip."""
        g = self.g
        self.click(block(8).center, 3)
        self.click(point(g.pins["+"]))
        self.assertTrue(g.dock.next_step().focus.collidepoint(52, 641))
        self.click((52, 641))
        self.assertIsNone(g.start)
        self.click(card(g, 0).center)
        self.player.app.event(play.pg.event.Event(play.pg.KEYDOWN, key=play.pg.K_r, mod=0))
        self.click(block((0, 3, 0, 1)).center)
        self.click(card(g, 1).center)
        self.click(block(8).center)
        self.click((1100, 740))
        self.click((1100, 740))
        self.assertIn("center gap", g.dock.next_step().action)
        self.click(block((0, 3, 0, 1)).center)
        self.click(block((0, 3, 2, 1)).center)
        self.assertEqual(g.dock.next_step().pin, "+")

    def test_zoom_away_from_bad_wire_then_find_it_without_moving_shared_legs(self):
        g = self.g
        self.click(block((0, 15, 0)).center)
        self.click((1100, 740))
        self.click((1100, 740))
        for p in ("+", "K"):
            self.click(point(g.pins[p]))
        self.assertIn("Keep that connection", g.dock.next_step().why)
        self.player.check_circuit()
        self.assertIn(g.wire_marker, g.wires)
        before = g.snapshot()
        marker = g.indication[0]
        g.view.change(5, (880, 565))
        self.assertFalse(g.view.crop.collidepoint(marker))
        self.click((840, 108))
        self.assertTrue(g.view.crop.collidepoint(marker))
        self.assertEqual(g.snapshot(), before)
        for x, h in zip((1017, 1185), g.wire_marker, strict=True):
            self.click((x, 287))
            self.assertEqual(g.indication[0], point(h))
            self.assertTrue(g.view.crop.collidepoint(point(h)))
            self.assertEqual(g.snapshot(), before)
        self.click((830, 695))
        self.assertFalse(g.wires)
        self.assertEqual(g.slots, [2, (0, 15, 0)])
        self.click((830, 695))
        for p in ("+", "R1", "K", "-"):
            self.click(point(g.pins[p]))
        self.assertTrue(g.ready)
