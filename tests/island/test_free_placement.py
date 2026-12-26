"""Exercise free breadboard placement through the hole grid, editor and saved builds."""

import unittest

import pygame as pg

from battery_quest.common.wiring import allowed_rows, hole, strip, valid_hole
from battery_quest.island import island_board as board
from battery_quest.island.island_circuit import bay, module_holes
from battery_quest.island.island_drafts import Drafts, valid_slots
from battery_quest.island.island_editor import ROTATE_RESISTOR
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.sandbox import sandbox_library, sandbox_save
from battery_quest.sandbox.sandbox_circuit import CATALOG, make_level
from tests.island import test_campaign as play


class PlacementGeometry(unittest.TestCase):
    """Keep snapping, collision checks and disk validation in agreement."""

    def test_mounted_fixture_art_grows_toward_the_trench_without_covering_contacts(self):
        buoy = ALL_LEVELS[4].modules[0]
        for column in (1, 12, 28):
            for row in range(10):
                with self.subTest(column=column, row=row):
                    anchor = (1, column, row)
                    part = buoy, anchor
                    physical, *pads = board.footprint(*part)
                    art = board.fixture_areas((part,)).get(part)
                    if not 3 <= row <= 6:
                        self.assertIsNone(art)
                        continue
                    self.assertTrue(art.contains(physical))
                    self.assertGreater(art.w, physical.w)
                    self.assertGreater(art.h, physical.h)
                    self.assertEqual(art.top if row < 5 else art.bottom, physical.top if row < 5 else physical.bottom)
                    self.assertTrue(board.BOARD.contains(art))
                    self.assertEqual(art.collidelist(pads), -1)
                    for h in board.CONTACTS:
                        center = board.point(h)
                        if not physical.collidepoint(center):
                            self.assertFalse(art.colliderect(pg.Rect(center, (1, 1)).inflate(12, 12)))

    def test_fixture_art_does_not_claim_space_from_a_legal_neighbor(self):
        red, _, green, _ = ALL_LEVELS[4].modules
        above, below = (0, 12, 3), (0, 12, 5)
        self.assertIsNone(board.obstruction(green, below, (red,), (above,)))
        separately = board.fixture_areas(((red, above),))
        self.assertIn((red, above), separately)
        crowded = board.fixture_areas(((red, above), (green, below)))
        self.assertNotIn((red, above), crowded)
        physical, *pads = board.footprint(red, above)
        self.assertEqual(board.installed(((red, above), (green, below)))[red, above], (physical, *pads))

    def test_every_anchor_is_reachable_by_pointer(self):
        """Check both edges and every terminal row for all trainer and sandbox packages."""
        modules = {part for level in ALL_LEVELS for part in level.modules} | set(
            CATALOG.values()
        )
        for part in modules:
            with self.subTest(part=part):
                slots = list(board.positions(part, 1))
                rows = {bay(slot)[2] for slot in slots}
                expected = {3} if len(part.pins) == 8 else set(range(10))
                if part.is_controller:
                    expected = set(allowed_rows("nano"))
                self.assertEqual(rows, expected)
                self.assertEqual(len(slots), len(set(slots)))
                for slot in slots:
                    self.assertTrue(board.in_bounds(part, slot, 2))
                    for center in (
                        board.block(slot).center,
                        board.part_body(part, slot).center,
                    ):
                        self.assertEqual(board.slot_at(center, 1, part), slot)
                    pins = module_holes(part, slot)
                    self.assertTrue(
                        all(
                            valid_hole(h) and h[1] == 1 and 0 <= h[3] < 10 for h in pins
                        )
                    )
                    self.assertEqual(len(set(pins)), len(part.terminals))
                    if len(pins) == 8:
                        self.assertEqual({h[3] for h in pins}, {3, 6})

    def test_vertical_resistors_use_one_column_with_real_strip_connections(self):
        """Match each rotated preview to valid pins, including both sides of the gap."""
        level = make_level(["r330", "red"])
        resistor, led = level.modules
        slots = tuple(board.positions(resistor, 1, vertical=True))
        self.assertEqual(len(slots), 180)
        for slot in slots:
            self.assertTrue(board.in_bounds(resistor, slot, 2))
            self.assertEqual(board.slot_at(board.block(slot).center, 1, resistor, vertical=True), slot)
            first, last = module_holes(resistor, slot)
            self.assertEqual(first[2], last[2])
            self.assertEqual(last[3] - first[3], 4)
        shared = module_holes(resistor, (0, 8, 0, 1))
        separated = module_holes(resistor, (0, 8, 2, 1))
        self.assertEqual(strip(shared[0]), strip(shared[1]))
        self.assertNotEqual(strip(separated[0]), strip(separated[1]))
        self.assertFalse(board.in_bounds(led, (0, 8, 2, 1), 1))
        self.assertFalse(board.in_bounds(resistor, (0, 8, 6, 1), 1))
        self.assertFalse(valid_slots(level, [[0, 8, 2, 1], [0, 8, 2]], 1))
        pair = make_level(["r330", "r330"])
        self.assertTrue(valid_slots(pair, [[0, 8, 2, 1], [0, 9, 2, 1]], 1))

    def test_save_validation_accepts_shared_strips_and_rejects_overlap(self):
        """Allow shared columns on independent rows and pages, preserving legacy positions."""
        level = make_level(["red", "blue"])
        first = [0, 10, 0]
        self.assertTrue(valid_slots(level, [1, 7], 1))
        self.assertTrue(valid_slots(level, [first, [0, 10, 3]], 1))
        self.assertTrue(valid_slots(level, [first, [1, 10, 0]], 2))
        for other in (
            [0, 12, 0],
            [0, 10, 1],
            [0, 11, 0],
            [0, 29, 9],
            [0, 0, 0],
            [0, 10, -1],
            [0, 10, 10],
            [1, 10, 0],
            [0, True, 3],
            [0],
            False,
            -1,
        ):
            with self.subTest(other=other):
                self.assertFalse(valid_slots(level, [first, other], 1))
        self.assertIsNone(
            board.slot_at(board.point(hole(0, 8, -1)), 0, level.modules[0])
        )


