"""Compare the player's lamp preview with a disconnected resistor on a real board."""

import unittest
from itertools import combinations, permutations
from unittest.mock import patch

import pygame as pg

from battery_quest.common.wiring import hole, normalized_wire, strip
from battery_quest.island import fork_hint_view, optical_bench
from battery_quest.island.island_board import point
from battery_quest.island.island_branches import (
    BACK, EXPLORE, RESTORE, THREE, TOGGLE, BuoyBanks, branch_picture, buoy_split, first_path, insertion_wire,
    last_series_gap, pier_gap, pier_links, pier_wire_conflict, safe_passage_preview, series_reading,
)
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_editor import MOVE_MARKED
from battery_quest.island.island_guide import LESSON_BACK, LESSON_NEXT, PIER_SWITCHES
from battery_quest.island.island_hint import HELP_BUTTON, REVIEW
from battery_quest.island.island_lab_view import REEF_BRANCH, REEF_LINK
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_parts import icon_state, pixel_part
from tests.island import test_campaign as play
from tests.island.test_island import build


class LampPaths(unittest.TestCase):
    def circuit(self, number, plan, alternate=False):
        lesson = ALL_LEVELS[number]
        pins = pin_holes(lesson, range(len(lesson.modules)))
        return Circuit(lesson, pins, build(pins, plan, alternate))

    def compare_breaks(self, circuit, diagram):
        """A physically absent resistor must give the same lamp states as a preview break."""
        parts = [p for p in circuit.parts if p.ohms]
        for count in range(len(parts) + 1):
            for broken in combinations(parts, count):
                pins = circuit.pins.copy()
                for part in broken:
                    for pin in part.pins:
                        del pins[pin]
                disconnected = Circuit(circuit.lesson, pins, circuit.wires)
                live = diagram.conducting(set(broken))
                self.assertEqual(disconnected.lit, {
                    p.pins[0] for lane, on in zip(diagram.lanes, live, strict=True)
                    if on for p in diagram.before + lane + diagram.after if p.led
                })

    def test_every_accepted_series_and_parallel_layout(self):
        for n, label in ((1, "330 Ω"), (2, "320 Ω"), (4, "2 paths"), (6, "340 Ω"), (21, "419.73 Ω")):
            for groups in ALL_LEVELS[n].networks:
                plan = ", ".join(" ".join(group) for group in groups)
                for alternate in (False, True):
                    with self.subTest(level=n, plan=plan, alternate=alternate):
                        circuit = self.circuit(n, plan, alternate)
                        self.assertFalse(circuit.error)
                        diagram, goal = branch_picture(n, circuit)
                        self.assertIsNone(goal)
                        self.assertEqual(diagram.caption(n), label)
                        self.compare_breaks(circuit, diagram)

    def test_shared_resistor_pair_keeps_both_buoys_lit_after_either_break(self):
        for plan in (
            "+ R1 T1, R2 T2 A1 A2, K1 K2 -",
            "+ A1 A2, K1 K2 R2 T1, R1 T2 -",
        ):
            for alternate in (False, True):
                with self.subTest(plan=plan, alternate=alternate):
                    circuit = self.circuit(4, plan, alternate)
                    self.assertTrue(circuit.error)
                    self.assertFalse(circuit.bare_leds)
                    diagram, goal = branch_picture(4, circuit)
                    self.assertIsInstance(diagram, BuoyBanks)
                    self.assertIsNone(goal)
                    parts = tuple(part for part in circuit.parts if part.ohms)
                    for broken in (set(), {parts[0]}, {parts[1]}, set(parts)):
                        open_pins = {pin for part in broken for pin in part.pins}
                        pins = {pin: pad for pin, pad in circuit.pins.items() if pin not in open_pins}
                        remaining = Circuit(circuit.lesson, pins, circuit.wires)
                        self.assertEqual(remaining.lit, {"A1", "A2"} if len(broken) < 2 else set())
                        self.assertEqual(diagram.lit(broken), bool(remaining.lit))

    def test_side_lights_follow_the_surviving_branch_and_the_shared_resistor(self):
        for n, plan, missing, surviving in (
            (6, "+ T1, R2 T2 A, K -", "R1", "T1"),
            (6, "+ R1, R2 T2 A, K -", "T1", "R1"),
            (21, "+ R1, R2 U1, T2 U2 A, K -", "T1", "U1"),
            (21, "+ R1, R2 T1, T2 U2 A, K -", "U1", "T1"),
        ):
            with self.subTest(n=n, missing=missing):
                current, goal = branch_picture(n, self.circuit(n, plan))
                pair = {p.pins[0]: p for p in goal.components}
                self.assertEqual(goal.side_lights(), (True, True))
                self.assertEqual(current.side_lights(), goal.side_lights({pair[missing]}))
                self.assertEqual(current.side_lights({pair[surviving]}), (False, False))
                if n == 21:
                    self.assertEqual(goal.side_lights({pair["R1"]}), (False, False))

    def test_last_series_gap_uses_the_builders_order_and_accepts_spare_holes(self):
        for groups in ALL_LEVELS[2].networks:
            plan = ", ".join(" ".join(group) for group in groups)
            for alternate in (False, True):
                full = self.circuit(2, plan, alternate)
                self.assertIsNone(last_series_gap(full))
                wires = build(full.pins, plan, alternate)
                for j, pair in enumerate(groups):
                    missing = Circuit(full.lesson, full.pins, wires[:j] + wires[j + 1:])
                    self.assertEqual(last_series_gap(missing), pair)
        for plan in ("+ R1, R2 S1", "+ A, K -", "+ R1, R2 S1, S2 K, A -"):
            self.assertIsNone(last_series_gap(self.circuit(2, plan)))

    def test_one_missing_buoy_jumper_can_feed_both_lights_through_a_shared_rail(self):
        for layout in ALL_LEVELS[4].networks:
            plan = ", ".join(" ".join(group) for group in layout)
            for alternate in (False, True):
                full = self.circuit(4, plan, alternate)
                for loose in full.wires:
                    cut = [w for w in full.wires if w != loose]
                    gap = last_series_gap(Circuit(full.lesson, full.pins, cut))
                    self.assertTrue(gap, (layout, loose))
                    cut.append(normalized_wire(*(full.pins[p] for p in gap)))
                    restored = Circuit(full.lesson, full.pins, cut)
                    self.assertFalse(restored.error or restored.bare_leds)

    def test_a_buoy_split_has_to_leave_both_leds_protected_in_either_order(self):
        for plan, pins in (
            ("+ R1, R2 A1, K1 T1, T2 A2, K2 -", ("K1", "T1")),
            ("+ A2, K2 T2, T1 R2, R1 A1, K1 -", ("T1", "R2")),
            ("+ A1, K1 T1, T2 A2, K2 R2, R1 -", ("T2", "A2")),
            ("+ T2, T1 A2, K2 A1, K1 R1, R2 -", ("K2", "A1")),
        ):
            for alternate in (False, True):
                c = self.circuit(4, plan, alternate)
                fix = buoy_split(c)
                actual, goal = branch_picture(4, c)
                self.assertEqual(goal.components, actual.components)
                self.assertEqual(fix.split, pins)
                self.assertEqual(strip(fix.end), strip(c.pins[pins[0]]))
                for end in fix.wire:
                    rail, other = ("-", "+") if end == fix.end else ("+", "-")
                    wires = [w for w in c.wires if w != fix.wire]
                    wires.append(normalized_wire(end, c.pins[rail]))
                    one = Circuit(c.lesson, c.pins, wires)
                    self.assertEqual(len(one.lit), 1)
                    gap = last_series_gap(one)
                    self.assertEqual(gap, (pins[int(end == fix.end)], other))
                    wires.append(normalized_wire(*(c.pins[p] for p in gap)))
                    fixed = Circuit(c.lesson, c.pins, wires)
                    self.assertFalse(fixed.error or fixed.bare_leds)
                    self.assertIsNone(buoy_split(fixed))

    def test_do_not_split_a_shared_resistor_or_split_both_protectors_away_from_the_leds(self):
        for plan in ("+ R1, R2 T1, T2 A1, K1 A2, K2 -", "+ A1, K1 A2, K2 R1, R2 T1, T2 -",
                     "+ R2, R1 A1 A2, K1 K2 T2, T1 -", "+ A1, K1 -, + R1, R2 A2, K2 -"):
            self.assertIsNone(buoy_split(self.circuit(4, plan)))
        c = self.circuit(4, "+ R1, R2 A1, K1 T1, T2 A2, K2 -")
        spare = build(c.pins, "K1 T1", alternate=True)
        self.assertIsNone(buoy_split(Circuit(c.lesson, c.pins, list(c.wires) + spare)))

    def test_sail_current_and_insertion_use_the_actual_lamp_and_resistance(self):
        for plan, missing, ma in (("+ R1, R2 A, K -", 220, 31), ("+ A, K S2, S1 -", 100, 14.09)):
            c = self.circuit(2, plan, alternate=True)
            route = first_path(2, c)
            lamp = next(m for m in route.components if m.led)
            wire, part = insertion_wire(c, route)
            self.assertEqual(part.ohms, missing)
            drop, current = series_reading(lamp, 320 - missing)
            self.assertEqual((drop, round(current, 2)), (3.1, ma))
            self.assertEqual(round(series_reading(lamp, 320)[1], 2), 9.69)
            for left, right in (wire, wire[::-1]):
                a, b = (c.pins[p] for p in part.pins)
                fixed = [w for w in c.wires if w != wire]
                fixed.extend((normalized_wire(left, a), normalized_wire(right, b)))
                self.assertFalse(Circuit(c.lesson, c.pins, fixed).error)

    def test_optical_bench_reports_real_drive_and_keeps_existing_grading(self):
        cases = (
            ("+ R1, R2 A, K -", "Drive too high", 31, False),
            ("+ A, K S2, S1 -", "Drive too high", 14.09, False),
            ("+ R1 S1, R2 S2 A, K -", "Drive too high", 45.09, False),
            ("+ R1, R2 S2, S1 A, K -", "On target", 9.69, True),
            ("+ A, K S2, S1 R1, R2 -", "On target", 9.69, True),
            ("+ R1, R2 S2, S1 A", "No beam", None, False),
            ("+ R1, R2 S2, S1 K, A -", "No beam", None, False),
            ("+ A, K -", "Check wiring", None, False),
            ("+ -", "Check wiring", None, False),
        )
        for plan, expected, ma, passes in cases:
            with self.subTest(plan=plan):
                circuit = self.circuit(optical_bench.STOP, plan, alternate=True)
                state, current, _ = optical_bench.reading(circuit)
                self.assertEqual(state, expected)
                self.assertEqual(None if current is None else round(current, 2), ma)
                self.assertEqual(not circuit.error, passes)

    def test_safe_passage_previews_the_resistor_that_would_light_the_lamp(self):
        for name, ohms in (("R", 100), ("S", 220)):
            for a, b in permutations((name + "1", name + "2")):
                for plan in (f"+ {a}, {b} A, K -", f"+ A, K {a}, {b} -"):
                    for alternate in (False, True):
                        lit = self.circuit(2, plan, alternate)
                        self.assertEqual(lit.lit, {"A"})
                        for wire in lit.wires:
                            with self.subTest(plan=plan, wire=wire):
                                remaining = tuple(w for w in lit.wires if w != wire)
                                c = Circuit(lit.lesson, lit.pins, remaining)
                                self.assertEqual(safe_passage_preview(c, *wire), ohms)
                                self.assertEqual(safe_passage_preview(c, *wire[::-1]), ohms)
                                self.assertEqual(c.wires, remaining)
                                self.assertFalse(c.lit)

    def test_safe_passage_follows_a_detour_on_another_board(self):
        c = self.circuit(2, "+ A, S1 -")
        loose = hole(1, 14, 5)
        neighbor = hole(1, 14, 9)
        via = Circuit(c.lesson, c.pins, [*c.wires, normalized_wire(c.pins["K"], loose)])
        self.assertIsNone(safe_passage_preview(c, neighbor, c.pins["S2"]))
        self.assertEqual(safe_passage_preview(via, neighbor, c.pins["S2"]), 220)
        self.assertIsNone(safe_passage_preview(via, neighbor, c.pins["K"]))
        self.assertIsNone(safe_passage_preview(via, loose, c.pins["K"]))

    def test_safe_passage_skips_open_unsafe_and_two_resistor_paths(self):
        for plan, lead in (
            ("+ R1", "R2 A"), ("+ A", "K -"), ("+ R1, R2 A", "+ -"),
            ("+ R1, R2 K", "A -"), ("+ A, K R1, R2 -", "S1 +"),
            ("+ R1, R2 S1, S2 A", "K -"), ("+ R1 S1, R2 S2 A", "K -"),
            ("+ R1, R2 A, S1 S2", "K -"),  # A bypassed resistor needs its own warning.
        ):
            with self.subTest(plan=plan, lead=lead):
                c = self.circuit(2, plan)
                self.assertIsNone(safe_passage_preview(c, *build(c.pins, lead)[0]))

    def test_safe_passage_requires_all_three_parts_in_the_right_lesson(self):
        for number, slots in ((2, (0, None, 2)), (3, (0, 1, 2))):
            lesson = ALL_LEVELS[number]
            pins = pin_holes(lesson, slots)
            c = Circuit(lesson, pins, build(pins, "+ R1, R2 A"))
            self.assertIsNone(safe_passage_preview(c, pins["K"], pins["-"]))

    def test_only_an_independent_protected_buoy_counts_as_a_first_path(self):
        for plan in ("+ A1, K1 R1, R2 -", "+ R2, R1 A2, K2 -"):
            self.assertIsNotNone(first_path(4, self.circuit(4, plan)))
        for plan in ("+ A1, K1 -", "+ K1, A1 R1, R2 -", "+ R1, R2 A1 A2, K1 -",
                     "+ R1, R2 A1, K1 T1, T2 A2, K2 -"):
            self.assertIsNone(first_path(4, self.circuit(4, plan)))

    def test_compare_a_lit_but_wrong_attempt_with_the_goal(self):
        for n, plan, attempted, wanted in (
            (2, "+ R1 S1, R2 S2 A, K -", "68.75 Ω", "320 Ω"),
            (2, "+ A, K R2 S1, R1 S2 -", "68.75 Ω", "320 Ω"),
            (4, "+ R1, R2 A1, K1 T1, T2 A2, K2 -", "1 path", "2 paths"),
            (4, "+ R2, R1 A1 A2, K1 K2 T2, T1 -", "Shared", "2 paths"),
            (6, "+ R1, R2 T1, T2 A, K -", "1360 Ω", "340 Ω"),
            (6, "+ A, K R2, R1 T2, T1 -", "1360 Ω", "340 Ω"),
            (21, "+ R1, R2 T1, T2 U1, U2 A, K -", "1570 Ω", "419.73 Ω"),
            (21, "+ A, K U1, U2 T1 R1, T2 R2 -", "1082.46 Ω", "419.73 Ω"),
            (21, "+ T1, T2 U2 A, K R2, R1 -", "570 Ω", "419.73 Ω"),
            (6, "+ R1, R2 T2 A, K -", "680 Ω", "340 Ω"),
        ):
            with self.subTest(level=n, plan=plan):
                circuit = self.circuit(n, plan, True)
                self.assertTrue(circuit.error)
                diagram, goal = branch_picture(n, circuit)
                self.assertEqual(diagram.caption(n), attempted)
                self.assertEqual(goal.caption(n), wanted)
                self.assertCountEqual(goal.components, circuit.parts)
                self.compare_breaks(circuit, diagram)

    def test_an_incomplete_loop_or_unsafe_circuit_has_no_live_diagram(self):
        for n, plan in ((1, "+ A, K -"), (1, "+ R1, R2 A"), (1, "+ -"),
                        (2, "+ R1 R2 S1, S2 A, K -"), (4, "+ A1, K1 R1, R2 -")):
            with self.subTest(plan=plan):
                self.assertIsNone(branch_picture(n, self.circuit(n, plan)))

    def test_pier_links_follow_the_players_order_and_orientation_without_adding_the_preview(self):
        for groups in ALL_LEVELS[1].networks:
            for count in (1, 2):
                for wired in combinations(groups, count):
                    c = self.circuit(1, ", ".join(" ".join(group) for group in wired), True)
                    before = pier_links(c)
                    self.assertEqual(sum(before.joined), count)
                    for j, group in enumerate(groups):
                        if group in wired:
                            continue
                        with self.subTest(wired=wired, proposed=group):
                            preview = pier_links(c, *(c.pins[p] for p in group))
                            self.assertEqual(preview.pairs, groups)
                            self.assertFalse(preview.conflict)
                            self.assertEqual(preview.preview, j)
                            self.assertEqual(preview.joined, before.joined)
                            self.assertEqual(pier_links(c), before)

    def test_pier_links_exclude_invalid_paths_and_use_the_other_board_for_a_detour(self):
        for plan in ("+ A, K -", "+ A, R1 R2", "+ K", "+ -", "+ A, K R1, R2 -"):
            self.assertIsNone(pier_links(self.circuit(1, plan)))
        c = self.circuit(1, "+ A")
        self.assertTrue(pier_links(c).reversible)
        self.assertTrue(pier_links(c, c.pins["K"], c.pins["-"]).conflict)
        spare = hole(1, 14, 5)
        self.assertFalse(pier_links(c, spare, c.pins["R2"]).conflict)
        wires = [*c.wires, normalized_wire(c.pins["K"], spare)]
        detour = Circuit(c.lesson, c.pins, wires)
        preview = pier_links(detour, hole(1, 14, 9), c.pins["R2"])
        self.assertEqual(preview.preview, 1)
        self.assertFalse(preview.reversible)
        self.assertEqual(preview.pairs[1], ("K", "R2"))

    def test_pier_warns_on_the_first_wire_before_the_partial_diagram_appears(self):
        c = self.circuit(1, "")
        self.assertIsNone(pier_links(c))
        self.assertFalse(pier_wire_conflict(c))
        self.assertFalse(pier_wire_conflict(c, c.pins["K"]))
        for lead, rail in (("K", "+"), ("A", "-")):
            a, b = c.pins[lead], c.pins[rail]
            self.assertTrue(pier_wire_conflict(c, a, b))
            self.assertTrue(pier_wire_conflict(c, b, a))
        self.assertFalse(c.wires)

    def test_pier_accepts_every_link_order_at_pins_or_spare_holes(self):
        for layout in ALL_LEVELS[1].networks:
            plan = ", ".join(" ".join(group) for group in layout)
            for alternate in (False, True):
                full = self.circuit(1, plan, alternate)
                for order in permutations(full.wires):
                    with self.subTest(plan=plan, order=order):
                        for i, (a, b) in enumerate(order):
                            c = Circuit(full.lesson, full.pins, order[:i])
                            self.assertFalse(pier_wire_conflict(c, a, b))
                            self.assertFalse(pier_wire_conflict(c, b, a))
                            self.assertEqual(c.wires, order[:i])

    def test_pier_conflict_follows_the_net_after_the_led_is_connected_first(self):
        c = self.circuit(1, "+ A")
        pins = c.pins
        self.assertTrue(pier_wire_conflict(c, pins["R2"], pins["+"]))
        spare, neighbor = hole(1, 14, 5), hole(1, 14, 9)
        self.assertFalse(pier_wire_conflict(c, pins["R2"], spare))
        via = Circuit(c.lesson, pins, [*c.wires, normalized_wire(pins["R2"], spare)])
        self.assertTrue(pier_wire_conflict(via, neighbor, pins["+"]))
        self.assertFalse(pier_wire_conflict(via, neighbor, pins["K"]))
        self.assertFalse(pier_wire_conflict(via, neighbor, pins["R2"]))

    def test_pier_suppresses_route_advice_without_an_open_viable_loop(self):
        lesson = ALL_LEVELS[1]
        for slots in ((None, None), (0, None), (None, 1)):
            c = Circuit(lesson, pin_holes(lesson, slots), [])
            self.assertFalse(pier_wire_conflict(c, c.pins["+"], c.pins["-"]))
        for plan in ("+ K", "+ -", "+ A, K -", "+ A, K R1, R2 -"):
            with self.subTest(plan=plan):
                c = self.circuit(1, plan)
                self.assertFalse(pier_wire_conflict(c, c.pins["A"], c.pins["-"]))

    def test_pier_repair_preserves_a_resistor_already_connected_on_either_side(self):
        for plan, pin in (("+ A R1, K -", "A"), ("+ A, - K R2", "K")):
            # Use independent jumpers, so the keeper can stay fixed while we lift the other.
            circuit = self.circuit(1, plan)
            wire, contact, _ = pier_gap(circuit)
            self.assertEqual(contact, circuit.pins[pin])
            remaining = set(circuit.wires) - {wire}
            tested = Circuit(circuit.lesson, circuit.pins, remaining)
            self.assertFalse(tested.bare_leds)
            self.assertIsNotNone(tested.open_groups(tested.nodes))

    def test_follow_a_real_detour_but_never_offer_a_cut_that_leaves_a_bare_led(self):
        circuit = self.circuit(1, "+ A, K -")
        pins = circuit.pins
        spare = hole(1, 14, 5)
        first = normalized_wire(pins["K"], spare)
        detour = [circuit.wires[0], first, normalized_wire(spare, pins["-"])]
        via = Circuit(circuit.lesson, pins, detour)
        self.assertEqual(pier_gap(via)[:2], (first, pins["K"]))
        # Add independent duplicate feeds to both sides of the lamp.
        extra = build(pins, "+ A, K -", alternate=True)
        self.assertIsNone(pier_gap(Circuit(circuit.lesson, pins, detour + extra)))
        self.assertIsNone(pier_gap(self.circuit(1, "+ A, K -, + -")))


class PreviewControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.g = self.player.g

    def state(self):
        g = self.g
        return g.snapshot(), g.hints, g.view.crop.copy(), g.indication, list(g.past), g.rating

    def test_preview_is_free_and_does_not_touch_undo_zoom_or_the_diagnosis(self):
        p, g = self.player, self.g
        g.begin(4)
        p.click((1171, 44))
        for wire in build(g.pins, "+ R1, R2 A1, K1 T1, T2 A2, K2 -"):
            for end in wire:
                p.click(point(end))
        p.click((898, 693))
        self.assertGreater(g.view.zoom, 1)
        p.check_circuit()
        self.assertTrue(g.alert)
        self.assertEqual(set(g.wire_marker), {g.pins["K1"], g.pins["T1"]})
        before = self.state()
        p.click(EXPLORE.center)
        self.assertEqual(g.mode, "paths")
        first, second = g.preview.resistors
        self.assertFalse(g.preview.opened)
        p.click((560, 409))  # top resistor in the target circuit
        self.assertEqual(g.preview.opened, {first})
        p.meter_key(pg.K_KP2)
        self.assertEqual(g.preview.opened, {first, second})
        p.meter_key(pg.K_r, mod=pg.KMOD_CTRL)
        p.meter_key(pg.K_1, repeat=True)
        self.assertEqual(g.preview.opened, {first, second})
        p.click(RESTORE.center)
        self.assertFalse(g.preview.opened)
        p.click(TOGGLE[1].center)
        self.assertEqual(g.preview.opened, {second})
        p.meter_key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "play")
        self.assertEqual(self.state(), before)

    def test_one_resistor_controls_and_a_stale_shortcut_after_undo(self):
        p, g = self.player, self.g
        g.begin(1)
        p.place_wires(1, alternate=True)
        p.click(point(g.pins["A"]))
        self.assertTrue(g.start)
        p.meter_key(pg.K_b)
        self.assertEqual(g.mode, "play")
        p.meter_key(pg.K_ESCAPE)
        before = self.state()
        p.meter_key(pg.K_b)
        self.assertEqual(g.mode, "paths")
        self.assertEqual(g.preview.opened, set(g.preview.resistors))
        p.meter_key(pg.K_2)
        self.assertTrue(g.preview.opened)
        p.click((891, 243))  # clicking As built changes the preview only
        self.assertFalse(g.preview.opened)
        p.click((891, 451))
        self.assertTrue(g.preview.opened)
        p.meter_key(pg.K_r)
        self.assertFalse(g.preview.opened)
        p.click(BACK.center)
        self.assertEqual(self.state(), before)
        p.click((57, 642))
        g.explore_paths()
        self.assertIsNone(g.branch_picture)
        self.assertEqual(g.mode, "play")
        p.click((140, 642))
        p.check_circuit()
        self.assertEqual((g.mode, g.rating), ("win", 3))

    def test_separate_pier_loop_can_be_repaired_one_wire_at_a_time_without_a_hint(self):
        p, g = self.player, self.g
        g.begin(1)
        p.click((1171, 44))
        for wire in build(g.pins, "+ A, K -, + R1, R2 -", alternate=True):
            for end in wire:
                p.click(point(end))
        for pin in ("K", "R1"):
            before = dict(g.wires)
            p.check_circuit()
            self.assertTrue(g.wire_marker)
            self.assertIn(strip(g.pins[pin]), map(strip, g.wire_marker))
            self.assertIsNone(g.branch_picture)
            self.assertEqual(g.wires, before)
            p.click((820, 694))
            self.assertEqual(len(g.wires), len(before) - 1)
            self.assertFalse(g.circuit.bare_leds)
            p.click((57, 642))
            self.assertEqual(g.wires, before)
            p.click((140, 642))
        for pin in ("R1", "K"):
            p.click(point(g.pins[pin]))
        self.assertTrue(g.can_explore_paths)
        p.check_circuit()
        self.assertEqual((g.mode, g.hints, g.rating), ("win", 0, 3))

    def test_parallel_preview_keeps_arrows_still_with_reduced_motion(self):
        p, g = self.player, self.g
        g.begin(6)
        p.place_wires(6)
        p.meter_key(pg.K_b)
        self.assertEqual(g.mode, "paths")

        def frame():
            p.app.advance(.37)
            p.app.draw()
            return pg.image.tobytes(p.surface.subsurface((300, 153, 855, 400)), "RGB")

        self.assertNotEqual(frame(), frame())
        g.c.reduced_motion = True
        self.assertEqual(frame(), frame())
        self.assertEqual(g.preview.current.caption(6, g.preview.opened), "680 Ω")
        p.meter_key(pg.K_2)
        self.assertEqual(g.preview.current.caption(6, g.preview.opened), "No path")

    def test_early_lamps_have_six_distinct_poses_between_the_leads(self):
        lamps = [m for n in range(5) for m in ALL_LEVELS[n].modules if m.led]
        self.assertEqual(len(lamps), 6)
        for lamp in lamps:
            poses = [pixel_part(lamp, (False,))] + [pixel_part(lamp, (True, f)) for f in range(7)]
            for rect, expected in (((14, 0, 27, 18), 8), ((0, 0, 14, 18), 1), ((41, 0, 13, 18), 1)):
                samples = {pg.image.tobytes(s.subsurface(rect), "RGBA") for s in poses}
                self.assertEqual(len(samples), expected, lamp.fixture)

    def test_tutorial_jumper_stays_on_the_original_column_when_tracing_a_neighbor(self):
        g = self.g
        g.begin(0)
        g.teach()
        demo = g.example
        demo.bridge_gap()
        col = demo.contact[2]
        demo.trace_hole(hole(0, col + 1, 3))
        self.assertIn(f"column {col + 1}", demo.coach(""))
        self.assertFalse(demo.connected(hole(0, col + 1, 6)))
        demo.trace_hole(hole(0, col, 3))
        self.assertTrue(demo.connected(hole(0, col, 6)))
        self.assertIn("two strips", demo.coach(""))

    def test_buoy_switches_are_independent_and_reset_on_a_fresh_lesson_page(self):
        p, g = self.player, self.g
        g.begin(4)
        before = self.state()
        g.teach()
        demo = g.example
        p.click(PIER_SWITCHES[4][0].center)
        self.assertIn("A2", demo.coach(""))
        p.meter_key(pg.K_KP2)
        self.assertIn("Both paths are open", demo.coach(""))
        p.meter_key(pg.K_1)
        self.assertIn("K1", demo.coach(""))
        p.meter_key(pg.K_2, mod=pg.KMOD_CTRL)
        self.assertTrue(demo.second_open)
        p.click(LESSON_NEXT.center)
        self.assertTrue(demo.alternate)
        self.assertFalse(demo.second_open)
        p.click(PIER_SWITCHES[4][1].center)
        p.click(LESSON_BACK.center)
        self.assertFalse(demo.alternate or demo.second_open)
        p.meter_key(pg.K_ESCAPE)
        self.assertEqual(self.state(), before)

    def test_buoy_beam_runs_only_for_the_newly_lit_branch(self):
        p, g = self.player, self.g
        g.begin(4)
        p.click((1171, 44))
        red, green = (m for m in g.level.modules if m.led)
        for plan in ("+ A1, K1 R1, R2 -", "+ T2, T1 A2, K2 -"):
            for wire in build(g.pins, plan):
                for end in wire:
                    p.click(point(end))
            if g.first_path:
                self.assertEqual(icon_state(g, red), (True, 1))
                self.assertEqual(icon_state(g, green), (False,))
                g.time += 1
        self.assertEqual(icon_state(g, red), (True,))
        self.assertEqual(icon_state(g, green), (True, 1))
        g.c.reduced_motion = True
        self.assertEqual(icon_state(g, green), (True,))
        g.c.reduced_motion = False
        g.begin(4)
        self.assertTrue(g.drafts.restore(g))
        for lamp in (red, green):
            self.assertEqual(icon_state(g, lamp), (True,))
        # Current meets the red lamp before its resistor and green after its resistor.
        p.click((1100, 676))
        self.assertEqual(g.mode, "flow")
        self.assertLess(g.flow.leds["A1"], g.flow.leds["A2"])
        for pin, states in (("A1", ((True, 1), (False,))), ("A2", ((True,), (True, 1)))):
            g.time = g.flow_started + g.flow.leds[pin] * g.flow_duration / g.flow.stages + .04
            self.assertEqual((icon_state(g, red), icon_state(g, green)), states)

    def test_drawbridge_key_preserves_the_camera_and_ignores_an_unfinished_wire(self):
        p, g = self.player, self.g
        g.begin(3)
        p.place_wires(3)
        p.meter_key(pg.K_1)
        p.check_circuit()
        self.assertEqual(g.stage, 1)
        p.click(point(g.pins["K"]))
        p.meter_key(pg.K_1)
        self.assertTrue(g.switch_open)
        self.assertEqual(g.start, g.pins["K"])
        p.meter_key(pg.K_ESCAPE)
        p.click((904, 642))
        self.assertFalse(g.switch_visible)
        p.meter_key(pg.K_1)
        self.assertEqual((g.switch_open, g.page, g.stage), (False, 1, 1))
        p.check_circuit()
        self.assertEqual(g.stage, 2)
        p.check_circuit()  # Finish level after both trials
        self.assertEqual((g.mode, g.rating), ("win", 3))

    def test_split_a_series_loop_with_move_then_find_each_remaining_contact(self):
        p, g = self.player, self.g
        g.begin(4)
        p.click((1171, 44))
        for wire in build(g.pins, "+ R1, R2 A1, K1 T1, T2 A2, K2 -", alternate=True):
            for end in wire:
                p.click(point(end))
        p.check_circuit()
        wire = g.wire_marker
        lift = wire.index(g.pier_fix.end)
        p.click(MOVE_MARKED[lift].center)
        self.assertEqual(g.guided_gap, ("T1", "+"))
        p.meter_key(pg.K_ESCAPE)
        self.assertEqual(g.wire_marker, wire)
        p.click(MOVE_MARKED[1 - lift].center)
        self.assertEqual(g.guided_gap, ("K1", "-"))
        for name, x in (("-", 1176), ("T1", 1026), ("+", 1176)):
            start = g.start
            p.click((x, 569))
            self.assertEqual(g.start, start)
            self.assertTrue(g.view.crop.collidepoint(point(g.pins[name])))
            p.click(g.view.screen(point(g.pins[name])))
            if name == "-":
                self.assertEqual(g.guided_gap, ("T1", "+"))
                self.assertEqual(g.circuit.lit, {"A1"})
        self.assertFalse(g.guided_gap or g.pier_fix)
        p.check_circuit()
        self.assertEqual((g.mode, g.rating, g.hints), ("win", 3, 0))

    def test_sail_repair_keeps_a_loose_wire_and_survives_undo(self):
        p, g = self.player, self.g
        g.begin(2)
        p.click((1171, 44))
        for wire in build(g.pins, "+ R1, R2 A, K -", alternate=True):
            for end in wire:
                p.click(point(end))
        self.assertFalse(g.pier_lit_at)
        p.check_circuit()
        self.assertIn("220 Ω", g.message)
        p.click(MOVE_MARKED[0].center)
        self.assertEqual(g.guided_gap[1], "S1")
        p.click((1176, 569))
        self.assertTrue(g.view.crop.collidepoint(point(g.pins["S1"])))
        self.assertTrue(g.moving_wire)
        p.meter_key(pg.K_ESCAPE)
        self.assertTrue(g.wire_marker)
        p.click(MOVE_MARKED[1].center)
        p.click((1176, 569))
        p.click(g.view.screen(point(g.pins["S1"])))
        gap = g.series_gap
        for pin in ("S2", next(name for name in gap if name != "S2")):
            start = g.start
            p.click((1026 + 150 * gap.index(pin), 569))
            self.assertEqual(g.start, start)
            self.assertTrue(g.view.crop.collidepoint(point(g.pins[pin])))
            p.click(g.view.screen(point(g.pins[pin])))
        self.assertFalse(g.circuit.error)
        p.meter_key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.series_gap, gap)
        p.meter_key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertIsNone(g.series_gap)
        p.check_circuit()
        self.assertEqual((g.mode, g.rating, g.hints), ("win", 3, 0))

    def wire_reef(self, plan, *, spare=False):
        for wire in build(self.g.pins, plan, alternate=spare):
            for end in wire:
                self.player.click(point(end))
            self.assertIn(wire, self.g.wires)

    def reef_tip(self, number):
        p, g = self.player, self.g
        before = g.snapshot(), g.past.copy(), g.indication
        p.click(HELP_BUTTON.center)
        p.app.advance(.8)
        p.app.draw()
        visit = g.hint_visit
        self.assertTrue(visit.paid and visit.manual)
        self.assertEqual((visit.title, len(visit.lines)), (f"Hint {number}", 2))
        self.assertNotRegex(" ".join(visit.lines), r"\b[RTU][12]\b|\+ to A|K to −")
        for page in (0, 1):
            p.app.advance(20)
            p.app.draw()
            self.assertIs(g.hint_visit, visit)
            self.assertEqual(visit.page, page)
            p.meter_key(pg.K_RETURN)
        p.app.advance(.8)
        p.app.draw()
        self.assertIsNone(g.hint_visit)
        self.assertEqual((g.snapshot(), g.past, g.indication), before)
        self.assertEqual((g.hints, g.rating), (number, 3 - number))
        return visit.illustration

    def test_reef_hints_follow_either_surviving_branch_with_the_shared_resistor_last(self):
        p, g = self.player, self.g
        for plan, ohms, spare in (("+ A, K T2, T1 U1, U1 R2, R1 -", 570, False),
                                  ("+ U2, U1 T1, T1 A, K R2, R1 -", 1100, True)):
            with self.subTest(ohms=ohms):
                g.begin(21)
                p.click((1171, 44))
                self.wire_reef(plan, spare=spare)
                self.assertTrue(g.is_lit("A") and not g.ready)
                p.check_circuit()
                p.meter_key(pg.K_h)
                self.assertFalse(g.hint_visit.paid)
                p.dismiss_hint()
                self.assertEqual(g.hints, 0)
                resistor, _, _, lamp = g.level.modules
                for number in (1, 2):
                    tip = self.reef_tip(number)
                    self.assertAlmostEqual(tip.ohms, ohms)
                    self.assertEqual(tip.actual.side_lights(), (ohms == 570, ohms == 1100))
                    self.assertEqual(tip.goal.before, (lamp,) if ohms == 570 else ())
                    self.assertEqual(tip.goal.after, (resistor,) if ohms == 570 else (lamp, resistor))
                    self.assertAlmostEqual(tip.goal.resistance(), 100 + 470 * 1000 / 1470)
                    self.assertIn(f"{ohms} Ω", " ".join(g.hint_pages))
                p.click(REVIEW[1].center)
                saved = g.snapshot(), g.speech()
                self.wire_reef("+ R1")  # The old second hint would short either layout.
                self.assertTrue(g.circuit.short)
                self.assertIn("Check circuit", g.speech())
                p.meter_key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual((g.snapshot(), g.speech()), saved)
                self.wire_reef("T2 U2", spare=spare)
                self.assertTrue(g.ready)
                self.assertIn("419.73 Ω", " ".join(g.hint_pages))
                p.check_circuit()
                self.assertEqual((g.mode, g.rating), ("win", 1))

    def test_reef_paid_review_reopens_the_checked_repair_and_follows_the_fix(self):
        p, g = self.player, self.g
        g.begin(21)
        p.click((676, 34))
        p.click((862, 93))
        p.check_circuit()
        self.assertTrue(g.repair and g.indication)
        self.assertAlmostEqual(self.reef_tip(1).ohms, 570)
        p.click(REVIEW[1].center)
        before = g.snapshot(), g.speech(), g.message
        self.g = g = p.reopen_island()
        g.begin(21)
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual((g.snapshot(), g.speech(), g.message), before)
        self.assertEqual((g.shown_hint, g.hint_page, g.hints), (1, 1, 1))
        self.assertTrue(g.repair and g.indication)
        self.wire_reef("U1 T1")
        self.assertIn("Check circuit", g.speech())
        before = self.state()
        p.click(HELP_BUTTON.center)
        p.app.advance(.8)
        p.app.draw()
        visit = g.hint_visit
        self.assertEqual((visit.title, visit.paid, len(visit.lines)), ("Reef current", False, 2))
        p.meter_key(pg.K_RETURN)
        p.app.advance(.8)
        with patch.object(fork_hint_view, "center", wraps=fork_hint_view.center) as labels:
            p.app.draw()
        self.assertEqual(visit.page, 1)
        tip = visit.illustration
        currents = {lane[0].ohms: ma for lane, ma in zip(tip.actual.lanes, tip.currents, strict=True)}
        self.assertGreater(currents[1000], 0)
        self.assertAlmostEqual(currents[470] / currents[1000], 1000 / 470, delta=.01)
        for ohms, ma in currents.items():
            self.assertIn(f"{ohms:g} Ω · {ma:.2f} mA", [call.args[1] for call in labels.call_args_list])
        p.dismiss_hint()
        self.assertEqual(self.state(), before)
        p.check_circuit()
        self.assertEqual((g.mode, g.rating), ("win", 2))

    def test_reef_paid_hints_hide_current_paths_for_unsafe_or_reversed_wiring(self):
        for plan in ("+ -", "+ A, K -", "+ R1, R2 T1 U1, T2 U2 K, A -"):
            with self.subTest(plan=plan):
                self.g.begin(21)
                self.player.click((1171, 44))
                self.wire_reef(plan)
                c = self.g.circuit
                self.assertTrue(c.short or c.bare_leds or c.reversed_led)
                tip = self.reef_tip(1)
                self.assertEqual((tip.actual, tip.goal, tip.ohms), (None, None, None))
                self.assertIn("Check circuit", tip.lines[1])

    def test_reef_drawing_never_changes_the_real_board_or_charges_a_hint(self):
        p, g = self.player, self.g
        g.begin(21)
        g.start_repair()
        before = self.state()
        p.click((676, 34))
        self.assertFalse(g.reef_gap)
        p.click(REEF_LINK.center)
        self.assertTrue(g.reef_gap)
        p.meter_key(pg.K_t, mod=pg.KMOD_CTRL)
        self.assertTrue(g.reef_gap)
        p.meter_key(pg.K_t)
        self.assertFalse(g.reef_gap)
        p.click(REEF_BRANCH.center)
        self.assertTrue(g.reef_gap)
        p.meter_key(pg.K_ESCAPE)
        self.assertEqual(self.state(), before)
        p.click((676, 34))
        self.assertFalse(g.reef_gap)

    def test_shell_and_coral_show_both_paths_after_the_bubbles_settle(self):
        p, g = self.player, self.g
        for n in (6, 21):
            g.begin(n)
            p.place_wires(n)
            lamp = next(m for m in g.level.modules if m.led)
            def pixels(state):
                return pg.image.tobytes(pixel_part(lamp, state), "RGBA")
            frames = set()
            for frame in range(1, 7):
                g.time = g.signal_at + (frame - .5) * .12
                state = icon_state(g, lamp)
                self.assertEqual(state, (True, frame, (True, True)))
                frames.add(pixels(state))
            self.assertEqual(len(frames), 6)
            g.c.reduced_motion = True
            steady = icon_state(g, lamp)
            self.assertEqual(steady, (True, 0, (True, True)))
            self.assertNotIn(pixels(steady), frames)
            states = (steady, (True, 0, (True, False)), (True, 0, (False, True)), (False,))
            self.assertEqual(len(set(map(pixels, states))), 4)
            g.c.reduced_motion = False
            g.time += 1
            self.assertEqual(icon_state(g, lamp), steady)

    def test_reef_repair_reveals_the_surviving_path_before_testing_a_break(self):
        p, g = self.player, self.g
        g.begin(21)
        p.click((676, 34))
        p.click((862, 93))
        self.assertTrue(g.repair)
        current, goal = g.branch_picture
        lamp = next(m for m in g.level.modules if m.led)
        self.assertEqual(icon_state(g, lamp), (True, 0, (True, False)))
        self.assertEqual((current.caption(21), goal.caption(21)), ("570 Ω", "419.73 Ω"))
        p.meter_key(pg.K_b)
        self.assertEqual(g.mode, "play")
        for pin in ("U1", "T1"):
            p.click(point(g.pins[pin]))
        p.click(EXPLORE.center)
        self.assertEqual(g.mode, "paths")
        preview = g.preview
        self.assertEqual(preview.current.caption(21, preview.opened), "No path")
        for i, label in enumerate(("No path", "1100 Ω", "570 Ω")):
            p.meter_key(pg.K_r)
            p.click(THREE[i].center)
            self.assertEqual(preview.current.caption(21, preview.opened), label)
        p.meter_key(pg.K_KP3)
        self.assertFalse(preview.opened)
        p.meter_key(pg.K_ESCAPE)
        p.check_circuit()
        self.assertEqual((g.mode, g.rating), ("win", 3))
