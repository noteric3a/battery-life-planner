"""Try the LED explanation on diagnosed circuits through the campaign controls."""

import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.console import WHITE, font
from battery_quest.island import island_board as board, island_polarity as polarity, lamp_hint
from battery_quest.island.island_editor import CLEAR_WIRES, MOVE_MARKED
from battery_quest.island.island_hint import HELP_BUTTON, REVIEW, STRIP_ZOOM
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_pulse import along, arc_lengths
from battery_quest.island.island_troubleshooting import checked_contact
from battery_quest.island.series_repair_hint import SeriesRepairGuide
from battery_quest.island.wire_controls import REMOVE_MARKED
from tests.island import test_campaign as play


class LampHintPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.app, self.game = self.player.app, self.player.g

    def frame(self, seconds=.25):
        self.app.advance(seconds)
        self.app.draw()

    def key(self, key, *, repeat=False, mod=0):
        for kind in (pg.KEYDOWN, pg.KEYUP):
            self.app.event(pg.event.Event(kind, key=key, mod=mod, repeat=repeat))

    def queued_click(self, pos):
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(kind, pos=pos, button=1))

    def start_level(self, number, plan, *, spare=False, steady=False):
        g = self.game
        self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        g.begin(number)
        self.player.click((1171, 44))
        self.assertFalse(g.installing)
        for wire in play.build(g.pins, plan, alternate=spare):
            self.connect(wire)

    def connect(self, wire):
        for contact in wire:
            self.player.click(board.point(contact))
        self.assertIn(wire, self.game.wires)

    def state(self):
        g = self.game
        return (g.snapshot(), g.view.crop.copy(), g.view.zoom, g.past.copy(), g.future.copy(),
                g.bits.copy(), g.start, g.indication, g.marked_wire, g.message, g.hints, g.best.copy())

    def check(self):
        self.player.check_circuit()
        self.frame()
        self.assertEqual(self.game.mode, "play")
        target = checked_contact(self.game)
        self.assertIsNotNone(target)
        return target

    def open_visit(self, target, anode, *, protection):
        g = self.game
        part = next(p for p in g.circuit.parts if p.led and p.pins[0] == anode)
        if protection:
            self.assertIn(anode, g.circuit.bare_leds)
        else:
            self.assertIs(g.circuit.reversed_led, part)
            self.assertEqual(target, g.pins[anode])
        g.view.change(1, board.point(target))
        self.frame()
        baseline = self.state()
        self.key(pg.K_h)
        visit = g.hint_visit
        self.assertIsNotNone(visit)
        self.assertIsInstance(visit.illustration, lamp_hint.LampTrace)
        self.assertEqual((visit.page, len(visit.lines), visit.target), (0, 3, target))
        self.assertEqual((visit.illustration.lamp, visit.illustration.protection, visit.illustration.selection),
                         (part, protection, 0))
        return visit, baseline

    def dismiss(self, baseline):
        g = self.game
        pos = g.view.screen(board.point(g.hint_visit.target))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.queued_click(pos)
        self.frame(.8)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.state(), baseline)

    def repair(self, plan, *, spare=False):
        g = self.game
        g.view.change(-5)
        self.frame()
        expected = play.build(g.pins, plan, alternate=spare)
        for wire in tuple(g.wires):
            if wire in expected:
                continue
            path = board.paths(g)[wire]
            lengths = arc_lengths(path)
            for step in range(8, int(lengths[-1]) - 8, 3):
                _, spot = along(path, lengths, step)
                if board.part_at(g, spot) is None and board.wire_at(g, spot) == wire:
                    self.player.click(spot, button=3)
                    break
            self.assertNotIn(wire, g.wires)
        for wire in expected:
            if wire not in g.wires:
                self.connect(wire)
        self.assertFalse(g.circuit.error)
        self.assertFalse(g.circuit.bare_leds)
        self.assertIsNone(g.circuit.reversed_led)

    def paid_pier_hint(self, number, *, joined, protected=None, coral=None):
        g = self.game
        before = g.snapshot(), g.past.copy(), g.marked_wire
        rating = max(1, g.rating - (number - g.hints))
        self.player.click(HELP_BUTTON.center)
        self.frame(.8)
        visit = g.hint_visit
        self.assertTrue(visit.paid)
        self.assertEqual((visit.title, len(visit.lines)), (f"Hint {number}", 2))
        self.assertEqual(visit.illustration.joined, joined)
        if protected is not None:
            self.assertEqual(visit.illustration.protected, protected)
        if coral is not None:
            self.assertEqual((visit.illustration.ohms, visit.illustration.branches), coral)
        self.assertEqual(tuple(visit.lines), tuple(g.hint_pages))
        self.assertNotRegex(" ".join(visit.lines), r"\b[RST][12]\b|Wire top|Connect K to|\+ to A[12]?|K[12]? to −")
        if g.number in (2, 4, 6):
            self.assertEqual(visit.board_bounds, board.BOARD)
            sidebar = g.c.screen.subsurface(pg.Rect(947, 506, 310, 115))
            plain = sidebar.copy()
            plain.fill(sidebar.get_at((0, 0)))
            self.assertEqual(pg.image.tobytes(sidebar, "RGB"), pg.image.tobytes(plain, "RGB"))
        for page, line in enumerate(visit.lines):
            self.frame(20)
            self.assertIs(g.hint_visit, visit)
            self.assertEqual((visit.page, visit.current_line), (page, line))
            self.key(pg.K_RETURN)
            self.frame(.8)
        self.assertIsNone(g.hint_visit)
        self.assertEqual((g.snapshot(), g.past, g.marked_wire), before)
        self.assertEqual((g.hints, g.rating), (number, rating))
        return visit.lines

    def test_pier_hints_follow_both_orders_and_review_the_current_loop_after_edits(self):
        g = self.game
        cases = (
            ("+ A", "R1 -", "K R2", False, "power rails"),
            ("R1 A", "K -", "+ R2", True, "skips the resistor"),
        )
        for first, second, last, spare, fault in cases:
            with self.subTest(first=first, spare=spare):
                self.start_level(1, first, spare=spare, steady=spare)
                self.assertIn("2 gaps left", self.paid_pier_hint(1, joined=1)[1])
                self.connect(play.build(g.pins, second, alternate=spare)[0])
                pages = self.paid_pier_hint(2, joined=2)
                self.assertIn("1 gap left", pages[1])
                self.player.click(REVIEW[1].center)
                self.assertEqual(g.speech(), pages[1])

                # The old second hint's first step shorts one layout and bypasses the resistor in the other.
                self.connect(play.build(g.pins, "+ R1", alternate=spare)[0])
                self.assertTrue(g.circuit.short or g.circuit.bare_leds)
                self.assertIn(fault, g.hint_pages[0])
                self.assertIn("Check circuit", g.speech())
                self.assertNotRegex(g.speech(), r"gap|\bR[12]\b|loop is closed")
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.frame()
                self.assertEqual(g.speech(), pages[1])
                self.connect(play.build(g.pins, last, alternate=spare)[0])
                self.assertTrue(g.ready and g.is_lit("A"))
                self.assertIn("Check circuit", g.speech())
                self.player.click(REVIEW[0].center)
                self.assertIn("loop is closed", g.speech())
                self.player.click(REVIEW[0].center)
                self.assertEqual((g.shown_hint, g.hint_page), (1, 1))
                self.assertIn("Check circuit", g.speech())
                self.player.check_circuit()
                self.assertEqual((g.mode, g.hints, g.rating), ("win", 2, 1))

    def test_pier_hints_distinguish_a_bare_lamp_from_a_working_lit_loop(self):
        cases = (("+ A, K -", None, "skips the resistor"), ("+ R1, R2 A, K -", 3, "loop is closed"))
        for plan, joined, clue in cases:
            with self.subTest(plan=plan):
                self.start_level(1, plan)
                self.assertEqual(bool(self.game.circuit.bare_leds), joined is None)
                self.assertEqual(self.game.ready, joined == 3)
                for number in (1, 2):
                    lines = self.paid_pier_hint(number, joined=joined)
                    self.assertIn(clue, lines[0])
                    self.assertNotIn("gap", lines[1])
                    self.assertIn("Check circuit", lines[1])

    def test_reversed_pier_lamp_only_accepts_choices_on_painted_practice(self):
        self.start_level(1, "+ R1, R2 K, A -")
        visit, baseline = self.open_visit(self.check(), "A", protection=False)
        trace = visit.illustration
        self.frame(.8)
        self.key(pg.K_2)
        self.queued_click(lamp_hint.CHOICES[1].center)
        self.assertEqual((visit.page, trace.selection), (0, 0))
        self.key(pg.K_RETURN)
        self.key(pg.K_KP_ENTER)
        self.key(pg.K_2)
        self.queued_click(lamp_hint.EXAMPLES[1].center)
        self.assertEqual((visit.page, trace.selection), (1, 0))
        self.frame(.01)
        self.queued_click(lamp_hint.EXAMPLES[1].center)
        self.assertEqual(trace.selection, 1)
        self.frame()
        self.key(pg.K_1, repeat=True)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.assertEqual(trace.selection, 1)
        self.key(pg.K_KP1)
        self.assertEqual(trace.selection, 0)
        self.player.click(lamp_hint.CHOICES[1].center)
        self.assertEqual(trace.selection, 1)
        self.key(pg.K_RETURN)
        self.frame()
        self.key(pg.K_1)
        self.player.click(lamp_hint.EXAMPLES[0].center)
        self.assertEqual((visit.page, trace.selection), (2, 1))
        self.dismiss(baseline)
        self.repair("+ R1, R2 A, K -")
        self.assertTrue(self.game.is_lit("A"))

    def test_named_reversed_fixtures_and_opposite_resistor_order(self):
        cases = (
            (1, "+ K, A R1, R2 -", "A", "+ A, K R1, R2 -"),
            (4, "+ R1 T1, R2 A1, T2 K2, K1 A2 -", "A2", "+ R1 T1, R2 A1, T2 A2, K1 K2 -"),
            (7, "A N1, N K, L R1, R2 -", "L", "A N1, N L, K R1, R2 -"),
        )
        for number, wrong, anode, correct in cases:
            with self.subTest(level=number):
                self.start_level(number, wrong, spare=True, steady=True)
                visit, baseline = self.open_visit(self.check(), anode, protection=False)
                self.frame()
                self.player.click(visit.controls[2].center)
                self.frame()
                self.key(pg.K_KP2)
                self.assertEqual((visit.page, visit.illustration.selection), (1, 1))
                self.dismiss(baseline)
                self.repair(correct, spare=True)
                self.assertTrue(self.game.is_lit(anode))

    def test_numbered_lamp_signs_stay_put_when_the_round_supply_swaps_sides(self):
        self.start_level(4, "+ R1 T1, R2 A1, T2 K2, K1 A2 -", spare=True)
        visit, before = self.open_visit(self.check(), "A2", protection=False)
        self.frame(.8)
        self.key(pg.K_RETURN)
        self.frame(.1)
        for choice in (pg.K_2, pg.K_1):
            self.key(choice)
            with (patch.object(polarity, "practice_pin", wraps=polarity.practice_pin) as pins,
                  patch.object(lamp_hint, "supply", wraps=lamp_hint.supply) as supplies):
                self.frame(.36)
            self.assertEqual([call.args[3] for call in supplies.call_args_list], [False, True, True, False])
            ends = [call.args[1:] for call in pins.call_args_list]
            self.assertEqual([(p, positive) for _, p, positive, _ in ends], [("A2", True), ("K2", False)] * 2)
            self.assertTrue(all(head is None for *_, head in ends[:2]))
            for (x, y), _, positive, head in ends:
                screen = self.game.c.screen
                self.assertEqual(screen.get_at((x - 27, y)), pg.Color(WHITE))
                self.assertEqual(screen.get_at((x - 27, y - 9)) == pg.Color(WHITE), positive)
                self.assertEqual(head is not None, choice == pg.K_2 and y == lamp_hint.EXAMPLES[1].centery)
        self.assertIn("In this row", visit.current_line)
        self.dismiss(before)

    def test_zoom_pairs_the_real_reversed_buoy_with_its_own_two_legs(self):
        self.start_level(4, "+ R1 T1, R2 A1, T2 K2, K1 A2 -", spare=True)
        visit, baseline = self.open_visit(self.check(), "A2", protection=False)
        self.frame(.8)
        self.key(pg.K_RETURN)
        self.frame()
        self.key(pg.K_2)
        self.key(pg.K_z)
        self.assertFalse(visit.zoomed)
        self.key(pg.K_RETURN)
        self.key(pg.K_z)
        self.assertFalse(visit.zoomed)
        self.frame()
        self.player.click(STRIP_ZOOM.center)
        self.frame()
        self.assertTrue(visit.zoomed)
        pins = visit.part_map
        self.assertEqual(pins.pin, "A2")
        self.assertFalse(pins.spare)
        self.assertEqual(pins.holes, {pin: self.game.pins[pin] for pin in ("A2", "K2")})
        for contact in pins.holes.values():
            self.assertTrue(pins.crop.collidepoint(board.point(contact)))
        self.assertFalse(self.game.is_lit("A2"))
        self.key(pg.K_LEFT)
        self.frame()
        self.assertFalse(visit.zoomed)
        self.assertEqual((visit.page, visit.illustration.selection), (1, 1))
        self.dismiss(baseline)

    def test_leg_plates_leave_room_for_each_fixture_and_its_whole_name(self):
        for level in ALL_LEVELS:
            for lamp in level.modules:
                if not lamp.led:
                    continue
                for pin in lamp.pins:
                    self.assertLessEqual(font(22, True).size(pin)[0], 46)
                for frame in range(7):
                    art = pixel_part(lamp, (True, frame), 4)
                    body = art.get_bounding_rect()
                    for side in (-1, 1):
                        # Include the outer gold rim and the small sliding marker.
                        plate = pg.Rect(0, 0, 102, 64)
                        plate.center = art.get_rect().centerx + side * polarity.PRACTICE_SPACING, 36
                        self.assertFalse(plate.colliderect(body), (lamp.fixture, frame, side))

    def test_coral_fork_free_explain_distinguishes_a_lit_chain_from_an_open_branch(self):
        series = (
            ("+ R1, R2 T1, T2 A, K -", "+ R1 T1, R2 T2 A, K -", False),
            ("+ A, K T2, T1 R2, R1 -", "+ A, K T2 R2, T1 R1 -", True),
        )
        g = self.game
        for plan, corrected, spare in series:
            with self.subTest(plan=plan):
                self.start_level(6, plan, spare=spare, steady=spare)
                self.assertTrue(g.is_lit("A"))
                self.assertEqual(self.check(), g.pins["T1"])
                before = self.state()
                self.key(pg.K_h)
                visit = g.hint_visit
                self.assertFalse(visit.paid)
                self.assertIn("one path", visit.lines[0])
                self.assertIn("split", visit.lines[1])
                self.assertIn("Try a break [B]", visit.lines[2])
                self.key(pg.K_ESCAPE)
                self.frame(.8)
                self.assertIsNone(g.hint_visit)
                self.assertEqual(self.state(), before)

                self.key(pg.K_b)
                self.frame()
                self.assertEqual(g.mode, "paths")
                self.key(pg.K_1)
                self.frame()
                self.assertFalse(any(g.preview.current.conducting(g.preview.opened)))
                self.assertEqual(sum(g.preview.goal.conducting(g.preview.opened)), 1)
                self.key(pg.K_ESCAPE)
                self.frame()
                self.assertEqual((g.snapshot(), g.hints), (before[0], 0))
                self.repair(corrected, spare=spare)
                self.player.check_circuit()
                self.player.finish_reef_check()
                self.assertEqual((g.mode, g.best[6]), ("win", 3))

        self.start_level(6, "+ R1, R2 A, K -, + T1")
        self.assertTrue(g.is_lit("A"))
        self.assertEqual(self.check(), g.pins["T2"])
        before = self.state()
        self.key(pg.K_h)
        self.assertIn("complete path", g.hint_visit.lines[1])
        self.assertNotIn("Try a break", " ".join(g.hint_visit.lines))
        self.key(pg.K_ESCAPE)
        self.frame(.8)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.state(), before)

    def test_coral_fork_paid_hints_restore_the_working_branch_and_follow_its_repair(self):
        cases = (
            ("+ A, K R2, R1 -, K T1", "T2", "T2 -", False),
            ("+ T2, T1 A, K -, R1 T1", "R2", "+ R2", True),
        )
        for plan, open_pin, last, spare in cases:
            with self.subTest(plan=plan):
                self.start_level(6, plan, spare=spare, steady=spare)
                g = self.game
                self.assertTrue(g.is_lit("A"))
                self.assertFalse(g.ready)
                self.assertEqual(self.check(), g.pins[open_pin])
                self.assertEqual([path.caption(6) for path in g.branch_picture], ["680 Ω", "340 Ω"])
                before = g.snapshot()
                for number in (1, 2):
                    pages = self.paid_pier_hint(number, joined=None, coral=(680, 1))
                    self.assertIn("680 Ω", pages[0])
                    self.assertIn("340 Ω", " ".join(pages))
                self.player.click(REVIEW[1].center)
                self.frame()
                g = self.player.reopen_island()
                self.app, self.game = self.player.app, g
                g.begin(6)
                self.assertTrue(g.drafts.restore(g))
                self.assertEqual((g.snapshot(), g.hints, g.shown_hint, g.hint_page), (before, 2, 2, 1))
                self.assertEqual(g.speech(), pages[1])

                # The old hint's first jumper would short the rails or bypass the working resistor.
                self.connect(play.build(g.pins, "+ R1")[0])
                if open_pin == "T2":
                    self.assertTrue(g.circuit.short)
                else:
                    self.assertEqual(g.circuit.bare_leds, {"A"})
                self.assertIn("Check circuit", g.speech())
                self.player.check_circuit()
                self.assertFalse(g.ready)
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.frame()
                self.assertEqual((g.snapshot(), g.speech()), (before, pages[1]))
                self.connect(play.build(g.pins, last, alternate=spare)[0])
                self.assertTrue(g.ready)
                actual, goal = g.branch_picture
                self.assertIsNone(goal)
                self.assertEqual((len(actual.lanes), actual.caption(6)), (2, "340 Ω"))
                self.assertIn("340 Ω", g.hint_pages[0])
                self.assertIn("Check circuit", g.speech())
                self.player.check_circuit()
                self.player.finish_reef_check()
                self.assertEqual((g.mode, g.hints, g.rating), ("win", 2, 1))

    def test_coral_fork_paid_hints_distinguish_series_from_parallel_with_the_lamp_lit(self):
        cases = (
            ("+ R1, R2 T1, T2 A, K -", 1360, None),
            ("+ A, K R2 T1, R1 T2 -", 340, 2),
        )
        for plan, ohms, branches in cases:
            with self.subTest(plan=plan):
                self.start_level(6, plan)
                self.assertTrue(self.game.is_lit("A"))
                self.assertEqual(self.game.ready, branches == 2)
                for number in (1, 2):
                    pages = self.paid_pier_hint(number, joined=None, coral=(ohms, branches))
                    self.assertIn(f"{ohms} Ω", pages[0])

    def test_coral_fork_target_preserves_lamp_order_with_a_resistor_in_parts(self):
        g = self.game
        for plan, before in (("+ A, K R2, R1 -", True), ("+ R2, R1 A, K -", False)):
            with self.subTest(before=before):
                self.start_level(6, plan)
                self.player.click(board.body(g, 1).center, button=3)
                self.assertTrue(g.installing and g.is_lit("A"))
                hint = g.live_paid_hint(2)
                lamp = next(part for part in g.level.modules if part.led)
                self.assertEqual(hint.goal.before, (lamp,) if before else ())
                self.assertEqual(hint.goal.after, () if before else (lamp,))

    def test_twin_buoys_paid_hints_follow_swapped_resistors_after_restore_and_undo(self):
        cases = (
            ("+ A2, K2 R2, R1 -, + T1, T2 A1", "green", "A2", "K1", "K1 -", False),
            ("+ T2, T1 A1, K1 -, R1 A2, K2 -", "red", "A1", "R2", "+ R2", True),
        )
        for plan, color, lamp, open_pin, last, spare in cases:
            with self.subTest(working=color):
                self.start_level(4, plan, spare=spare, steady=spare)
                g = self.game
                self.assertEqual(g.circuit.lit, {lamp})
                self.assertEqual(self.check(), g.pins[open_pin])
                before = g.snapshot()
                for number in (1, 2):
                    pages = self.paid_pier_hint(number, joined=None, protected=(lamp == "A1", lamp == "A2"))
                    self.assertIn(f"The {color} buoy has its own working path", pages[0])
                self.player.click(REVIEW[1].center)
                self.frame()
                g = self.player.reopen_island()
                self.app, self.game = self.player.app, g
                g.begin(4)
                self.assertTrue(g.drafts.restore(g))
                self.assertEqual((g.snapshot(), g.hints, g.shown_hint, g.hint_page), (before, 2, 2, 1))
                self.assertEqual(g.speech(), pages[1])

                # Tip 2 used to suggest this wire for red even when R protects green.
                self.connect(play.build(g.pins, "+ R1")[0])
                if lamp == "A2":
                    self.assertTrue(g.circuit.short)
                    self.assertIn("power rails", g.hint_pages[0])
                else:
                    self.assertEqual(g.circuit.bare_leds, {"A2"})
                    self.assertIn("resistor", g.hint_pages[0])
                self.assertIn("Check circuit", g.speech())
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.frame()
                self.assertEqual((g.snapshot(), g.speech()), (before, pages[1]))
                self.connect(play.build(g.pins, last, alternate=spare)[0])
                self.assertTrue(g.ready)
                self.assertEqual(g.circuit.lit, {"A1", "A2"})
                self.assertIn("Both buoys have their own working paths", g.hint_pages[0])
                self.assertIn("Check circuit", g.speech())
                self.player.check_circuit()
                self.assertEqual((g.mode, g.hints, g.rating), ("win", 2, 1))

    def test_twin_buoys_one_lit_loop_is_not_two_independent_paths(self):
        self.start_level(4, "+ R1, R2 A1, K1 T1, T2 A2, K2 -")
        self.assertEqual(self.game.circuit.lit, {"A1", "A2"})
        self.assertFalse(self.game.ready)
        self.check()
        for number in (1, 2):
            lines = self.paid_pier_hint(number, joined=None, protected=(False, False))
            self.assertIn("Both buoys light", lines[0])
            self.assertIn("share", lines[0])

    def test_twin_buoys_free_explain_uses_the_checked_series_loop(self):
        cases = (
            ("+ R1, R2 A1, K1 T1, T2 A2, K2 -", "+ R1, R2 A1, K1 -, + T1, T2 A2, K2 -", False),
            ("+ A2, K2 T2, T1 R2, R1 A1, K1 -", "+ A2, K2 T2, T1 -, + R2, R1 A1, K1 -", True),
        )
        g = self.game
        for series, corrected, spare in cases:
            with self.subTest(series=series):
                self.start_level(4, series, spare=spare, steady=spare)
                self.assertEqual(g.circuit.lit, {"A1", "A2"})
                target = self.check()
                self.assertEqual(g.marked_wire, g.pier_fix.wire)
                layout = g.snapshot()
                before = self.state(), g.drafts.path.read_bytes()
                self.key(pg.K_h)
                visit = g.hint_visit
                self.assertEqual((visit.target, visit.paid), (target, False))
                self.assertIn("one loop", visit.lines[0])
                self.assertIn("own path", visit.lines[1])
                self.assertIn("Try a break [B]", visit.lines[2])
                self.key(pg.K_ESCAPE)
                self.frame(.8)
                self.assertEqual((self.state(), g.drafts.path.read_bytes()), before)

                self.key(pg.K_b)
                self.frame()
                self.assertEqual(g.mode, "paths")
                self.key(pg.K_1)
                self.frame()
                self.assertFalse(any(g.preview.current.conducting(g.preview.opened)))
                self.assertEqual(sum(g.preview.goal.conducting(g.preview.opened)), 1)
                self.key(pg.K_ESCAPE)
                self.frame()
                self.assertEqual((g.snapshot(), g.hints), (layout, 0))
                self.repair(corrected, spare=spare)
                self.player.check_circuit()
                self.assertEqual((g.mode, g.best[4]), ("win", 3))

        base = "+ R1, R2 A1, K1 -, + T1, T2 A2"
        for plan in (base, base + ", K2 -, + A1", base + ", + -"):
            with self.subTest(other_fault=plan):
                self.start_level(4, plan)
                self.check()
                self.key(pg.K_h)
                self.assertFalse(g.hint_visit.paid)
                self.assertNotIn("one loop", g.hint_visit.lines[0])
                self.assertNotIn("Try a break [B]", " ".join(g.hint_visit.lines))
                self.key(pg.K_ESCAPE)
                self.frame()

    def test_twin_buoys_paid_hint_prompts_for_polarity_when_both_lamps_face_backwards(self):
        self.start_level(4, "+ R1, R2 K1, A1 -, + T1, T2 K2, A2 -")
        self.assertFalse(self.game.circuit.lit)
        self.assertIsNone(self.game.circuit.reversed_led)
        lines = self.paid_pier_hint(1, joined=None, protected=(False, False))
        self.assertIn("enter each buoy at + and leave at −", lines[0])
        self.assertIn("Check circuit", lines[1])

    def test_safe_passage_paid_hints_match_the_checked_loop_and_notice_a_new_short(self):
        g = self.game
        cases = (
            ("+ A, K R2, R1 -", 100, 220, "+ R1", False),
            ("+ A, K S2, S1 -", 220, 100, "+ S1", True),
        )
        for plan, present, missing, short, spare in cases:
            with self.subTest(present=present):
                self.start_level(2, plan, spare=spare, steady=spare)
                self.assertTrue(g.is_lit("A"))
                self.check()
                repair = g.pier_fix
                self.assertEqual(repair.insert.ohms, missing)
                for number in (1, 2):
                    pages = self.paid_pier_hint(number, joined=None)
                    self.assertIn(f"{present} Ω", pages[0])
                    self.assertIn("320 Ω", pages[0])
                    self.assertIn(f"{missing} Ω", pages[1])
                    self.assertEqual(g.pier_fix, repair)

                # Try the old + to R1 instruction and its mirror with the other resistor.
                self.connect(play.build(g.pins, short, alternate=spare)[0])
                self.assertTrue(g.circuit.short)
                self.assertIn("power rails", g.hint_pages[0])
                self.assertIn("Check circuit", g.hint_pages[1])
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.frame()
                self.assertEqual(g.hint_pages, pages)

    def test_safe_passage_paid_gap_survives_reopening_clear_and_undo(self):
        self.start_level(2, "R1 A, K -, R2 S1", spare=True)
        for number in (1, 2):
            pages = self.paid_pier_hint(number, joined=3)
            self.assertIn("1 gap left", pages[1])
        self.player.click(REVIEW[1].center)
        self.frame()
        before = self.game.snapshot()
        g = self.player.reopen_island()
        self.app, self.game = self.player.app, g
        g.begin(2)
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual((g.snapshot(), g.hints, g.shown_hint, g.hint_page), (before, 2, 2, 1))
        self.assertEqual(g.speech(), pages[1])

        self.player.click(CLEAR_WIRES.center)
        self.assertIn("4 gaps left", g.speech())
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.frame()
        self.assertEqual((g.snapshot(), g.speech()), (before, pages[1]))
        self.connect(play.build(g.pins, "+ R1")[0])
        self.assertEqual(g.circuit.bare_leds, {"A"})
        self.assertIn("Check circuit", g.speech())
        self.assertNotIn("gap", g.speech())
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.frame()
        self.assertEqual((g.snapshot(), g.speech()), (before, pages[1]))
        self.connect(play.build(g.pins, "+ S2", alternate=True)[0])
        self.assertTrue(g.ready and g.is_lit("A"))
        self.assertIn("loop is closed", g.hint_pages[0])
        self.assertIn("Check circuit", g.speech())
        self.player.check_circuit()
        self.assertEqual((g.mode, g.hints, g.rating), ("win", 2, 1))

    def test_safe_passage_paid_hint_sees_a_reversed_lamp_before_counting_links(self):
        self.start_level(2, "+ R1, R2 S1, S2 K, A -")
        self.assertIsNotNone(self.game.circuit.reversed_led)
        lines = self.paid_pier_hint(1, joined=None)
        self.assertIn("backwards", lines[0])
        self.assertIn("Check circuit", lines[1])

    def test_safe_passage_paid_hint_explains_the_lit_parallel_path(self):
        self.start_level(2, "+ A, K S2, S1 -, R2 S2, R1 S1")
        self.assertTrue(self.game.is_lit("A"))
        self.assertFalse(self.game.ready)
        lines = self.paid_pier_hint(1, joined=None)
        self.assertIn("The lamp lights", lines[0])
        self.assertIn("share one path", lines[0])
        self.assertNotIn("gap", lines[1])

    def test_safe_passage_explains_the_actual_missing_resistor_before_a_free_repair(self):
        g = self.game
        for plan, present, missing, spare, lift in (
            ("+ R1, R2 A, K -", 100, 220, False, 0),
            ("+ A, K S2, S1 -", 220, 100, True, 1),
        ):
            with self.subTest(plan=plan):
                self.start_level(2, plan, spare=spare, steady=spare)
                target = self.check()
                repair = g.pier_fix
                self.assertEqual((repair.end, repair.insert.ohms), (target, missing))
                self.assertIn("Find shows a current wire end. Move lifts that end.", g.indication[2])
                if lift:
                    self.key(pg.K_TAB)
                    self.frame()
                    target = checked_contact(g)
                    self.assertIn("Find shows a current wire end. Move lifts that end.", g.indication[2])
                self.assertEqual(target, repair.wire[lift])
                self.assertEqual(target not in g.pins.values(), spare)
                before, saved = self.state(), g.drafts.path.read_bytes()
                self.key(pg.K_h)
                self.frame(.8)
                visit = g.hint_visit
                self.assertFalse(visit.paid)
                self.assertEqual(visit.target, target)
                self.assertIn(f"{present} Ω", visit.current_line)
                self.assertIn("320 Ω", visit.current_line)
                self.key(pg.K_RETURN)
                self.frame()
                drawing = visit.illustration
                self.assertIsInstance(drawing, SeriesRepairGuide)
                self.assertEqual((drawing.resistor.ohms, drawing.missing), (present, repair.insert))
                self.assertEqual(drawing.lamp.pins, ("A", "K"))
                self.assertEqual(drawing.parts[0], drawing.lamp if plan.startswith("+ A") else drawing.resistor)
                self.assertEqual(visit.illustrated_page, 1)
                self.assertIn(f"{missing} Ω", visit.current_line)
                self.key(pg.K_RETURN)
                self.frame()
                self.assertEqual(visit.illustrated_page, 2)
                self.assertIn("dark", visit.current_line.lower())
                self.assertIn("both ends", visit.current_line.lower())
                self.assertIn("Check", visit.current_line)
                self.dismiss(before)
                self.assertEqual((g.drafts.path.read_bytes(), g.pier_fix, g.rating), (saved, repair, 3))

                first, second = repair.insert.pins
                self.player.click(MOVE_MARKED[lift].center)
                self.assertEqual(g.move_destination, g.pins[first])
                self.player.click(board.point(g.pins[first]))
                self.assertFalse(g.is_lit("A"))
                self.assertIn("dark", g.speech())
                self.player.click(board.point(g.pins[second]))
                self.player.click(board.point(repair.wire[lift]))
                self.assertTrue(g.is_lit("A"))
                self.player.check_circuit()
                self.assertEqual((g.mode, g.rating, g.hints), ("win", 3, 0))

    def test_safe_passage_requires_a_verified_cut_before_offering_the_insertion(self):
        for plan in ("+ -, + R1, R2 A, K -", "+ A, K -", "+ R1, R2 A, K -, R2 S1"):
            with self.subTest(plan=plan):
                self.start_level(2, plan)
                self.check()
                self.assertIsNone(self.game.pier_fix)
                self.key(pg.K_h)
                self.frame(.8)
                self.assertNotIsInstance(self.game.hint_visit.illustration, SeriesRepairGuide)
                self.key(pg.K_ESCAPE)
                self.frame(.8)

    def test_safe_passage_marks_a_removal_that_preserves_the_series_loop(self):
        for plan, cut, spare in (
            ("+ R1, R2 A, K S1, K -, S2 -", "K -", False),
            ("+ R2, R1 S2, S1 A, K -, R1 A", "R1 A", True),
        ):
            with self.subTest(plan=plan):
                self.start_level(2, plan, spare=spare, steady=spare)
                g = self.game
                jumper, = play.build(g.pins, cut, alternate=spare)
                if not spare:
                    witness, = play.build(g.pins, "S2 -")
                    self.assertEqual(g.circuit.fault_wire, witness)
                before = g.wires.copy()
                self.assertIn(self.check(), jumper)
                self.assertEqual(g.wire_marker, jumper)
                self.assertIn("bypasses the 220 Ω resistor", g.message)

                self.key(pg.K_h)
                self.frame(.8)
                self.assertFalse(g.hint_visit.paid)
                self.assertIn(g.hint_visit.target, jumper)
                self.key(pg.K_ESCAPE)
                self.frame(.8)
                self.player.click(REMOVE_MARKED.center)
                self.assertTrue(g.ready)
                self.assertEqual(g.wires, {w: color for w, color in before.items() if w != jumper})

                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual(g.wires, before)
                self.assertIn(self.check(), jumper)
                g.path.write_text('{"0": 0, "1": 3}', encoding="utf-8")
                g.show_map()
                g = self.player.reopen_island()
                self.app, self.game = self.player.app, g
                self.player.click_stop(2)
                self.assertEqual((g.mode, g.number), ("play", 2))
                self.assertEqual(g.wire_marker, jumper)
                self.assertEqual(g.wires, before)
                self.player.click(REMOVE_MARKED.center)
                self.player.check_circuit()
                self.assertEqual((g.mode, g.rating, g.hints), ("win", 3, 0))

    def test_safe_passage_keeps_the_diagnosis_if_no_single_cut_works(self):
        self.start_level(2, "+ R1, R2 A, K S1, K -, S2 -")
        g = self.game
        spare_return, = play.build(g.pins, "K -", alternate=True)
        self.connect(spare_return)
        witness = g.circuit.fault_wire
        self.assertIn(self.check(), witness)
        self.assertEqual(g.wire_marker, witness)
        self.assertIsNone(g.pier_fix)

    def test_pier_bare_explanation_can_follow_a_verified_wire_at_either_leg(self):
        cases = (
            (False, "+ R1, R2 A, K -, + A", "A", "+ R1, R2 A, K -"),
            (True, "+ A, K -, + R1, R2 -", "K", "+ A, K R1, R2 -"),
        )
        g = self.game
        for spare, wrong, leg, correct in cases:
            with self.subTest(leg=leg):
                self.start_level(1, wrong, spare=spare, steady=spare)
                target = self.check()
                self.assertEqual(board.strip(target), board.strip(g.pins[leg]))
                self.assertIn(target, g.marked_wire)
                self.assertIsNone(g.circuit.reversed_led)
                visit, baseline = self.open_visit(target, "A", protection=True)
                self.frame(.8)
                self.player.click(visit.controls[2].center)
                self.frame()
                self.player.click(lamp_hint.EXAMPLES[1].center)
                self.assertEqual(visit.illustration.selection, 1)
                self.key(pg.K_RETURN)
                self.frame()
                self.key(pg.K_z)
                self.frame()
                self.assertTrue(visit.zoomed)
                pins = visit.part_map
                self.assertEqual(pins.pin, leg)
                self.assertEqual(pins.spare, target != g.pins[leg])
                self.assertEqual(visit.zoom_view.address, board.address(target))
                self.assertTrue(pins.crop.collidepoint(board.point(target)))
                self.assertEqual(pins.holes[leg], g.pins[leg])
                self.dismiss(baseline)
                self.repair(correct, spare=spare)
                self.assertTrue(g.is_lit("A"))

    def test_zoom_keeps_the_whole_moved_lamp_and_the_spare_hole_four_rows_away(self):
        g = self.game
        self.start_level(1, "")
        index = next(i for i, part in enumerate(g.level.modules) if part.led)
        self.player.click(board.body(g, index).center, button=3)
        self.frame(.5)
        self.player.click(board.card(g, index).center)
        self.frame(.5)
        self.player.click(board.block((0, 28, 5)).center)
        self.frame(.5)
        self.assertEqual(board.address(g.pins["K"]), "B1 / F30")
        for wire in play.build(g.pins, "+ A, K -, + R1, R2 -", alternate=True):
            self.connect(wire)
        target = self.check()
        self.assertEqual(board.address(target), "B1 / J30")
        visit, baseline = self.open_visit(target, "A", protection=True)
        self.frame(.8)
        for key in (pg.K_RETURN, pg.K_RETURN, pg.K_z):
            self.key(key)
            self.frame()
        self.assertTrue(visit.zoomed)
        crop = visit.part_map.crop
        self.assertTrue(crop.contains(board.mounted_area(g, index)))
        self.assertTrue(crop.contains(pg.Rect(board.point(target), (1, 1)).inflate(36, 36)))
        zoom = visit.zoom_view
        self.assertLess(zoom.strip_end, zoom.focus[1])
        for point, y in ((target, zoom.focus[1]), (g.pins["K"], zoom.strip_end)):
            source = pg.Vector2(board.point(point)) - crop.topleft
            self.assertEqual(zoom.photo.get_at((zoom.focus[0], y)), visit.part_map.photo.get_at(source))
        self.dismiss(baseline)

    def test_dark_logic_row_can_still_have_an_unprotected_path(self):
        g = self.game
        self.start_level(8, "A P1, B P2, P L, K -", steady=True)
        target = self.check()
        self.assertEqual(target, g.pins["L"])
        self.assertEqual([row.inputs for row in g.circuit.rows if "L" in row.unprotected], ["11"])
        self.assertFalse(g.live.unprotected)
        self.assertFalse(g.is_lit("L"))
        visit, baseline = self.open_visit(target, "L", protection=True)
        self.assertIn("A=1, B=1", visit.lines[0])
        self.frame()
        self.key(pg.K_RETURN)
        self.frame()
        self.key(pg.K_2)
        self.assertEqual(visit.illustration.selection, 1)
        self.assertFalse(g.is_lit("L"))
        self.key(pg.K_RETURN)
        self.frame()
        self.key(pg.K_z)
        self.frame()
        self.assertTrue(visit.zoomed)
        self.assertEqual(visit.part_map.pin, "L")
        self.assertIn("A=1, B=1", visit.part_map.note)
        self.assertFalse(g.is_lit("L"))
        self.dismiss(baseline)
        self.repair("A P1, B P2, P L, K R1, R2 -")
        self.key(pg.K_1)
        self.key(pg.K_2)
        self.assertTrue(g.is_lit("L"))

    def test_freeze_frame_can_protect_either_lamp_lead_without_another_tick(self):
        g = self.game
        for spare, plan in (
            (False, "A D0, Q0 R1, R2 L, K -"),
            (True, "A D0, Q0 L, K R1, R2 -"),
        ):
            with self.subTest(spare=spare):
                self.start_level(40, "A D0, Q0 L, K -", spare=spare, steady=spare)
                self.player.click(g.input_rect(0).center)
                self.key(pg.K_t)
                self.frame()
                self.assertEqual(g.bits["Q0"], 1)
                self.assertFalse(g.is_lit("L"))
                target = self.check()
                self.assertEqual(target, g.pins["L"])
                if spare:
                    g.begin(40)
                    self.assertTrue(g.drafts.restore(g))
                    self.frame()
                    self.assertEqual(g.bits["Q0"], 1)
                    self.assertEqual(checked_contact(g), target)
                self.assertIn("Replace a wire at L or K with a path through the resistor. Q0 holds 1.", g.indication[2])
                self.assertIsNone(g.marked_wire)
                _, baseline = self.open_visit(target, "L", protection=True)
                self.key(pg.K_ESCAPE)
                self.frame(.8)
                self.assertIsNone(g.hint_visit)
                self.assertEqual(self.state(), baseline)
                self.repair(plan, spare=spare)
                self.assertEqual(g.bits["Q0"], 1)
                self.assertTrue(g.is_lit("L"))
                self.player.click(g.input_rect(0).center)
                self.assertTrue(g.is_lit("L"))
                self.key(pg.K_t)
                self.frame()
                self.assertEqual(g.bits["Q0"], 0)

    def test_freeze_frame_prefers_the_joined_resistor_clue_for_a_shunt(self):
        self.start_level(40, "A D0, Q0 L, K R1, R1 R2, R2 -", steady=True)
        g = self.game
        self.player.click(g.input_rect(0).center)
        self.key(pg.K_t)
        self.frame()
        self.assertEqual(self.check(), g.pins["L"])
        self.assertIn("R1 and R2 share a connection. Trace what joins them. Q0 holds 1.", g.indication[2])
        self.assertIsNone(g.marked_wire)
        self.repair("A D0, Q0 L, K R1, R2 -")
        self.assertEqual(g.bits["Q0"], 1)
        self.assertTrue(g.is_lit("L"))

    def test_bare_lamp_takes_priority_over_a_different_reversed_fixture(self):
        g = self.game
        self.start_level(35, "A L1 N1, N K0, L0 R1, R2 -, K1 -")
        target = self.check()
        self.assertIn("is reversed", g.circuit.error)
        self.assertIsNone(g.circuit.reversed_led)
        self.assertEqual(g.circuit.bare_leds, {"L1"})
        self.assertEqual(target, g.pins["L1"])
        visit, baseline = self.open_visit(target, "L1", protection=True)
        self.assertEqual(visit.illustration.lamp.pins, ("L1", "K1"))
        self.frame(.8)
        self.dismiss(baseline)

    def test_open_short_and_ambiguous_wiring_keep_their_original_explanations(self):
        cases = (
            (1, "+ K, A -"),  # Reversing alone would create an unprotected path.
            (1, "+ R1, R2 A"),  # Open return, with no complete lamp path.
            (2, "+ -"),  # Supply short takes priority.
            (4, "+ R1 T1, R2 A1, T2 K2, A2 -"),  # Open red branch and backwards green.
            (4, "+ R1 T1, R2 K1, T2 K2, A1 A2 -"),  # Two reversals need two repairs.
        )
        for number, plan in cases:
            with self.subTest(level=number, plan=plan):
                self.start_level(number, plan)
                target = self.check()
                self.assertIsNone(self.game.circuit.reversed_led)
                self.assertIsNone(lamp_hint.lamp_at(self.game, target))
                self.key(pg.K_h)
                self.assertIsNotNone(self.game.hint_visit)
                self.assertNotIsInstance(self.game.hint_visit.illustration, lamp_hint.LampTrace)
                self.key(pg.K_ESCAPE)
                self.frame(.8)
