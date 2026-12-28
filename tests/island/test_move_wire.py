"""Moving one end of an existing jumper is a reversible breadboard edit."""

import unittest

import pygame as pg

from battery_quest.common.console import GOLD
from battery_quest.common.wiring import hole, normalized_wire, strip
from battery_quest.island import board_pages
from battery_quest.island import island_board as board
from battery_quest.island.gate_display import gate_values
from battery_quest.island.island_editor import FIND_SUPPLY, MOVE_MARKED, WIRE_ENDS, wire_preview
from battery_quest.sandbox import sandbox_library
from tests.island import test_campaign as play


class MoveWire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.p = play.CampaignChecks()
        self.addCleanup(self.p.doCleanups)
        self.p.setUp()
        self.g = self.p.g
        self.click = self.p.click
        self.key = self.p.meter_key

    def wire(self, *ends):
        for end in ends:
            h = self.g.pins[end] if isinstance(end, str) else end
            self.assertEqual(self.g.page, h[1])
            self.click(self.g.view.screen(board.point(h)))

    def pair(self, first, second):
        return normalized_wire(self.g.pins[first], self.g.pins[second])

    def hover(self, pos):
        self.p.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        self.p.app.draw()
        self.p.app.advance(.4)
        self.p.app.draw()

    def move(self, pin):
        g = self.g
        old = g.selected
        self.click(WIRE_ENDS[old.index(g.pins[pin])].center)
        self.assertEqual(g.moving_wire, old)
        self.assertIsNone(g.selected)
        self.assertIn(old, g.circuit.wires)
        self.assertNotIn(old, g.wiring_circuit.wires)

    def test_hover_previews_the_same_end_as_move_and_keeps_the_four_not_contacts_readable(self):
        g = self.g
        g.begin(7)
        self.p.place_wires(7)
        gate = next(m for m in g.level.modules if m.enable)
        self.wire("N", "L")
        wire = g.selected
        self.hover((335, 64))

        def labels():
            for pin in gate.terminals:
                x, y = board.point(g.pins[pin])
                yield pg.image.tobytes(self.p.surface.subsurface((x - 9, y - 6, 18, 12)), "RGB")

        before = g.snapshot(), len(g.past), g.drafts.path.read_bytes(), tuple(labels())
        for j, end in enumerate(wire):
            self.hover(WIRE_ENDS[j].center)
            self.assertEqual((g.preview_end, g.moving_end), (end, end))
            self.assertFalse(g.moving_wire)
            self.assertEqual((g.snapshot(), len(g.past), g.drafts.path.read_bytes(), tuple(labels())), before)
            for h, ink in ((end, GOLD), (wire[1 - j], "#55c4ff")):
                x, y = board.point(h)
                self.assertEqual(self.p.surface.get_at((x, y - 14)), pg.Color(ink))
        self.hover((335, 64))
        self.assertIsNone(g.preview_end)
        self.move("N")
        self.assertEqual(g.moving_end, g.pins["N"])
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.moving_end)
        self.assertEqual((g.snapshot(), len(g.past)), before[:2])

    def test_start_at_l_finds_out_and_escape_keeps_the_low_signal_diagnosis(self):
        g = self.g
        g.begin(7)
        self.p.place_wires(7)
        g.remove(self.pair("N", "L"))
        self.key(pg.K_1, repeat=True)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.assertEqual(g.bits["A"], 0)
        self.key(pg.K_1)
        self.assertEqual(g.live.levels["N"], 0)
        self.p.check_circuit()
        self.assertEqual(g.repair_socket, g.pins["L"])
        before = g.snapshot(), len(g.past), g.message
        for cancel in (True, False):
            self.click(g.case_wire_button.center)
            self.assertEqual(g.start, g.pins["L"])
            self.assertEqual(g.lamp_gap, ("N", "L"))
            self.key(pg.K_1)
            self.assertEqual(g.bits["A"], 1)
            self.click(g.case_wire_button.center)
            self.assertGreater(g.view.zoom, 1)
            self.assertTrue(g.view.crop.collidepoint(board.point(g.pins["N"])))
            if cancel:
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), len(g.past), g.message), before)
                self.assertEqual(g.repair_socket, g.pins["L"])
                self.assertFalse(g.start or g.lamp_gap)
        self.wire("N")
        self.assertEqual(g.live.actual, "0")
        self.assertFalse(g.circuit.error or g.indication or g.hints or g.reviewed_hole)
        self.key(pg.K_1)
        self.assertTrue(g.is_lit("L"))

    def test_only_the_enable_branch_moves_when_a_powers_en_and_the_input(self):
        g = self.g
        g.begin(7)
        self.p.place_wires(7)
        gate = next(m for m in g.level.modules if m.enable)
        g.remove(self.pair("N-", "-"))
        self.wire("A", "N-")
        self.assertEqual(gate_values(g, gate), ((0, 1), (True, True)))
        self.assertEqual(g.circuit.enable_fault, ("N-", "A"))
        self.key(pg.K_1)
        self.assertIsNone(gate_values(g, gate)[0][-1])
        self.p.check_circuit()
        bad = self.pair("A", "N-")
        self.assertEqual(g.wire_marker, bad)
        self.assertEqual(g.rail_move, (g.pins["A"], g.pins["-"]))
        self.assertIsNone(g.repair_socket)
        self.click(MOVE_MARKED[bad.index(g.pins["A"])].center)
        self.assertEqual(g.start, g.pins["N-"])
        self.wire("-")
        self.assertIn(self.pair("A", "N1"), g.wires)
        self.assertNotIn(bad, g.wires)
        self.assertEqual(gate_values(g, gate), ((1, 0), (True, True)))
        self.assertFalse(g.circuit.error or g.circuit.enable_fault or g.hints)

    def test_dense_board_highlights_only_the_inspected_signals_and_preserves_hit_order(self):
        g = self.g
        g.begin(50)
        self.p.place_wires(50)
        self.hover((335, 64))
        before = g.snapshot(), board.paths(g), g.bits.copy()
        red = board.wire_color(g, next(w for w in g.wires if g.pins["+"] in w))

        def pixels():
            surface = self.p.surface.subsurface(board.BOARD)
            return pg.mask.from_threshold(surface, pg.Color(red), (1, 1, 1, 255)).count()

        normal = pixels()
        i = next(j for j, m in enumerate(g.level.modules) if m.op == "AND")
        self.hover(board.body(g, i).center)
        self.assertEqual(g.inspected_gate, i)
        self.assertLess(pixels(), normal)
        self.assertEqual((g.snapshot(), board.paths(g), g.bits), before)
        self.hover((335, 64))
        self.assertIsNone(g.inspected_gate)
        self.assertEqual(pixels(), normal)

    def test_move_from_a_rail_preserves_color_draw_order_and_undo(self):
        g = self.g
        g.begin(1)
        self.click((1171, 44))
        self.wire("+", "A", "K", "-", "R2", "-", "K", "-")
        self.click((637, 641))
        old = self.pair("K", "-")
        new = self.pair("K", "R1")
        before = dict(g.wires)
        edits = len(g.past)
        self.assertEqual(before[old], "Violet")
        self.move("-")
        self.assertEqual(g.start, g.pins["K"])
        self.assertTrue(g.circuit.bare_leds)
        self.assertFalse(g.wiring_circuit.bare_leds)
        self.assertIsNone(wire_preview(g.wiring_circuit, g.start, g.pins["R1"]))
        self.wire("R1")
        self.assertIsNone(g.moving_wire)
        self.assertTrue(g.ready)
        self.assertEqual(g.wires[new], "Violet")
        self.assertEqual(list(g.wires), [new if w == old else w for w in before])
        self.assertEqual(len(g.past), edits + 1)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.wires, before)
        self.click((140, 642))
        self.p.check_circuit()
        self.assertEqual((g.mode, g.rating), ("win", 3))

    def test_cancelling_either_end_never_consumes_an_edit_or_changes_the_save(self):
        g = self.g
        g.begin(1)
        self.p.place_wires(1)
        before = g.snapshot(), len(g.past), g.drafts.path.read_bytes()
        for action in ("old", "fixed", "key", "escape", "cancel"):
            self.wire("K", "R1")
            self.move("K")
            if action in ("old", "fixed"):
                self.wire("K" if action == "old" else "R1")
            elif action == "key":
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
            elif action == "escape":
                self.key(pg.K_ESCAPE)
            else:
                self.click((54, 642))
            self.assertIsNone(g.moving_wire)
            self.assertIsNone(g.start)
            self.assertEqual((g.snapshot(), len(g.past), g.drafts.path.read_bytes()), before)

    def test_a_duplicate_drop_cannot_merge_wires_or_overwrite_color(self):
        g = self.g
        g.begin(4)
        self.p.place_wires(4)
        self.wire("+", "R1")
        before = g.snapshot(), len(g.past)
        self.move("R1")
        self.wire("T1")
        self.assertIn("already exists", g.message)
        self.assertEqual(g.moving_wire, self.pair("+", "R1"))
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.key(pg.K_ESCAPE)
        self.wire("+", "T1")
        g.move_end(self.pair("+", "R1"), g.pins["R1"])
        self.assertEqual(g.selected, self.pair("+", "T1"))
        self.assertIsNone(g.moving_wire)

    def test_noncontacts_keep_a_loose_end_until_a_crossed_socket_or_explicit_cancel(self):
        self.g = s = self.p.open_sandbox()
        upper, lower = hole(0, 10, 1), hole(0, 10, 7)
        self.wire(upper, lower)
        route = normalized_wire(upper, lower)
        path_x = board.paths(s)[route][1][0]
        gap_y = (board.point(hole(0, 10, 4))[1] + board.point(hole(0, 10, 5))[1]) // 2
        midspan = path_x, gap_y
        empty = board.point(hole(0, 20, 0))[0], gap_y
        crossed = hole(0, 10, 2)
        crossing = path_x, board.point(crossed)[1]
        self.assertEqual(board.wire_at(s, midspan), route)
        self.assertIsNone(board.wire_at(s, empty))
        self.assertEqual(board.wire_at(s, crossing), route)
        self.click(midspan)
        self.assertEqual(s.selected, route)
        self.key(pg.K_ESCAPE)

        self.click(board_pages.ADD.center)
        remote = hole(1, 7, 0)
        self.wire(remote)
        self.click(board_pages.PREVIOUS.center)
        before = s.snapshot(), list(s.past), list(s.future), s.path.read_bytes()
        for miss in (midspan, empty):
            self.assertEqual(board.target_at(s, miss), (None, None))
            self.click(miss)
            self.assertEqual((s.start, s.selected), (remote, None))
            self.assertIn("From B2", s.input_message)
            self.assertIn("No pin or hole here", s.input_message)
            self.assertEqual((s.snapshot(), s.past, s.future, s.path.read_bytes()), before)

        self.assertEqual(board.target_at(s, crossing), (crossed, None))
        self.click(crossing)
        self.assertIn(normalized_wire(remote, crossed), s.wires)
        self.assertEqual(len(s.past), len(before[1]) + 1)
        self.assertIsNone(s.input_message)

        local = hole(0, 20, 0)
        before = s.snapshot(), list(s.past), s.path.read_bytes()
        for cancel in ("right click", "Escape", "Cancel"):
            with self.subTest(cancel=cancel):
                self.wire(local)
                self.click(empty)
                self.assertEqual(s.start, local)
                if cancel == "right click":
                    self.click(midspan, button=3)
                elif cancel == "Escape":
                    self.key(pg.K_ESCAPE)
                else:
                    self.click((54, 642))
                self.assertIsNone(s.start)
                self.assertEqual((s.snapshot(), s.past, s.path.read_bytes()), before)

    def test_find_a_remote_contact_move_it_to_another_board_and_check(self):
        g = self.g
        g.begin(1)
        self.click((905, 642))
        self.click(board.card(g, 0).center)
        self.click(board.block(7).center)
        self.click((751, 642))
        self.click((1171, 44))
        self.wire("R2", "-", "+")
        self.click((860, 642))
        self.wire("A", "K")
        self.click((751, 642))
        self.wire("-", "-")
        self.click((860, 642))
        self.wire("K")
        self.hover(WIRE_ENDS[g.selected.index(g.pins["-"])].center)
        self.assertEqual((g.preview_end, g.page), (g.pins["-"], 1))
        badge = board.paths(g)[g.selected][-1]
        self.assertEqual(board.wire_at(g, badge), g.selected)
        self.move("-")
        self.assertEqual((g.page, g.start), (0, g.pins["K"]))
        self.wire("R1")
        self.assertIn(self.pair("K", "R1"), g.wires)
        self.assertTrue(g.ready)

    def test_repair_starts_on_the_marked_spare_hole_and_cancel_restores_the_diagnosis(self):
        g = self.g
        g.begin(22)
        g.start_repair()
        self.p.check_circuit()
        old = g.wire_marker
        before = g.snapshot(), g.message, len(g.past)
        for i, key in enumerate((pg.K_ESCAPE, pg.K_z)):
            self.click(WIRE_ENDS[i].center)
            self.assertEqual(g.indication[0], board.point(old[i]))
            self.hover(MOVE_MARKED[1 - i].center)
            self.assertEqual(g.preview_end, old[1 - i])
            self.assertEqual(g.indication[0], board.point(old[i]))
            self.click(MOVE_MARKED[i].center)
            self.assertEqual((g.moving_wire, g.start), (old, old[1 - i]))
            self.assertIsNone(g.wire_marker)
            miss = board.BOARD.center
            self.assertEqual(board.target_at(g, miss), (None, None))
            self.assertIsNone(board.part_at(g, miss))
            self.assertIsNone(board.rail_gap(miss, g.page))
            pending = g.wire_return, g.wiring_circuit, g.repair_origin
            self.click(g.view.screen(miss))
            self.assertEqual((g.moving_wire, g.start), (old, old[1 - i]))
            self.assertEqual((g.wire_return, g.wiring_circuit, g.repair_origin), pending)
            self.assertEqual((g.snapshot(), len(g.past)), (before[0], before[2]))
            self.key(key, mod=pg.KMOD_CTRL if key == pg.K_z else 0)
            self.assertEqual(g.wire_marker, old)
            self.assertEqual((g.snapshot(), g.message, len(g.past)), before)
        i = next(j for j, h in enumerate(old) if strip(h) == strip(g.pins["S2"]))
        self.click(MOVE_MARKED[i].center)
        self.wire("M")
        self.assertFalse(g.circuit.error)
        self.assertAlmostEqual(g.reading[0], 1)
        self.assertEqual(len(g.past), before[2] + 1)
        g.move_end(old, old[i], marked=True)
        self.assertFalse(g.moving_wire)
        self.key(pg.K_v)
        self.p.check_circuit()
        self.assertEqual((g.mode, g.rating), ("win", 3))

    def test_short_between_boards_can_move_directly_without_stealing_the_probe_controls(self):
        self.g = s = self.p.open_sandbox()
        self.wire("+")
        self.click((904, 642))
        self.wire(hole(1, 10, 1), hole(1, 10, 3))
        self.click((755, 642))
        self.wire("-")
        self.click(sandbox_library.RUN.center)
        old = s.wire_marker
        i = next(j for j, h in enumerate(old) if h[1] == 0)
        self.click(MOVE_MARKED[i].center)
        self.assertEqual((s.page, s.moving_wire, s.start), (0, old, old[1 - i]))
        self.wire(hole(0, 15, 2))
        self.assertFalse(s.circuit.short)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(s.circuit.short)
        self.key(pg.K_m)
        self.wire("+", "-")
        probes = list(s.tips)
        self.click(sandbox_library.RUN.center)
        self.assertEqual(s.wire_marker, old)
        self.hover(MOVE_MARKED[i].center)
        self.assertIsNone(s.preview_end)
        s.move_end(old, old[i], marked=True)
        self.assertIsNone(s.moving_wire)
        self.assertEqual(s.tips, probes)
        self.click((820, 695))
        self.assertEqual((s.tips, s.manual_reading), (probes, "5.00 V"))

    def test_echo_repair_keeps_pin_four_and_moves_ground_to_negative_five(self):
        g = self.g
        g.begin(25)
        g.start_repair()
        self.p.check_circuit()
        bad = g.wire_marker
        ground, keep = sorted(bad, key=lambda h: h[3])
        self.assertEqual(strip(ground), strip(g.pins["-"]))
        self.assertEqual(strip(keep), strip(g.pins["4"]))
        self.assertEqual(g.rail_move, (ground, g.pins["Z"]))
        self.assertIn("Keep pin 4", g.indication[2])
        self.click(MOVE_MARKED[bad.index(keep)].center)
        self.assertIn("Short", wire_preview(g.wiring_circuit, g.start, g.pins["Z"]))
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.wire_marker, bad)
        self.click(MOVE_MARKED[bad.index(ground)].center)
        self.assertEqual(g.start, keep)
        self.wire("Z")
        self.assertEqual(g.amplifier.negative, "Z")
        self.assertFalse(g.rail_move)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertIn(bad, g.wires)
        self.assertEqual(g.amplifier.negative, "-")

    def test_echo_supply_is_locatable_on_another_board_without_moving_pin_four(self):
        g = self.g
        g.begin(25)
        g.place_all()
        for pin, source, message in (
            ("4", "+", "Pin 4 would be at +5 V. It needs −5 V from Z."),
            ("4", "-", "Pin 4 would be at ground (0 V). It needs −5 V from Z."),
            ("7", "Z", "Pin 7 would be at −5 V. It needs +5 V."),
            ("7", "-", "Pin 7 would be at ground (0 V). It needs +5 V."),
        ):
            with self.subTest(pin=pin, source=source):
                self.assertEqual(wire_preview(g.circuit, g.pins[pin], g.pins[source]), message)
                self.assertEqual(wire_preview(g.circuit, g.pins[source], g.pins[pin]), message)
        wrong_feed = normalized_wire(g.pins["4"], g.pins["+"])
        trial = g.evaluate_wiring((wrong_feed,))
        self.assertIsNone(wire_preview(trial, g.pins["4"], hole(0, 29, 9)))
        self.click(board.body(g, 1).center)
        self.click((903, 640))
        self.click(board.block(16).center)
        self.click((748, 640))
        self.wire("4")
        self.click(FIND_SUPPLY.center)
        self.assertEqual((g.page, g.view.framed, g.start), (1, 1, g.pins["4"]))
        self.wire("Z")
        self.assertEqual(g.amplifier.negative, "Z")

    def test_bad_not_enable_marks_the_supply_end_and_keeps_the_pin_when_repaired(self):
        g = self.g
        g.begin(31)
        self.p.place_wires(31)
        g.remove(self.pair("F-", "-"))
        self.wire("F-", "+")
        bad = self.pair("F-", "+")
        self.p.check_circuit()
        self.assertEqual(g.live.actual, "1?")
        self.assertEqual(g.wire_marker, bad)
        self.assertEqual(g.rail_move, (g.pins["+"], g.pins["-"]))
        self.assertIn("Keep F-", g.indication[2])
        self.click(MOVE_MARKED[bad.index(g.pins["F-"])].center)
        self.assertEqual(g.start, g.rail_move[0])
        self.assertIn("Short", wire_preview(g.wiring_circuit, g.start, g.pins["-"]))
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.wire_marker, bad)
        self.click(MOVE_MARKED[bad.index(g.rail_move[0])].center)
        self.assertEqual(g.start, g.pins["F-"])
        self.assertEqual(g.wiring_circuit.supply_target(g.start), g.rail_move[1])
        self.wire("-")
        self.assertFalse(g.circuit.error or g.rail_move)
        self.assertEqual((g.live.actual, g.hints), ("10", 0))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertIn(bad, g.wires)
        self.assertEqual(g.live.actual, "1?")

    def test_second_path_to_the_wrong_rail_does_not_suggest_a_short(self):
        g = self.g
        g.begin(7)
        self.p.place_wires(7)
        g.remove(self.pair("N-", "-"))
        pin = g.pins["N-"]
        spare = hole(pin[1], pin[2], 0 if pin[3] < 5 else 9)
        self.wire("N-", "+", spare, "+")
        self.p.check_circuit()
        self.assertTrue(g.wire_marker)
        self.assertIsNone(g.rail_move)
        self.assertNotIn("Keep N-", g.indication[2])

    def test_sandbox_wrong_enable_recommends_only_the_supply_end_and_allows_button_control(self):
        self.g = s = self.p.open_sandbox()
        s.replace_board("NOT with enable")
        pins = s.pins
        button = next(w for w in s.wires if set(map(strip, w)) == {strip(pins["B"]), strip(pins["O1-"])})
        self.assertIsNone(s.circuit.supply_target(pins["O1-"]))
        s.remove(button)
        self.assertEqual(s.circuit.supply_target(pins["O1-"]), pins["-"])
        self.wire("+", "O1-")
        bad = self.pair("+", "O1-")
        self.click(sandbox_library.RUN.center)
        self.p.app.advance(10)
        self.p.app.draw()
        self.assertEqual(s.wire_marker, bad)
        self.assertEqual(s.rail_move, (pins["+"], pins["-"]))
        self.click(MOVE_MARKED[bad.index(pins["O1-"])].center)
        self.assertIsNone(s.wiring_circuit.supply_target(s.start))
        self.key(pg.K_ESCAPE)
        self.assertEqual(s.wire_marker, bad)
        self.click(MOVE_MARKED[bad.index(pins["+"])].center)
        self.assertEqual(s.wiring_circuit.supply_target(s.start), pins["-"])
        self.wire("-")
        self.assertFalse(s.circuit.error or s.rail_move)
        self.assertTrue(s.is_lit("A1"))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertIn(bad, s.wires)
        self.wire(*bad)
        self.move("+")
        self.wire("B")
        self.assertEqual(s.circuit.enable_buttons, {"O1": "B"})
        self.key(pg.K_2)
        self.assertIn("O1", s.circuit.disabled)
        self.assertIsNone(s.circuit.supply_target(pins["O1-"]))

    def test_sandbox_not_keeps_the_original_enable_until_the_new_end_is_connected(self):
        self.g = s = self.p.open_sandbox()
        s.replace_board("NOT with enable")
        pins = s.pins
        original = next(w for w in s.wires if set(map(strip, w)) == {strip(pins["B"]), strip(pins["O1-"])})
        self.wire(*original)
        self.click((820, 694))
        self.wire("+", "O1-", "+", "O1-")
        saved = s.path.read_bytes()
        self.move("+")
        self.assertIn("O1", s.circuit.disabled)
        self.assertIn("conflict", wire_preview(s.circuit, s.start, pins["B"]))
        self.assertIsNone(wire_preview(s.wiring_circuit, s.start, pins["B"]))
        self.assertEqual(s.path.read_bytes(), saved)
        self.wire("B")
        self.assertNotIn("O1", s.circuit.disabled)
        self.assertNotEqual(s.path.read_bytes(), saved)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertIn("O1", s.circuit.disabled)