class FreePlacementChecks(unittest.TestCase):
    """Drive the same Pygame mouse gestures as a player on the board."""

    @classmethod
    def setUpClass(cls):
        """Use the campaign test display with an isolated progress directory per test."""
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        """Launch a clean workbench and register its temporary directory for cleanup."""
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()

    def test_two_jumpers_switch_and_shared_strips_survive_reopening(self):
        """Open and restore a working switch loop with two joints made by the board."""
        t = self.player
        g = t.g
        g.begin(3)
        slots = [(0, 8, 0), (0, 11, 3), (0, 14, 0)]
        for i, slot in enumerate(slots):
            t.click(board.card(g, i).center)
            t.click(board.block(slot).center)
        self.assertEqual(g.slots, slots)
        self.assertEqual(strip(g.pins["S2"]), strip(g.pins["R1"]))
        self.assertEqual(strip(g.pins["R2"]), strip(g.pins["A"]))
        for pin in ("+", "S1", "K", "-"):
            t.click(board.point(g.pins[pin]))
        self.assertTrue(g.is_lit("A"))
        t.click_switch(g)
        self.assertFalse(g.is_lit("A"))
        before = g.pins.copy()
        g.drafts.save(g)
        g.begin(3)
        self.assertTrue(Drafts(g.drafts.path).restore(g))
        self.assertEqual(g.slots, slots)
        self.assertEqual(g.pins, before)
        self.assertTrue(g.switch_open)
        t.click_switch(g)
        self.assertTrue(g.is_lit("A"))

    def test_rotated_resistor_is_wirable_undoable_and_saved(self):
        """Rotate a resistor with either control and check a circuit across the gap."""
        t = self.player
        g = t.g
        g.begin(1)
        horizontal, vertical = (0, 8, 0), (0, 8, 2, 1)
        t.click(board.card(g, 0).center)
        t.click(board.block((0, 19, 2)).center)
        t.click(board.card(g, 1).center)
        before = g.snapshot()
        t.click(ROTATE_RESISTOR.center)
        self.assertEqual(g.snapshot(), before)
        t.click(board.block(vertical).center)
        self.assertEqual(g.slots[1], vertical)
        self.assertEqual(g.pins["R1"], hole(0, 8, 2))
        self.assertEqual(g.pins["R2"], hole(0, 8, 6))

        t.click(board.body(g, 1).center)
        t.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_r, mod=0))
        t.click(board.block(horizontal).center)
        self.assertEqual(g.slots[1], horizontal)
        t.click((52, 641))
        self.assertEqual(g.slots[1], vertical)
        t.click((130, 641))
        self.assertEqual(g.slots[1], horizontal)
        t.click((52, 641))

        for pair in (("+", "A"), ("K", "R1"), ("R2", "-")):
            for pin in pair:
                t.click(board.point(g.pins[pin]))
        self.assertTrue(g.is_lit("A"), g.circuit.error)
        before = g.snapshot()
        g.drafts.save(g)
        g.begin(1)
        self.assertTrue(Drafts(g.drafts.path).restore(g))
        self.assertEqual(g.snapshot(), before)
        self.assertEqual(g.slots[1], vertical)
        t.check_circuit()
        self.assertEqual(g.mode, "win", g.message)

    def test_sandbox_rotates_during_drag_and_swaps_on_the_same_pins(self):
        """Use the keyboard with the mouse held, then replace the rotated resistor."""
        t = self.player
        s = t.open_sandbox()
        slot = (0, 9, 3, 1)
        start = sandbox_library.card("r330").center
        end = board.block(slot).center
        t.app.event(pg.event.Event(pg.MOUSEMOTION, pos=start, rel=(0, 0), buttons=(0, 0, 0)))
        t.app.draw()
        t.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=start, button=1))
        t.app.event(pg.event.Event(pg.MOUSEMOTION, pos=end, rel=(0, 0), buttons=(1, 0, 0)))
        t.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_r, mod=0))
        self.assertEqual(s.drop_at(s.pointer), slot)
        t.app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=end, button=1))
        self.assertEqual(s.slots, [slot])

        pins = s.pins.copy()
        t.click(sandbox_library.card("r680").center)
        t.click(board.body(s, 0).center)
        self.assertEqual(s.keys, ["r680"])
        self.assertEqual(s.pins, pins)
        self.assertEqual(sandbox_save.load(s.path)["slots"], [slot])

    def test_more_than_twelve_parts_on_one_board(self):
        """Pack LEDs into each bank, then undo, redo and recover a saved free build."""
        t = self.player
        s = t.open_sandbox()
        slots = [(0, col, row) for row in (1, 8) for col in range(1, 29, 4)]
        for slot in slots:
            t.click(sandbox_library.card("red").center)
            t.click(board.block(slot).center)
        self.assertEqual(s.slots, slots)
        s.history()
        self.assertEqual(s.slots, slots[:-1])
        s.history(True)
        s.autosave()
        self.assertEqual(sandbox_save.load(s.path)["slots"], slots)
        self.assertEqual(s.pages, 1)

    def test_preview_matches_installed_pin_numbers_for_swaps_and_new_parts(self):
        """Keep the same labels before and after a drop, even on another board."""
        t = self.player
        s = t.open_sandbox()
        pos = board.block((0, 13, 2)).center
        t.click(sandbox_library.card("red").center)
        t.click(pos)
        t.click(sandbox_library.card("blue").center)
        s.pointer = pos
        self.assertEqual(s.preview_part().pins, ("A1", "K1"))
        t.click(pos)
        self.assertEqual(s.keys, ["blue"])
        s.set_page(1)
        t.click(sandbox_library.card("green").center)
        s.pointer = pos
        self.assertEqual(s.preview_part().pins, ("A2", "K2"))
        t.click(pos)
        self.assertEqual(s.slots, [(0, 13, 2), (1, 13, 2)])
        self.assertEqual(s.pins["A2"], hole(1, 12, 2))

    def test_auto_placement_can_find_space_between_presets(self):
        """Keep a manual layout intact when occupied strips exclude all default LED spots."""
        g = self.player.g
        g.begin(1)
        g.slots[1] = (0, 8, 0)
        g.update()
        for slot in board.slots(0):
            h = module_holes(g.level.modules[0], slot)[0]
            g.wires[g.pins["+"], h] = "Auto"
        g.place_all()
        self.assertEqual(g.slots[1], (0, 8, 0))
        self.assertIsNotNone(g.slots[0])
        self.assertNotIn(g.slots[0], board.slots(0))
        used = {strip(h) for wire in g.wires for h in wire}
        self.assertTrue(used.isdisjoint({strip(g.pins["A"]), strip(g.pins["K"])}))
