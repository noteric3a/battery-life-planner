"""Check the circuits on the actual trainer, including disconnected and crowded boards."""

from itertools import product
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.console import WHITE
from battery_quest.common.logic import OPERATIONS
from battery_quest.common.wiring import hole, normalized_wire
from battery_quest.island import (
    gate_display, gate_practice, hydrophone_station, inspection_belt, island_board as board, island_elephant,
    island_gauges, island_guide, island_monitor, nano_sheet, six_seven,
)
from battery_quest.island.gate_display import (
    CHIP_TIME, HIGH, LOW, PERIOD, SWITCHES, gate_phase, gate_values, signal_inks, signal_markers,
)
from battery_quest.island.island_art import point_out
from battery_quest.island.island_circuit import bay
from battery_quest.island.island_drafts import fit_saved_slots, valid_slots
from battery_quest.island.island_editor import pin_function, wire_preview
from battery_quest.island.island_entry import objective_icons
from battery_quest.island.fixtures import CLOCK_ART, clock_frame
from battery_quest.island.island_flow import signal_chain
from battery_quest.island.island_levels import part
from battery_quest.island.island_parts import ENABLED, SHINE, icon_state, lettering, pixel_part, stamp
from battery_quest.island.island_pinout import trainer_pins
from battery_quest.island.island_pulse import CLOCK_CAPTURE, along, arc_lengths
from battery_quest.island.island_route import SINGLE_MEMORY
from battery_quest.island.island_sheet import gate_readout, memory_forecast, nano_path, practice_setup, sheet_keys
from battery_quest.island.island_signals import MOORING_JUMPER, PAIR_ENABLE, RELAY_ENABLE
from battery_quest.sandbox import sandbox_library
from battery_quest.sandbox.sandbox_circuit import make_level
from battery_quest.workbench import preferences
from tests.island import test_campaign as play
from tests.island.test_island import BUILDS, build
from tests.island.test_lagoon_levels import ALTERNATES


class GateDisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.app, self.g = self.player.app, self.player.g
        self.g.c.reduced_motion = False

    def mounted(self, level, label):
        self.g.begin(level)
        self.player.place_wires(level)
        self.assertFalse(self.g.circuit.error)
        i = next(j for j, m in enumerate(self.g.level.modules) if m.label == label)
        return i, self.g.level.modules[i], board.body(self.g, i)

    def hover(self, pos):
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        self.app.draw()

    def frame(self, rect, delay):
        self.app.advance(delay)
        self.app.draw()
        return pg.image.tobytes(self.player.surface.subsurface(rect), "RGB")

    def key(self, code, mod=0, repeat=False):
        self.app.event(pg.event.Event(pg.KEYDOWN, key=code, mod=mod, repeat=repeat))

    def test_closed_switch_labels_confirm_high_and_low_matches_on_each_branch(self):
        c = self.g.c
        for op, rows in SWITCHES.items():
            part = SimpleNamespace(op=op, pins=("P1", "P2", "P"))
            for bits in product((0, 1, None), repeat=2):
                with self.subTest(op=op, inputs=bits), patch.object(gate_display, "center") as draw:
                    gate_display.switches(c.screen, part, (*bits, None), None, True, console=c)
                    expected = []
                    for row in rows:
                        for i, needed in row:
                            pin = part.pins[i]
                            if bits[i] is None:
                                expected.append(f"{pin} = ?")
                            elif bits[i] == needed:
                                expected.append(f"{pin} = {needed}")
                            else:
                                expected.append(f"{pin} needs {needed}")
                    self.assertEqual([call.args[1] for call in draw.call_args_list], expected)

    def test_every_switch_path_agrees_with_the_live_gate(self):
        """Test every AND, OR, XOR, NAND, NOR and inverter input through the real controls."""
        levels = {"NOT": 7, "AND": 8, "OR": 27, "XOR": 28, "NAND": 29, "NOR": 30}
        self.assertEqual(SWITCHES.keys() | {"NOT"}, OPERATIONS.keys())
        for op, level in levels.items():
            with self.subTest(gate=op):
                i, m, rect = self.mounted(level, op)
                self.assertGreaterEqual(rect.h, 40)
                self.hover(rect.center)
                self.frame(rect, .41)
                before = self.g.snapshot(), len(self.g.past)
                observed = set()
                for bits in product((0, 1), repeat=len(m.pins) - 1):
                    for j, bit in enumerate(bits):
                        if self.g.bits["AB"[j]] != bit:
                            self.player.click((983 + 76 * j, 532))
                    self.frame(rect, .36)
                    self.assertEqual(self.g.inspected_gate, i)
                    values, feeds = gate_values(self.g, m)
                    self.assertEqual(feeds, (True, True))
                    self.assertEqual(values, tuple(self.g.live.levels[p] for p in m.pins))
                    if op in SWITCHES:
                        closed = any(all(values[k] == want for k, want in row) for row in SWITCHES[op])
                        self.assertEqual(closed, values[-1])
                    else:
                        self.assertEqual(values[-1], 1 - values[0])
                    self.assertEqual(OPERATIONS[op](values[:-1]), values[-1])
                    observed.add(values[:-1])
                self.assertEqual(len(observed), 2 ** (len(m.pins) - 1))
                self.assertEqual(before, (self.g.snapshot(), len(self.g.past)))

    def test_body_moves_and_reduced_motion_keeps_both_views_still(self):
        """Compare actual case pixels in both normal and inspection mode."""
        i, m, case = self.mounted(8, "AND")
        self.hover((22, 25))
        self.g.toggle("A")
        self.g.toggle("B")
        self.assertEqual(gate_phase(self.g, m), 0)
        self.assertNotEqual(self.frame(case, .10), self.frame(case, .34))
        self.hover(case.center)
        self.assertIsNone(self.g.inspected_gate)
        self.frame(case, .42)
        self.assertEqual(self.g.inspected_gate, i)
        self.assertNotEqual(self.frame(case, .08), self.frame(case, .27))
        self.g.c.reduced_motion = True
        self.assertIsNone(gate_phase(self.g, m))
        for area in (case, pg.Rect(940, 16, 322, 276)):
            self.assertEqual(self.frame(area, .14), self.frame(area, .51))
        before = self.frame(case, .11)
        self.player.click((1059, 532))
        self.assertNotEqual(before, self.frame(case, .32))
        self.assertEqual(gate_values(self.g, m)[0], (1, 0, 0))
        self.hover((32, 37))
        self.assertIsNone(self.g.inspected_gate)
        self.assertEqual(self.frame(case, .19), self.frame(case, .31))

    def test_short_gate_faces_keep_their_print_and_real_leg_inks(self):
        for name, row, legacy in product(("NOT", *SWITCHES), (0, 9), (False, True)):
            with self.subTest(name=name, row=row, legacy=legacy):
                module = part(name, "I O" if name == "NOT" else "A B O", name)
                slot = (0, 28 if name == "NOT" else 15, row)
                case = board.part_body(module, slot, compact=legacy)
                self.assertEqual(case.h, 28 if legacy else 30)
                contacts = tuple(map(board.point, board.module_holes(module, slot)))
                xs = [x - case.left for x, _ in contacts]
                above = row == 0
                edge = 0 if above else case.h - 1
                labels = pg.Surface(case.size, pg.SRCALPHA)
                if name == "NOT":
                    role_y, label_y = gate_display.inverter_rows(case.h, above)
                    move = 10 if xs[-1] < 12 else -10 if xs[-1] > case.w - 12 else 0
                    for x, word, ink in zip(xs, ("IN", "OUT", "P+", "EN"),
                                            (SHINE, SHINE, "#ffae94", "#8cdeff"), strict=True):
                        lettering(labels, word, (x + move, role_y), ink, 22 if word == "OUT" else 16)
                    lettering(labels, name, (case.w // 2, label_y), gate_display.DARK, 27)
                    values = 1, 0
                    inks = SHINE, SHINE, "#ffae94", "#8cdeff"
                    digits = (14, case.w - 15)
                    bit_y = label_y
                else:
                    y = 7 if above else case.h - 8
                    lettering(labels, name, ((xs[0] + xs[1]) // 2, y), SHINE, 31)
                    result = int(OPERATIONS[name]((1, 0)))
                    values = 1, 0, result
                    inks = HIGH, LOW, gate_display.TRACE[result], "#ff9787", "#66acff"
                    digits = xs[:3]
                    bit_y = y
                for i, (x, bit) in enumerate(zip(digits, values, strict=True)):
                    ink = gate_display.DARK if i == len(values) - 1 else gate_display.TRACE[bit]
                    glyph = pg.Surface((3, 5), pg.SRCALPHA)
                    stamp(glyph, str(bit), 0, 0, ink)
                    labels.blit(pg.transform.scale(glyph, (12, 10)), (x - 6, bit_y - 5))
                mask = pg.mask.from_surface(labels)
                self.assertGreater(mask.count(), 60)
                points = [p for p in product(range(case.w), range(case.h)) if mask.get_at(p)]
                for phase, inspect in product((None, .22, .50, .78), (False, True)):
                    face = gate_display.gate_frame(module, case, contacts, values, (True, True), phase,
                                                   inspect=inspect)
                    self.assertEqual(face.get_size(), case.size)
                    self.assertTrue(all(face.get_at(p) == labels.get_at(p) for p in points))
                    self.assertEqual([face.get_at((x, edge)) for x in xs], [pg.Color(ink) for ink in inks])

    def test_live_windows_keep_every_pixel_clear_of_the_switches_and_moving_bits(self):
        for op, row, old in product(("NOT", *SWITCHES), (0, 4, 5, 9), (False, True)):
            m = part(op, "I O" if op == "NOT" else "A B O", op)
            slot = (0, 28 if m.enable else 15, row)
            case = board.part_body(m, slot, compact=old)
            contacts = tuple(map(board.point, board.module_holes(m, slot)))
            h = 10 if case.h < 34 else 15
            if m.enable:
                xs = (14, case.w - 15)
                _, y = gate_display.inverter_rows(case.h, row < 5)
            else:
                xs = tuple(x - case.left for x, _ in contacts[:3])
                y = 7 if h == 10 else 10
                if row >= 5:
                    y = case.h - 1 - y
            for value in (0, 1, None):
                inputs = (value,) if m.enable else (value, value)
                output = None if value is None else int(OPERATIONS[op](inputs))
                values = (*inputs, output)
                expected = []
                for i, bit in enumerate(values):
                    filled = i == len(inputs) and bit is not None
                    ink = SHINE if bit is None else gate_display.TRACE[bit]
                    digit = pg.Surface((3, 5))
                    digit.fill(ink if filled else gate_display.DARK)
                    stamp(digit, "?" if bit is None else str(bit), 0, 0, gate_display.DARK if filled else ink)
                    expected.append(pg.image.tobytes(pg.transform.scale(digit, (12, h)), "RGB"))
                for phase, inspect in product((None, 0, .22, .5, .78, 1), (False, True)):
                    face = gate_display.gate_frame(m, case, contacts, values, (True, True), phase, inspect=inspect)
                    for x, digit in zip(xs, expected, strict=True):
                        actual = face.subsurface((x - 6, y - h // 2, 12, h))
                        self.assertEqual(pg.image.tobytes(actual, "RGB"), digit, (op, row, old, values, phase, inspect))

    def test_four_inverter_pins_and_enable_light_are_independent_of_output(self):
        """The green case survives a low output and a missing input, but never a missing feed."""
        i, gate, case = self.mounted(7, "NOT")
        g = self.g
        self.assertEqual(gate.terminals, ("N1", "N", "N+", "N-"))
        self.assertEqual([p.kind for p in trainer_pins(gate)], ["Input", "Output", "Power", "Enable"])
        self.assertFalse(gate.ground)
        for pin in gate.terminals:
            self.assertEqual(board.target_at(g, board.point(g.pins[pin])), (g.pins[pin], None))
        self.hover(case.center)
        with patch.object(gate_display, "switches") as switches:
            first = self.frame(case, .45)
            self.assertNotEqual(first, self.frame(case, .51))
            switches.assert_not_called()
        self.assertEqual(g.inspected_gate, i)
        g.c.reduced_motion = True
        for bit in (0, 1):
            if bit:
                self.key(pg.K_1)
            self.assertEqual(self.frame(case, .15), self.frame(case, .6))
            self.assertEqual(gate_values(g, gate), ((bit, 1 - bit), (True, True)))
            self.assertEqual(self.player.surface.get_at((case.x + 5, case.y + 1)), pg.Color(ENABLED))
        for pin, stays_on in (("N1", True), ("N+", False), ("N-", False)):
            wire = next(w for w in g.wires if g.pins[pin] in w)
            g.remove(wire)
            self.frame(case, .31)
            self.assertEqual(self.player.surface.get_at((case.x + 5, case.y + 1)) == pg.Color(ENABLED), stays_on)
            self.assertNotIn("N", g.live.levels)
            if pin == "N-":
                self.assertIn("turns NOT off", wire_preview(g.circuit, g.pins["+"], g.pins[pin]))
                self.player.check_circuit()
                self.assertEqual(g.indication[0], board.point(g.pins[pin]))
                self.assertIn("enable", g.message)
            self.player.click((52, 641))
            self.assertIn(wire, g.wires)
            self.assertFalse(g.circuit.error)

    def test_hover_each_gate_pin_and_start_a_jumper_without_moving_the_chip(self):
        g = self.g
        for name, number in (("NOT", 7), ("AND", 8), ("OR", 27), ("XOR", 28), ("NAND", 29), ("NOR", 30)):
            with self.subTest(name=name):
                i, gate, case = self.mounted(number, name)
                before = g.snapshot(), g.bits.copy(), list(g.past)
                for pin in gate.terminals:
                    pos = board.point(g.pins[pin])
                    self.hover(pos)
                    self.frame(case, .43)
                    self.assertEqual((g.inspected_gate, g.inspect_pin), (i, pin))
                    self.assertEqual(board.target_at(g, pos), (g.pins[pin], None))
                    self.player.click(pos)
                    self.assertIsNone(g.inspected_gate)
                    self.assertEqual(g.start, g.pins[pin])
                    self.key(pg.K_1)
                    self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.bits, g.past), before)

    def test_gate_and_button_cards_follow_low_outputs_and_missing_supplies(self):
        from battery_quest.island.island_editor import mounted_tip

        g = self.g
        i, gate, case = self.mounted(7, "NOT")
        self.hover(board.point(g.pins["N"]))
        self.frame(case, .45)
        self.key(pg.K_1)
        self.frame(case, .37)
        self.assertEqual((g.inspected_gate, g.inspect_pin), (i, "N"))
        self.assertEqual(self.player.surface.get_at((case.x + 5, case.y + 1)), pg.Color(ENABLED))
        tip = mounted_tip(g, gate)
        for text in ("Enabled", "IN N1 = 1", "OUT N = 0", "N+ 5 V", "EN N- = 0"):
            self.assertIn(text, tip)
        g.remove(next(w for w in g.wires if g.pins["PWR"] in w))
        self.assertIn("Enabled", mounted_tip(g, gate))
        self.assertIn("OUT N = ?", mounted_tip(g, gate))
        self.assertIn("No signal", g.pin_readout("N"))
        tip = mounted_tip(g, g.level.modules[0])
        for text in ("A held", "No signal", "PWR"):
            self.assertIn(text, tip)
        g.remove(next(w for w in g.wires if g.pins["N-"] in w))
        self.assertIn("Waiting", mounted_tip(g, gate))
        g.remove(next(w for w in g.wires if g.pins["N+"] in w))
        self.assertIn("No power", mounted_tip(g, gate))
        self.assertIn("No power", g.pin_readout("N+"))

    def test_inverter_practice_disables_only_the_example(self):
        """The practice output is unknown when disabled and flips the latest input on enable."""
        _, gate, _ = self.mounted(7, "NOT")
        g = self.g
        before = g.snapshot(), g.bits.copy(), len(g.past)
        self.player.click((837, 35))
        self.assertEqual(g.sheet_module, gate)
        top = island_guide.practice_area(g.level).top + 64
        enable = gate_practice.enable_rect(top, gate)
        self.player.click(enable.center)
        self.player.click(gate_practice.next_rect(top).center)
        self.assertEqual((g.pin_enabled, g.pin_setting), (False, 1))
        with patch.object(gate_practice, "draw_output", wraps=gate_practice.draw_output) as voltage:
            self.app.draw()
            self.assertEqual(voltage.call_args.args[2:4], ("N", None))
            self.player.click(enable.center)
            self.app.draw()
            self.assertEqual(voltage.call_args.args[2:4], ("N", 0))
        self.player.click((1100, 64))
        self.assertEqual((g.snapshot(), g.bits, len(g.past)), before)
        self.assertEqual(gate_values(g, gate), ((0, 1), (True, True)))

    def test_copying_the_mounted_low_output_never_disables_the_board(self):
        _, gate, _ = self.mounted(7, "NOT")
        g = self.g
        self.key(pg.K_1)
        self.player.click((837, 35))
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, True))
        self.app.draw()
        before = g.snapshot(), g.bits.copy(), len(g.past)
        self.key(pg.K_e, repeat=True)
        self.key(pg.K_1, pg.KMOD_CTRL)
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, True))
        self.key(pg.K_e)
        self.key(pg.K_KP1)
        self.assertEqual((g.pin_setting, g.pin_enabled), (0, False))
        self.assertIn("0 V", gate_readout(g, gate, *gate_values(g, gate)))
        top = island_guide.practice_area(g.level).top + 64
        self.player.click(gate_practice.copy_rect(top).center)
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, True))
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.bits, len(g.past)), before)
        self.assertEqual(gate_values(g, gate), ((1, 0), (True, True)))

        for pin in ("N1", "N-", "N+"):
            g.remove(next(w for w in g.wires if g.pins[pin] in w))
            self.player.click((837, 35))
            self.app.draw()
            note = gate_readout(g, gate, *gate_values(g, gate))
            self.assertIn(pin, note)
            self.assertEqual(practice_setup(g, gate), (1, False) if pin == "N-" else None)
            self.assertNotIn("sends 0", note)
            self.key(pg.K_ESCAPE)
            self.player.click((52, 641))
            self.assertFalse(g.circuit.error)

    def test_sheet_follows_each_gate_and_keeps_button_power_and_holds_separate(self):
        self.mounted(31, "NOT")
        g = self.g
        self.key(pg.K_1)
        self.player.click((837, 35))
        self.assertEqual((g.sheet_module.pins[0], g.pin_setting), ("N1", 1))
        self.player.click((245, 292))
        self.assertEqual((g.sheet_module.pins[0], g.pin_setting), ("F1", 0))
        self.key(pg.K_ESCAPE)
        _, gate, _ = self.mounted(8, "AND")
        self.key(pg.K_1)
        self.key(pg.K_2)
        self.player.click((837, 35))
        self.assertEqual(g.pin_setting, 3)
        chip = pg.Rect(746, 568, 238, 116)
        self.assertNotEqual(self.frame(chip, .12), self.frame(chip, .46))
        g.c.reduced_motion = True
        self.assertEqual(self.frame(chip, .13), self.frame(chip, .48))
        self.key(pg.K_2)
        self.assertEqual(g.pin_setting, 2)
        self.assertEqual(gate_values(g, gate)[0], (1, 1, 1))
        self.player.click((245, 226))
        self.assertTrue(g.sheet_module.is_button)
        self.app.draw()
        self.key(pg.K_p)
        self.key(pg.K_1)
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, False))
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.bits, {"A": 1, "B": 1})
        self.assertTrue(g.is_lit("L"))

    def test_long_sheet_distinguishes_the_two_ands_and_replays_only_practice(self):
        self.mounted(50, "AND")
        g = self.g
        self.key(pg.K_1)
        self.app.draw()
        self.key(pg.K_t)
        self.app.advance(.45)
        self.app.draw()
        self.key(pg.K_t)
        self.assertEqual(g.live.inputs, "1011")
        before = g.snapshot(), g.bits.copy(), len(g.past)
        self.player.click((845, 36))
        self.assertEqual(g.mode, "part_picker")
        self.app.draw()
        self.key(pg.K_d)
        self.assertEqual((g.mode, g.part_reference), ("sheet", "full"))
        self.player.click((245, 264))
        self.assertEqual((g.sheet_module.pins[0], g.pin_setting), ("P1", 2))
        self.player.click((245, 432))
        self.assertEqual((g.sheet_module.pins[0], g.pin_setting), ("T1", 3))
        chip = pg.Rect(746, 626, 238, 116)
        self.assertNotEqual(self.frame(chip, .12), self.frame(chip, .55))
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        self.assertEqual(self.frame(chip, .15), self.frame(chip, .48))
        self.player.click((245, 408))
        self.assertEqual((g.sheet_module.pins[0], g.pin_setting, g.pin_enabled), ("N1", 1, True))
        self.assertEqual(gate_values(g, g.sheet_module), ((1, 0), (True, True)))
        board_face = self.frame(chip, .4)
        self.assertIn(bytes(pg.Color(ENABLED))[:3], board_face)
        self.key(pg.K_e)
        self.key(pg.K_1)
        self.assertEqual((g.pin_setting, g.pin_enabled), (0, False))
        self.assertEqual(self.frame(chip, .4), board_face)
        top = island_guide.practice_area(g.level).top + 64
        self.player.click(gate_practice.copy_rect(top).center)
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, True))
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.bits, len(g.past)), before)

    def test_long_sheet_preserves_a_loose_enable_and_distinguishes_button_power(self):
        _, gate, _ = self.mounted(12, "NOT")
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_3)
        g.remove(next(w for w in g.wires if g.pins[gate.enable] in w))
        self.player.click(board.point(g.pins[gate.enable]))
        before = g.snapshot(), g.bits.copy(), len(g.past)
        self.player.click((845, 36))
        self.player.click((245, 292))
        self.assertIs(g.sheet_module, gate)
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, False))
        self.app.draw()
        self.key(pg.K_e)
        self.assertTrue(g.pin_enabled)
        self.assertEqual(gate_values(g, gate), ((1, None), (True, False)))
        self.player.click((245, 228))
        self.assertEqual((g.pin_setting, g.pin_enabled), (5, True))
        self.app.draw()
        self.key(pg.K_p)
        self.key(pg.K_2)
        self.assertEqual((g.pin_setting, g.pin_enabled), (7, False))
        self.app.draw()
        copy = next(rect for rect, fn in g.c.targets if fn == g.copy_buttons)
        self.player.click(copy.center)
        self.assertEqual((g.pin_setting, g.pin_enabled), (5, True))
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.start, g.pins[gate.enable])
        self.assertEqual((g.snapshot(), g.bits, len(g.past)), before)

    def test_independent_rail_cannot_enable_the_inverter_until_grounded(self):
        """Warn before the connection, diagnose the missing feed, then restore low output."""
        _, gate, case = self.mounted(7, "NOT")
        g = self.g
        g.remove(next(w for w in g.wires if g.pins[gate.enable] in w))
        loose = hole(1, 28, -1)
        for a, b in ((loose, g.pins[gate.enable]), (g.pins[gate.enable], loose)):
            self.assertIn("B2 top − has no supply", wire_preview(g.circuit, a, b))
        self.player.click(board.point(g.pins[gate.enable]))
        self.player.click((902, 642))
        self.player.click(board.RAIL_PADS[-1].center)
        self.assertEqual(g.circuit.rail_label(loose), "OPEN")
        self.assertNotIn("N", g.live.levels)
        self.player.check_circuit()
        self.assertEqual(g.page, 1)
        self.assertIn("B2 top − has no supply", g.circuit.error)
        self.assertNotIn("B1 top −", g.circuit.error)
        self.assertIn("B2 top − has no supply", g.message)
        self.assertNotIn("B1 top −", g.message)
        self.assertIsNone(g.wire_marker)
        self.assertEqual(g.indication[0], board.point(loose))
        self.player.click(board.RAIL_PADS[-1].center)
        self.player.click((752, 642))
        self.player.click(board.RAIL_PADS[-1].center)
        self.assertFalse(g.circuit.error)
        self.assertEqual(g.circuit.rail_label(loose), "0 V")
        g.toggle("A")
        self.frame(case, .4)
        self.assertEqual(gate_values(g, gate), ((1, 0), (True, True)))
        self.assertEqual(self.player.surface.get_at((case.x + 5, case.y + 1)), pg.Color(ENABLED))

    def test_sandbox_enable_button_can_restore_a_disabled_inverter(self):
        """Read A at IN and B at EN. A saved high EN can be released with its inspection key."""
        s = self.player.open_sandbox()
        self.app = self.player.app
        for key, slot in (("not", 5), ("button", 0), ("button", 1), ("r330", 9), ("green", 11)):
            self.player.click(sandbox_library.card(key).center)
            self.player.click(board.block(slot).center)
        for wire in build(s.pins, "A X1, B O1-, O1 R1, T1 A1, K1 -"):
            for h in wire:
                self.player.click(board.point(h))
        self.assertEqual([row.levels.get("O1") for row in s.circuit.input_rows()], [1, None, 0, None])
        self.assertTrue(s.is_lit("A1"))
        self.player.click(sandbox_library.button_rect(1).center)
        snapshot = s.snapshot()
        g = self.player.reopen_island()
        self.app = self.player.app
        self.player.click((990, 34))
        s = g.sandbox
        self.assertEqual(s.snapshot(), snapshot)
        gate, case = s.level.modules[0], board.body(s, 0)
        self.hover(case.center)
        self.frame(case, .47)
        self.assertEqual(gate_values(s, gate), ((0, None), (True, False)))
        self.assertIn("Floating", s.circuit.probe_dc(s.pins["O1"]))
        self.key(pg.K_2)
        self.assertEqual(gate_values(s, gate), ((0, 1), (True, True)))
        self.assertTrue(s.is_lit("A1"))
        s.c.reduced_motion = True
        actual = self.frame(case, .11)
        # An LED directly below the gate may have a tall flame. Keep it behind the chip.
        ideal = gate_display.gate_frame(gate, case, [board.point(s.pins[p]) for p in gate.terminals],
                                        (0, 1), (True, True), None)
        self.assertEqual(actual, pg.image.tobytes(ideal, "RGB"))
        self.key(pg.K_1)
        self.assertEqual(gate_values(s, gate), ((1, 0), (True, True)))
        self.assertFalse(s.is_lit("A1"))
        self.key(pg.K_2)
        self.assertEqual(gate_values(s, gate), ((1, None), (True, False)))

    def test_floating_supply_never_lights_the_output_and_wiring_wins_over_hover(self):
        _, m, case = self.mounted(8, "AND")
        g = self.g
        g.toggle("A")
        g.toggle("B")
        self.assertEqual(gate_values(g, m)[0][-1], 1)
        self.assertIn("Output conflict", wire_preview(g.circuit, g.pins["A"], g.pins["B"]))
        g.remove(next(w for w in g.wires if g.pins[m.power] in w))
        self.assertEqual(gate_values(g, m), ((1, 1, None), (False, True)))
        self.assertIn("Wrong rail", wire_preview(g.circuit, g.pins["-"], g.pins[m.power]))
        self.hover(case.center)
        self.frame(case, .4)
        self.assertIsNotNone(g.inspected_gate)
        self.player.click(board.point(g.pins[m.power]))
        self.hover(case.center)
        self.frame(case, .75)
        self.assertIsNone(g.inspected_gate)
        self.assertEqual(g.start, g.pins[m.power])
        self.player.click(board.point(g.pins["+"]))
        self.assertEqual(gate_values(g, m)[0][-1], 1)

    def test_held_unpowered_buttons_do_not_look_like_live_ones(self):
        """Keep the hold, identify the bank and restore its bits on the real board."""
        _, m, case = self.mounted(8, "AND")
        g = self.g
        face = board.body(g, 0)
        g.toggle("A")
        self.hover(case.center)
        powered = self.frame(face, .5)
        g.remove(next(w for w in g.wires if g.pins["PWR"] in w))
        self.hover(case.center)
        with patch.object(g.c, "button", wraps=g.c.button) as buttons:
            idle = self.frame(face, .45)
        labels = [call.args[1] for call in buttons.call_args_list]
        self.assertIn("A held", labels)
        self.assertIn("B up", labels)
        self.assertNotEqual(idle, powered)
        self.assertEqual(gate_display.source_caption(g.circuit, "P1"), "A no power")
        self.assertIn("PWR", g.pin_readout("P2"))
        self.assertEqual(gate_values(g, m)[0], (None, None, None))
        g.history()
        self.hover(case.center)
        self.assertEqual(self.frame(face, .45), powered)
        self.assertEqual(gate_values(g, m)[0], (1, 0, 0))

    def test_missing_or_input_blocks_a_misleading_gold_path(self):
        """Power can reach the switches, but it cannot travel out of a partial OR."""
        _, m, case = self.mounted(27, "OR")
        g = self.g
        g.toggle("A")
        g.remove(next(w for w in g.wires if g.pins["O2"] in w))
        self.assertEqual(gate_values(g, m)[0], (1, None, None))
        self.hover(case.center)
        panel = pg.Rect(940, 16, 322, 276)
        with (patch.object(g.c, "text", wraps=g.c.text) as text,
              patch.object(gate_display, "center", wraps=gate_display.center) as labels):
            before = self.frame(panel, .41)
        self.assertTrue(any("No signal at O2" in call.args[0] for call in text.call_args_list))
        self.assertIn("Waiting", [call.args[1] for call in labels.call_args_list])
        self.assertNotEqual(self.frame(case, .08), self.frame(case, .24))
        self.assertNotEqual(before, self.frame(panel, .03))
        g.c.reduced_motion = True
        before = self.frame(panel, .1)
        self.assertEqual(self.player.surface.get_at((1050, 157)), pg.Color(HIGH))
        self.assertEqual(self.player.surface.get_at((1096, 201)), pg.Color(gate_display.GAP))
        self.assertNotEqual(self.player.surface.get_at((1190, 157)), pg.Color(HIGH))
        self.assertNotEqual(self.player.surface.get_at((1229, 179)), pg.Color(HIGH))
        self.key(pg.K_1)
        self.assertEqual(before, self.frame(panel, .49))
        self.assertEqual(g.bits["A"], 1)

    def test_power_loss_stops_all_switches_without_erasing_known_inputs(self):
        for number, op in ((8, "AND"), (27, "OR"), (28, "XOR"), (29, "NAND"), (30, "NOR")):
            with self.subTest(op=op):
                _, m, case = self.mounted(number, op)
                g = self.g
                g.toggle("A")
                g.remove(next(w for w in g.wires if g.pins[m.power] in w))
                self.assertEqual(gate_values(g, m), ((1, 0, None), (False, True)))
                self.hover(case.center)
                with patch.object(gate_display, "center", wraps=gate_display.center) as labels:
                    static = self.frame(case, .46)
                self.assertIn("No power", [call.args[1] for call in labels.call_args_list])
                self.assertEqual(static, self.frame(case, .42))
                self.assertNotEqual(self.player.surface.get_at((984, 179)), pg.Color(HIGH))

    def test_signal_high_cannot_power_a_gate_and_a_missing_return_stops_internal_motion(self):
        for number, op, plan in ((7, "NOT", "A N1 N+, N R2, R1 L, K -"),
                                 (8, "AND", "B P1, A P2 P+, P R2, R1 L, K -, P- -")):
            _, gate, case = self.mounted(number, op)
            g = self.g
            g.wires = dict.fromkeys(build(g.pins, plan, alternate=True), "Auto")
            g.update()
            g.toggle("A")
            self.assertEqual(g.live.levels[gate.power], 1)
            self.assertEqual(g.pin_readout(gate.power), "Wrong source")
            self.assertEqual(g.pin_readout(gate.pins[-1]), "? No power")
            self.assertEqual(g.pin_readout(gate.pins[-2]), "1 High")
            self.hover((22, 25))
            self.assertEqual(self.frame(case, .04), self.frame(case, .31))
        _, gate, case = self.mounted(8, "AND")
        g.remove(next(w for w in g.wires if g.pins[gate.ground] in w))
        self.assertEqual(g.pin_readout(gate.power), "5 V rail")
        self.assertEqual(g.pin_readout(gate.ground), "No ground")
        self.assertEqual(g.pin_readout("P"), "? No ground")
        self.hover((22, 25))
        with patch.object(gate_display, "moving_bit") as pulse:
            self.frame(case, .22)
            pulse.assert_not_called()
            g.history()
            self.frame(case, .22)
            pulse.assert_called()
        self.assertEqual(g.pin_readout(gate.ground), "0 V rail")

    def test_unpowered_output_socket_can_still_be_driven_by_a_button(self):
        _, gate, _ = self.mounted(8, "AND")
        g = self.g
        for feed, reason in (("P- -", "No power"), ("P+ +", "No ground")):
            plan = f"+ PWR, A P1 P, B P2, P L, K R1, R2 -, {feed}"
            g.wires = dict.fromkeys(build(g.pins, plan, power_gates=False), "Auto")
            g.update()
            self.assertFalse(g.circuit.short)
            for value, reading in ((0, "0 Low"), (1, "1 High")):
                self.assertEqual(g.live.levels["P"], value)
                self.assertIsNone(gate_values(g, gate)[0][-1])
                self.assertEqual(g.pin_readout("P"), f"{reading} · {reason}")
                g.toggle("A")

    def test_gate_enable_distinguishes_high_from_a_connected_but_unknown_signal(self):
        self.mounted(31, "NOT")
        g = self.g
        plan = "A F1, N F-, F L, K R1, R2 -, N L1, K1 U1, U2 -"
        g.wires = dict.fromkeys(build(g.pins, plan, alternate=True), "Auto")
        g.update()
        self.assertEqual(g.circuit.nodes["N"], g.circuit.nodes["F-"])
        self.assertEqual(g.pin_readout("F-"), "? No signal")
        self.assertEqual(g.pin_readout("F"), "? EN unknown")
        g.wires = dict.fromkeys(build(g.pins, plan + ", A N1", alternate=True), "Auto")
        g.update()
        self.assertEqual(g.pin_readout("F-"), "1 · Disabled")
        self.assertEqual(g.pin_readout("F"), "? Disabled")
        g.toggle("A")
        self.assertEqual(g.pin_readout("F-"), "0 · Enabled")
        self.assertEqual(g.pin_readout("F"), "0 Low")

    def test_number_keys_follow_the_checklist_and_pause_while_wiring(self):
        i, m, case = self.mounted(8, "AND")
        g = self.g
        self.hover(case.center)
        self.assertIsNone(g.inspected_gate)
        self.key(pg.K_1)
        self.assertEqual(g.bits, {"A": 1, "B": 0})
        self.frame(case, .46)
        self.assertEqual(g.inspected_gate, i)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.key(pg.K_1, repeat=True)
        self.key(pg.K_4)
        self.assertEqual(g.bits, {"A": 1, "B": 0})
        self.key(pg.K_KP2)
        self.assertEqual(gate_values(g, m)[0], (1, 1, 1))
        self.assertEqual(g.stage, 0)
        self.assertEqual(gate_phase(g, m), 0)
        self.player.click(board.point(g.pins["P1"]))
        self.key(pg.K_1)
        self.assertEqual(g.start, g.pins["P1"])
        self.assertEqual(g.bits, {"A": 1, "B": 1})

    def test_checklist_keys_are_available_on_the_first_button_without_a_gate(self):
        """Use actual key events to hold A, record it and then release it."""
        g = self.g
        g.begin(26)
        self.player.click((1171, 44))
        self.key(pg.K_1)
        self.assertEqual(g.bits, {"A": 0})
        self.player.place_wires(26)
        self.assertIsNone(g.inspected_gate)

        def checklist():
            with patch.object(g.c, "text", wraps=g.c.text) as text:
                self.app.draw()
            return next(c.args[0] for c in text.call_args_list if c.args[1:3] == (525, 82))

        self.assertIn("press 1", checklist())
        self.key(pg.K_KP1)
        self.assertTrue(g.is_lit("L"))
        self.assertEqual(checklist(), "Ready to check")
        self.assertEqual(g.check_shortcut, "Enter")
        self.key(pg.K_RETURN)
        self.player.wait_for_check()
        self.assertEqual(g.stage, 1)
        self.assertIn("Turn A off", checklist())
        self.key(pg.K_1)
        self.assertFalse(g.is_lit("L"))
        self.player.click((746, 111))
        self.player.wait_for_check()
        self.assertTrue(g.ready)

    def test_caller_and_flag_lessons_follow_all_eight_combinations_in_both_motion_modes(self):
        """The third switch belongs to the second gate, not the first pair."""
        g = self.g
        for level, label in ((9, "OR"), (10, "XOR")):
            self.mounted(level, label)
            before = g.snapshot(), g.bits.copy(), len(g.past)
            for still in (False, True):
                g.c.reduced_motion = still
                g.teach()
                self.app.draw()
                self.key(pg.K_1, repeat=True)
                self.key(pg.K_2, mod=pg.KMOD_CTRL)
                self.assertFalse(any(g.example.bits.values()))
                for bits in product((0, 1), repeat=3):
                    for pin, bit, key in zip("ABC", bits, (pg.K_1, pg.K_KP2, pg.K_3), strict=True):
                        if bit != g.example.bits[pin]:
                            self.key(key)
                    self.assertEqual(tuple(g.example.bits.values()), bits)
                    expected = int(any(bits)) if level == 9 else sum(bits) % 2
                    self.assertEqual(g.example.result, {"L": expected})
                    area = pg.Rect(559, 308, 578, 269)
                    self.assertEqual(self.frame(area, .1) == self.frame(area, .65), still)
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.bits, len(g.past)), before)

    def test_paired_readouts_follow_the_second_input_of_a_reversed_chain(self):
        """Neither the first card nor pin 1 always receives the intermediate bit."""
        g = self.g
        for level, order in ((9, "TO"), (10, "YX")):
            a, b = order
            g.begin(level)
            g.place_all()
            plan = f"C {a}1, A {a}2, {a} {b}2, B {b}1, {b} R1, R2 L, K -"
            g.wires = dict.fromkeys(build(g.pins, plan, alternate=True), "Auto")
            g.update()
            self.assertFalse(g.circuit.error)
            g.toggle("B")
            lamp = next(m for m in g.level.modules if m.led)
            self.assertTrue(clock_frame(g, lamp))
            g.c.reduced_motion = True
            self.assertFalse(clock_frame(g, lamp))
            cells = island_monitor.relay_cells(g)
            self.assertEqual(len(cells), 2)
            for row, (i, cell) in enumerate(cells):
                self.assertLess(board.library_bottom(g), cell.top - 42)
                self.assertLess(cell.bottom, island_monitor.monitor_area(g, board.library_bottom(g)).top)
                self.hover(cell.center)
                self.assertEqual(board.signal_at(g, g.pointer), (i, order[row]))
                self.assertEqual(board.lamp_at(g) is not None, row == 1)
                self.player.click(cell.center)
                self.assertEqual(g.view.framed, i)
                self.player.click((830, 694))
            g.c.reduced_motion = False

    def test_night_watch_distinguishes_a_low_output_from_an_open_lamp(self):
        g = self.g
        _, gate, _ = self.mounted(7, "NOT")
        lead = normalized_wire(g.pins["N"], g.pins["L"])
        g.remove(lead)
        for bit in (1, 0):
            self.player.check_circuit()
            self.assertEqual(gate_values(g, gate), ((1 - bit, bit), (True, True)))
            self.assertEqual(g.live.actual, "?")
            self.assertEqual(g.circuit.open_gate_path(g.live), ("N", "L"))
            self.assertIn("Green means NOT is enabled", g.indication[2])
            with patch.object(g.c, "text", wraps=g.c.text) as text:
                self.app.draw()
            self.assertIn(f"N sends {bit}. No signal at L.", [call.args[0] for call in text.call_args_list])
            self.player.click((983, 532))
        for end in lead:
            self.player.click(board.point(end))
        self.assertTrue(g.is_lit("L"))
        self.assertFalse(g.hints or g.circuit.open_gate_path(g.live))

    def test_missing_intermediate_input_never_blames_the_wired_lamp(self):
        """An open second stage explains the question mark right on the board."""
        g = self.g
        for level, label, target in ((9, "OR", "T1"), (10, "XOR", "Y1"), (31, "NOT", "F1")):
            self.mounted(level, label)
            g.remove(next(w for w in g.wires if g.pins[target] in w))
            self.assertEqual(g.circuit.floating_input, target)
            self.assertIn("?", g.live.actual)
            with patch.object(g.c, "text", wraps=g.c.text) as text:
                self.app.draw()
            self.assertTrue(any(f"No signal at {target}" in call.args[0] for call in text.call_args_list))
            self.assertFalse(any("Check the lamp path" in call.args[0] for call in text.call_args_list))
            self.player.click((54, 640))
            self.assertIsNone(g.circuit.floating_input)
            self.assertFalse(g.circuit.error)

    def test_harbor_lessons_distinguish_a_low_signal_from_an_open_enable(self):
        g = self.g
        for n in (11, 32, 33):
            self.mounted(n, "NOT")
            g.toggle("B")
            before = g.snapshot(), g.bits.copy(), g.stage, g.hints, len(g.past)
            for still in (False, True):
                if g.c.reduced_motion != still:
                    preferences.toggle(self.app, "reduced_motion")
                g.teach()
                self.app.draw()
                demo = g.example
                self.key(pg.K_e, repeat=True)
                self.key(pg.K_2, mod=pg.KMOD_CTRL)
                self.assertTrue(demo.powered)
                self.assertFalse(any(demo.bits.values()))
                for a, b in product((0, 1), repeat=2):
                    for pin, bit, key in (("A", a, pg.K_1), ("B", b, pg.K_KP2)):
                        if demo.bits[pin] != bit:
                            self.key(key)
                    expected = {11: 1 - a * b, 32: 1 - max(a, b), 33: a * (1 - b)}[n]
                    self.assertEqual(demo.result, {"L": expected})
                    area = pg.Rect(559, 308, 578, 269)
                    self.assertEqual(self.frame(area, .1) == self.frame(area, .65), still)
                    self.key(pg.K_e)
                    self.key(pg.K_2)
                    self.assertEqual(demo.result, {"L": None})
                    self.assertIn("reconnect", demo.coach(""))
                    self.key(pg.K_2)
                    self.player.click(PAIR_ENABLE.center)
                    self.assertEqual(demo.result, {"L": expected})
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints, len(g.past)), before)

    def test_harbor_readings_follow_the_real_connection_and_lamp_on_alternate_builds(self):
        g = self.g
        plans = {11: "A P1, B P2, P N1, N R2, R1 L, K -", 32: ALTERNATES[32], 33: ALTERNATES[33]}
        for n, plan in plans.items():
            g.begin(n)
            g.place_all()
            g.wires = dict.fromkeys(build(g.pins, plan, alternate=True), "Auto")
            g.update()
            self.assertFalse(g.circuit.error)
            lamp = next(m for m in g.level.modules if m.led)
            cells = island_monitor.relay_cells(g)
            self.assertEqual(island_monitor.relay_link(g, cells), "P1" if n == 33 else "N1")
            self.assertLess(board.library_bottom(g), cells[0][1].top)
            for i, rect in cells:
                m = g.level.modules[i]
                offsets = (-46, 46) if m.enable else (-49, -18, 50)
                for offset, pin in zip(offsets, m.pins, strict=True):
                    pos = rect.centerx + offset, rect.centery
                    self.hover(pos)
                    self.assertEqual(board.signal_at(g, pos), (i, pin))
                    self.assertEqual(board.lamp_at(g) is not None, i == cells[-1][0] and pin == m.pins[-1])
            for key in (pg.K_1, pg.K_2, pg.K_1, pg.K_2):
                self.key(key)
                mask = int(f"{g.bits['A']}{g.bits['B']}", 2)
                lit = g.level.table[mask] == "1"
                self.assertEqual(g.is_lit("L"), lit)
                self.assertEqual(bool(clock_frame(g, lamp)), lit)
                g.c.reduced_motion = True
                self.assertFalse(clock_frame(g, lamp))
                g.c.reduced_motion = False

    def test_matching_zeroes_do_not_hide_a_bypassed_gate(self):
        g = self.g
        self.mounted(32, "NOT")
        g.remove(normalized_wire(g.pins["O"], g.pins["N1"]))
        _, (i, rect) = cells = island_monitor.relay_cells(g)
        pos = rect.centerx - 46, rect.centery

        def prompt():
            with patch.object(g.c, "text", wraps=g.c.text) as text:
                self.hover(pos)
            return next(c.args[0] for c in text.call_args_list if c.args[1:3] == (955, 64))

        self.assertIn("No source", prompt())
        for pin in ("A", "N1"):
            self.player.click(board.point(g.pins[pin]))
        self.assertEqual((g.live.levels["O"], g.live.levels["N1"]), (0, 0))
        self.assertIsNone(island_monitor.relay_link(g, cells))
        self.player.check_circuit()
        self.assertTrue(island_monitor.missing_link(g, cells))
        self.assertIn("gates are separate", g.indication[2])
        self.assertIn("N1 · From A", prompt())
        self.key(pg.K_f)
        self.assertEqual(g.view.framed, i)
        self.player.click((830, 694))
        self.key(pg.K_ESCAPE)
        self.player.click((54, 640))
        self.player.click(board.point(g.pins["O"]))
        self.player.click(pos)
        self.assertEqual((g.view.framed, g.start), (i, g.pins["O"]))
        self.player.click(g.view.screen(board.point(g.pins["N1"])))
        self.assertFalse(g.circuit.error or g.hints)
        self.assertEqual(island_monitor.relay_link(g, cells), "N1")
        self.assertIn("N1 · From O", prompt())

    def test_dock_lessons_explain_the_two_gates_and_leave_the_real_board_alone(self):
        """Try the wrong setting and a recovery with the same A, B and C keys as the board."""
        for n, patterns in ((28, ("100", "110", "111")), (30, ("001", "101", "000"))):
            g = self.g
            g.begin(n)
            g.teach()
            self.app.draw()
            demo = g.example
            for step, pattern in enumerate(patterns):
                self.app.draw()
                before = demo.bits.copy()
                self.key(pg.K_1, repeat=True)
                self.key(pg.K_3, mod=pg.KMOD_CTRL)
                self.assertEqual(before, demo.bits)
                for j, pin in enumerate(demo.buttons):
                    if demo.bits[pin] != int(pattern[j]):
                        self.key(pg.K_1 + j)
                self.app.draw()
                self.assertEqual(demo.next_setting(), "Follow the signal")
                self.assertIn("XOR" if n == 28 else "NOR", demo.coach(""))
                self.assertEqual(demo.result["L"], int(g.level.table[int(pattern, 2)]))
                self.assertEqual(demo.step, step)
                self.player.click(play.LESSON_NEXT.center)
            self.assertFalse(any(g.bits.values()) or g.wires or g.hints or g.stage)
            self.player.click(play.LESSON_NEXT.center)
            self.assertEqual(g.mode, "play")

    def test_mooring_open_link_keeps_the_inverter_enabled_and_the_warning_live(self):
        g = self.g
        g.begin(29)
        g.seed_mooring(crossed=False)
        original = g.wires.copy()
        g.teach()
        demo = g.example
        demo.go_to(demo.last_step)
        self.app.draw()
        self.assertEqual(demo.result, {"L": 1, "L1": None})
        self.key(pg.K_j, repeat=True)
        self.key(pg.K_j, mod=pg.KMOD_CTRL)
        self.key(pg.K_1)
        self.assertEqual(demo.result, {"L": 0, "L1": None})
        self.assertIn("enabled", demo.coach(""))
        self.key(pg.K_j)
        self.assertEqual(demo.result, {"L": 0, "L1": 1})
        self.player.click(MOORING_JUMPER.center)
        self.assertEqual(demo.result, {"L": 0, "L1": None})
        self.player.click(play.LESSON_NEXT.center)
        self.assertEqual((g.mode, g.wires, g.live.actual), ("play", original, "1?"))
        # The lesson is still on screen. Neither its number keys nor keypad
        # equivalents should toggle switches on the board underneath.
        self.assertEqual(g.drawn_mode, "lesson")
        self.key(pg.K_1)
        self.key(pg.K_KP2)
        self.assertEqual((g.bits, g.live.actual), ({"A": 0, "B": 0}, "1?"))
        self.app.draw()
        self.assertEqual(g.drawn_mode, "play")
        self.key(pg.K_1)
        self.key(pg.K_KP2)
        self.assertEqual(g.bits, {"A": 1, "B": 1})
        self.assertEqual(g.live.actual, "0?")
        _, (i, rect) = cells = island_monitor.relay_cells(g)
        chip = g.level.modules[i]
        self.assertEqual(gate_values(g, chip), ((None, None), (True, True)))
        self.assertIsNone(island_monitor.relay_link(g, cells))
        self.player.check_circuit()
        self.assertIn("gates are separate", g.indication[2])
        self.key(pg.K_ESCAPE)
        self.player.click(board.point(g.pins["P"]))
        self.key(pg.K_2)
        self.player.click((island_monitor.relay_columns(chip, rect)[0], rect.centery))
        self.assertEqual((g.view.framed, g.start), (i, g.pins["P"]))
        self.player.click(g.view.screen(board.point(g.pins["N1"])))
        self.assertEqual(island_monitor.relay_link(g, cells), "N1")
        self.assertEqual((g.live.actual, g.hints, g.stage), ("01", 0, 0))
        self.assertIn("Both tied", g.trial[1])

    def test_mooring_ramp_reports_the_drive_even_when_the_warning_disagrees(self):
        g = self.g
        g.begin(29)
        g.seed_mooring(crossed=False)
        g.c.reduced_motion = True
        g.toggle("A")
        for source, warning, ramp, signal in (
            (None, "ON", "?", "1?"),
            ("B", "ON", "DOWN", "11"),
            ("P", "ON", "UP", "10"),
            ("P", "OFF", "DOWN", "01"),
        ):
            with self.subTest(source=source, signal=signal):
                g.wires = g.wires.copy()
                for pin in ("B", "P"):
                    g.wires.pop(normalized_wire(g.pins[pin], g.pins["N1"]), None)
                if source is not None:
                    g.wires[normalized_wire(g.pins[source], g.pins["N1"])] = 0
                if warning == "OFF":
                    g.toggle("B")
                g.update()
                with patch.object(island_monitor, "center", wraps=island_monitor.center) as center:
                    island_monitor.monitor(g, board.library_bottom(g))
                self.assertEqual(g.live.actual, signal)
                self.assertEqual([call.args[1] for call in center.call_args_list][-4:],
                                 ["L", warning, "L1", ramp])

    def test_quiet_water_recorder_distinguishes_noise_from_an_inhibited_drive(self):
        g = self.g
        g.begin(30)
        self.player.click((1171, 44))
        for wire in build(g.pins, ALTERNATES[30]):
            for end in wire:
                self.player.click(board.point(end))
        g.c.reduced_motion = True
        for a, b, request in product((0, 1), repeat=3):
            for pin, bit in zip("ABC", (a, b, request), strict=True):
                if g.bits[pin] != bit:
                    g.toggle(pin)
            self.assertEqual(hydrophone_station.command(g), str(int(not (a or b) and request)))

        output = normalized_wire(g.pins["P"], g.pins["R2"])
        color = g.wires.pop(output)
        g.update()
        self.assertEqual(hydrophone_station.command(g), "?")
        bypass = normalized_wire(g.pins["C"], g.pins["R2"])
        g.wires[bypass] = color
        g.update()
        self.assertEqual(hydrophone_station.command(g), "1")
        self.assertIn("interference", hydrophone_station.observation(g.bits, "1"))
        with patch.object(hydrophone_station, "center", wraps=hydrophone_station.center) as center:
            hydrophone_station.display(g, pg.Rect(472, 4, 304, 23))
        self.assertIn("Interference", [call.args[1] for call in center.call_args_list])

        g.wires.pop(bypass)
        g.wires[output] = color
        g.update()
        self.assertEqual(hydrophone_station.command(g), "0")
        self.assertIn("Recorder idle", hydrophone_station.observation(g.bits, "0"))
        g.wires[normalized_wire(g.pins["+"], g.pins["-"])] = color
        g.update()
        self.assertTrue(g.circuit.short)
        self.assertEqual(hydrophone_station.command(g), "!")

    def test_dock_gates_show_actual_pin_order_and_only_animate_working_lamps(self):
        """A resistor before the lamp and a reversed input pair are both legal."""
        for n, link in ((27, "P2"), (28, "O2"), (29, "N1"), (30, "P2")):
            g = self.g
            g.begin(n)
            self.player.click((1171, 44))
            for wire in build(g.pins, ALTERNATES[n]):
                for end in wire:
                    self.player.click(board.point(end))
            self.assertFalse(g.circuit.error)
            cells = island_monitor.relay_cells(g)
            self.assertEqual(island_monitor.relay_link(g, cells), link)
            for i, rect in cells:
                chip = g.level.modules[i]
                for x, pin in zip(island_monitor.relay_columns(chip, rect), chip.pins, strict=True):
                    self.assertEqual(island_monitor.relay_at(g, (x, rect.centery)), (i, pin))
            for lamp in (item for item in g.level.modules if item.led):
                pattern = next(r for r in g.circuit.rows if r.actual[g.level.outputs.index(lamp.pins[0])] == "1")
                for pin in g.bits:
                    if pattern.levels[pin] != g.bits[pin]:
                        g.toggle(pin)
                g.signal_at = g.time
                self.assertEqual(clock_frame(g, lamp), 1)
                frames = {pg.image.tobytes(pixel_part(lamp, (True, k)), "RGB") for k in range(7)}
                self.assertGreaterEqual(len(frames), 6)
                g.c.reduced_motion = True
                self.assertEqual(clock_frame(g, lamp), 0)
                g.c.reduced_motion = False
                self.app.advance(.75)
                self.assertEqual(clock_frame(g, lamp), 0)

    def test_relay_readout_names_its_own_power_and_distinguishes_enable_states(self):
        inverter, chip, _ = self.mounted(33, "NOT")
        g = self.g
        other = next(i for i, module in enumerate(g.level.modules) if module.op == "AND")
        original = g.wires.copy()
        for index, pin, rail, high, expected in (
            (inverter, chip.power, "+", False, "No N+"),
            (inverter, chip.enable, "-", False, "EN = ?"),
            (inverter, chip.enable, "-", True, "EN = 1"),
            (inverter, None, None, False, "NOT"),
            (other, g.level.modules[other].ground, "-", False, "No P−"),
        ):
            with self.subTest(caption=expected):
                g.wires = original.copy()
                if pin:
                    removed = normalized_wire(g.pins[pin], g.pins[rail])
                    color = g.wires.pop(removed)
                    if high:
                        g.wires[normalized_wire(g.pins[pin], g.pins["+"])] = color
                g.update()
                rect = dict(island_monitor.relay_cells(g))[index]
                shift = 0 if g.level.modules[index].enable else 14
                with patch.object(island_monitor, "center", wraps=island_monitor.center) as center:
                    island_monitor.draw_relay(g)
                self.assertIn((expected, (rect.centerx + shift, rect.centery - 12)),
                              [call.args[1:3] for call in center.call_args_list])
                if high:
                    self.assertEqual(g.enable_clue.advice, "Separate N- from red + first.")

    def test_hidden_readouts_do_not_steal_a_click_from_inspection_or_the_parts_library(self):
        g = self.g
        i, _, rect = self.mounted(9, "OR")
        cells = island_monitor.relay_cells(g)
        pos = cells[0][1].center
        self.hover(rect.center)
        self.frame(rect, .4)
        self.assertEqual(g.inspected_gate, i)
        self.assertIsNone(board.signal_at(g, pos))
        self.hover((500, 65))
        self.assertIsNotNone(board.signal_at(g, pos))
        self.key(pg.K_g)
        self.assertEqual(g.mode, "gates")
        self.assertIsNone(board.signal_at(g, pos))
        g.pick_gate("NOT")
        self.assertIsNone(board.signal_at(g, pos))
        j = g.moving
        slot = next(s for s in board.positions(g.placement_part(j), 0) if g.available(j, s))
        self.player.click(board.block(slot).center)
        self.assertEqual(g.extra_gates, ("NOT",))
        self.assertFalse(island_monitor.relay_cells(g))
        self.assertIsNone(board.signal_at(g, pos))

    def test_relay_practice_changes_only_the_second_enable_and_never_the_board(self):
        self.mounted(31, "NOT")
        g = self.g
        before = g.snapshot(), g.bits.copy(), g.stage, g.hints, len(g.past)
        self.player.click((690, 35))
        self.app.draw()
        demo = g.example
        self.assertEqual(demo.result, {"L": 1, "L1": 0})
        self.key(pg.K_e, repeat=True)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.assertEqual(demo.result, {"L": 1, "L1": 0})
        self.key(pg.K_e)
        self.assertEqual(demo.result, {"L": 1, "L1": None})
        self.assertIn("reconnect", demo.coach(""))
        self.app.draw()
        self.key(pg.K_KP1)
        self.assertEqual(demo.result, {"L": 0, "L1": None})
        self.player.click(RELAY_ENABLE.center)
        self.assertEqual(demo.result, {"L": 0, "L1": 1})
        self.assertIn("green", demo.coach(""))
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints, len(g.past)), before)
        self.assertEqual(g.mode, "play")

    def test_night_watch_practice_keys_turn_the_gate_on_and_off_independently(self):
        g = self.g
        g.begin(7)
        g.teach()
        for key, expected in ((pg.K_e, 1), (pg.K_1, 0), (pg.K_e, None), (pg.K_1, None), (pg.K_e, 1)):
            self.app.draw()
            self.key(key)
            self.assertEqual(g.example.result, {"L": expected})
        self.assertFalse(g.bits["A"] or g.wires or g.hints)

    def test_relay_readouts_follow_either_chip_order_and_each_actual_lamp(self):
        g = self.g
        for alternate, order in ((False, "NF"), (True, "FN")):
            g.begin(31)
            g.place_all()
            plan = ALTERNATES[31] if alternate else BUILDS[31]
            for wire in build(g.pins, plan, alternate):
                for end in wire:
                    self.player.click(board.point(end))
            self.assertFalse(g.circuit.error)
            before = g.snapshot(), len(g.past)
            self.assertEqual(len(island_monitor.relay_cells(g)), 2)
            for j, (i, cell) in enumerate(island_monitor.relay_cells(g)):
                self.assertEqual(g.level.modules[i].pins[-1], order[j])
                self.hover(cell.center)
                self.assertEqual(board.signal_at(g, g.pointer), (i, order[j]))
                self.assertEqual(g.level.modules[board.lamp_at(g)].pins[0], ("L", "L1")[j])
                if j == 0:
                    self.key(pg.K_f)
                else:
                    self.player.click(cell.center)
                self.assertEqual(g.view.framed, i)
                for pin in g.level.modules[i].terminals:
                    self.hover(g.view.screen(board.point(g.pins[pin])))
                    self.assertEqual(board.target_at(g, g.pointer)[0], g.pins[pin])
                self.player.click((830, 694))
                self.assertEqual((g.snapshot(), len(g.past)), before)
            for value, active in ((1, "repeater"), (0, "boat")):
                g.toggle("A")
                self.assertEqual(g.bits["A"], value)
                lamps = [m for m in g.level.modules if m.led]
                self.assertEqual([m.fixture for m in lamps if clock_frame(g, m)], [active])
                g.c.reduced_motion = True
                self.assertFalse(any(clock_frame(g, m) for m in lamps))
                self.assertEqual([m.fixture for m in lamps if g.is_lit(m.pins[0])], [active])
                g.c.reduced_motion = False

    def test_each_inverter_maps_its_four_roles_to_the_named_contacts(self):
        """Keep N+, F+ and the nearby AND power terminal P+ distinct."""
        for n in (7, 31, 12):
            self.mounted(n, "NOT")
            g = self.g
            hint = g.level.hints[1].splitlines()[0]
            for gate in g.level.modules:
                if not gate.enable:
                    continue
                with self.subTest(level=n, inverter=gate.pins[1]):
                    for pin, role in zip(gate.terminals, ("IN", "OUT", "P+", "EN"), strict=True):
                        self.assertTrue(pin_function(g.circuit, pin).startswith(role + " · "))
                    self.assertIn(gate.power, hint.split("to red")[0])
                    self.assertIn(gate.enable, hint.split("to blue")[0].split("to red")[1])
                    self.assertIn("enable (EN)", hint)
                    g.remove(next(w for w in g.wires if g.pins[gate.enable] in w))
                    self.assertIn(f"{gate.enable} (EN)", g.circuit.error)
                    self.assertNotIn(gate.pins[-1], g.live.levels)
                    self.player.click((52, 641))
                    self.assertFalse(g.circuit.error)

    def test_two_lamp_practice_tracks_both_bits_without_changing_the_board(self):
        g = self.g
        for n in (35, 13, 36):
            self.mounted(n, "XOR" if n == 13 else "NOT")
            self.player.check_circuit()
            g.toggle("A")
            before = g.snapshot(), g.bits.copy(), g.stage, g.hints, len(g.past)
            for still in (False, True):
                if g.c.reduced_motion != still:
                    preferences.toggle(self.app, "reduced_motion")
                g.teach()
                self.app.draw()
                demo = g.example
                if n == 13:
                    self.key(pg.K_RETURN, repeat=True)
                    self.key(pg.K_LEFT)
                    self.assertEqual(demo.counting.page, 0)
                    for _ in range(4):
                        self.key(pg.K_RETURN)
                        self.app.draw()
                    self.key(pg.K_LEFT, repeat=True)
                    self.key(pg.K_1)
                    self.key(pg.K_RIGHT)
                    self.key(pg.K_KP_ENTER)
                    self.app.draw()
                    self.assertIn("01 shows 1 crate", demo.counting.prompt)
                    self.assertFalse(any(demo.bits.values()))
                    self.key(pg.K_RIGHT)
                    self.key(pg.K_LEFT)
                    self.key(pg.K_RETURN)
                    self.app.draw()
                    self.key(pg.K_RIGHT)
                    self.assertTrue(demo.counting.solved)
                    self.key(pg.K_RETURN)
                    self.app.draw()
                    self.assertFalse(demo.counting_active)
                self.key(pg.K_e, repeat=True)
                self.key(pg.K_1, mod=pg.KMOD_CTRL)
                self.assertTrue(demo.powered)
                self.assertFalse(any(demo.bits.values()))
                for bits in product((0, 1), repeat=len(g.bits)):
                    for pin, bit, key in zip(demo.bits, bits, (pg.K_1, pg.K_KP2)):
                        if demo.bits[pin] != bit:
                            self.key(key)
                    high, low = map(int, g.level.table[int("".join(map(str, bits)), 2)])
                    self.assertEqual(demo.result, {"L1": high, "L0": low})
                    area = pg.Rect(559, 308, 578, 269)
                    self.assertEqual(self.frame(area, .1) == self.frame(area, .65), still)
                    if n != 13:
                        self.key(pg.K_e)
                        self.assertEqual(demo.result, {"L1": high, "L0": None})
                        self.assertIn("reconnect EN", demo.coach(""))
                        self.key(pg.K_e)
                        self.assertEqual(demo.result["L0"], low)
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints, len(g.past)), before)

    def test_lamp_and_source_close_ups_follow_actual_feeds_in_both_directions(self):
        g = self.g
        for n, alternate, drivers in (
            (35, ALTERNATES[35], "AN"), (13, "A X2 P2, B X1 P1, X R2, R1 L0, P U2, U1 L1, K0 K1 -", "PX"),
            (36, ALTERNATES[36], "PT"),
        ):
            for spare in (False, True):
                g.begin(n)
                g.place_all()
                plan = alternate if spare else BUILDS[n]
                g.wires = dict.fromkeys(build(g.pins, plan, spare), "Auto")
                g.update()
                self.assertFalse(g.circuit.error)
                paths = island_monitor.lamp_paths(g)
                self.assertEqual(len(paths), 2)
                sources = "TP" if n == 36 and not spare else drivers
                for path, source, pin in zip(paths, sources, ("L1", "L0"), strict=True):
                    self.assertGreater(path.reading.top, board.library_bottom(g))
                    self.assertEqual(g.level.modules[path.lamp].pins[0], pin)
                    self.assertEqual(path.source[1], source)
                    self.assertIn(f"{source} sends {g.live.levels[source]} to {pin}", path.describe(g))
                    for rect, focus in ((path.reading, path.source), (path.picture, (path.lamp, pin))):
                        self.hover(rect.center)
                        self.assertEqual(board.signal_at(g, g.pointer), focus)
                        self.assertEqual(board.lamp_at(g), path.lamp)
                        self.key(pg.K_f)
                        self.assertEqual(g.view.framed, focus[0])
                        self.player.click((825, 694))
                    self.player.click(board.point(g.pins[pin]))
                    self.player.click(path.reading.center)
                    self.assertEqual((g.start, g.view.framed), (g.pins[pin], path.source[0]))
                    self.player.click((825, 694))
                    self.key(pg.K_ESCAPE)
                for key in ((pg.K_1, pg.K_1) if n == 35 else (pg.K_1, pg.K_2)):
                    self.key(key)
                    for path in paths:
                        lamp = g.level.modules[path.lamp]
                        self.assertEqual(bool(clock_frame(g, lamp)), g.is_lit(lamp.pins[0]))
                        g.c.reduced_motion = True
                        self.assertFalse(clock_frame(g, lamp))
                        g.c.reduced_motion = False
                self.assertEqual((g.hints, g.stage), (0, 0))

    def test_open_enable_is_local_to_one_lamp_even_while_both_inputs_are_high(self):
        g = self.g
        for n in (35, 36):
            i, inverter, body = self.mounted(n, "NOT")
            for pin in g.bits:
                g.toggle(pin)
            self.assertEqual(gate_values(g, inverter), ((1, 0), (True, True)))
            self.assertEqual(g.live.actual, "10")
            self.assertIn("sends 0 to L0", island_monitor.lamp_paths(g)[1].describe(g))
            g.remove(normalized_wire(g.pins["N-"], g.pins["-"]))
            self.assertEqual(gate_values(g, inverter), ((1, None), (True, False)))
            self.assertEqual(g.live.actual, "1?")
            high, low = island_monitor.lamp_paths(g)
            self.assertEqual(g.live.levels[high.source[1]], 1)
            self.assertNotIn(low.source[1], g.live.levels)
            self.assertIn("has no signal for L0", low.describe(g))
            self.hover(body.center)
            self.app.advance(1.4)
            self.app.draw()
            self.assertEqual(g.inspected_gate, i)
            self.assertFalse(island_monitor.lamp_paths(g))
            self.assertIsNone(board.signal_at(g, low.reading.center))

    def test_vote_and_selector_practice_cover_all_eight_inputs(self):
        g = self.g
        for n in (37, 14):
            self.mounted(n, "AND")
            g.toggle("B")
            before = g.snapshot(), g.bits.copy(), len(g.past), g.hints
            for still in (False, True):
                if g.c.reduced_motion != still:
                    preferences.toggle(self.app, "reduced_motion")
                g.teach()
                self.app.draw()
                demo = g.example
                for a, b, c in product((0, 1), repeat=3):
                    for pin, bit, key in zip("ABC", (a, b, c), (pg.K_1, pg.K_2, pg.K_KP3), strict=True):
                        if demo.bits[pin] != bit:
                            self.key(key)
                    target = int(a + b + c >= 2) if n == 37 else (b if c else a)
                    self.assertEqual(demo.result, {"L": target})
                    area = pg.Rect(559, 308, 578, 269)
                    # The selector pulses on a changed route, never on the initial 000.
                    static = still or (n == 14 and not (a or b or c))
                    self.assertEqual(self.frame(area, .12) == self.frame(area, .65), static)
                    self.key(pg.K_e)
                    self.assertTrue(demo.powered)
                    self.assertEqual(demo.result["L"], target)
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.bits, len(g.past), g.hints), before)

    def test_each_of_four_readings_finds_one_chip_and_its_own_pins(self):
        g = self.g
        for n, outputs in ((37, "POTH"), (14, "NPTO")):
            self.mounted(n, "AND")
            cells = island_monitor.grove_cells(g)
            self.assertEqual(len(cells), 4)
            for (i, rect), pin in zip(cells, outputs, strict=True):
                self.assertGreater(rect.top, board.library_bottom(g))
                self.assertLess(rect.bottom, island_monitor.monitor_area(g, board.library_bottom(g)).top)
                self.hover(rect.center)
                self.assertEqual(board.signal_at(g, g.pointer), (i, pin))
                self.assertEqual(board.lamp_at(g) is not None, pin == outputs[-1])
                self.player.click(rect.center)
                self.assertEqual(g.view.framed, i)
                for name in g.level.modules[i].terminals:
                    self.hover(g.view.screen(board.point(g.pins[name])))
                    self.assertEqual(board.target_at(g, g.pointer)[0], g.pins[name])
                self.player.click((828, 694))
            if n == 37:
                self.key(pg.K_g)
                self.assertIsNone(board.signal_at(g, cells[0][1].center))
                g.pick_gate("NOT")
                j = g.moving
                slot = next(s for s in board.positions(g.placement_part(j), 0) if g.available(j, s))
                self.player.click(board.block(slot).center)
                self.assertTrue(g.extra_gates)
                self.assertFalse(island_monitor.grove_cells(g))
                self.assertIsNone(board.signal_at(g, cells[0][1].center))
            else:
                g.remove(normalized_wire(g.pins["N-"], g.pins["-"]))
                self.assertEqual([g.live.levels.get(p) for p in outputs], [None, None, 0, None])
                self.assertEqual(g.live.actual, "?")

    def test_selector_switches_signs_even_when_both_inputs_are_high(self):
        g = self.g
        self.mounted(14, "NOT")
        lamp = next(m for m in g.level.modules if m.led)
        g.toggle("A")
        g.toggle("B")
        for reduced in (False, True):
            g.c.reduced_motion = reduced
            images = []
            for _ in range(2):
                g.toggle("C")
                state = icon_state(g, lamp)
                self.assertTrue(state[0])
                self.assertEqual(state[2], g.bits["C"])
                self.assertEqual(bool(state[1]), not reduced)
                images.append(pg.image.tobytes(pixel_part(lamp, state), "RGBA"))
            self.assertNotEqual(*images)

    def test_tide_lock_holds_the_request_while_the_warning_blocks_a_green_gate(self):
        _, gate, _ = self.mounted(33, "NOT")
        g = self.g
        buttons = dict(board.button_faces(g, 0))
        before = g.snapshot()
        self.player.shift_click(buttons["A"].center)
        self.assertTrue(g.is_lit("L"))
        self.player.check_circuit()
        self.assertEqual(g.stage, 1)
        self.player.shift_click(buttons["B"].center)
        self.assertEqual(g.bits, {"A": 1, "B": 1})
        self.assertEqual(gate_values(g, gate), ((1, 0), (True, True)))
        self.assertFalse(g.is_lit("L"))
        self.assertEqual(g.snapshot(), before)
        self.assertIn("High tide", g.trial[1])
        self.player.check_circuit()
        self.assertTrue(g.ready)

    def test_watcher_reports_its_own_power_independently_of_the_flag_match(self):
        g = self.g
        _, gate, _ = self.mounted(34, "NOT")
        g.remove(normalized_wire(g.pins["C+"], g.pins["+"]))
        button = next(i for i, m in enumerate(g.level.modules) if m.power == "C+")
        self.player.shift_click(dict(board.button_faces(g, button))["C"].center)
        self.assertEqual(g.bits["C"], 1)

        def reports():
            with patch.object(island_monitor, "center", wraps=island_monitor.center) as label:
                self.app.draw()
            return [call.args[1] for call in label.call_args_list]

        self.assertIn("C needs C+", reports())
        self.assertNotIn("C Watch", reports())
        self.assertFalse(g.is_lit("L"))
        for pin in ("C+", "+"):
            self.player.click(board.point(g.pins[pin]))
        self.assertIn("C Watch", reports())
        self.assertTrue(g.is_lit("L"))
        self.assertEqual(gate_values(g, gate), ((0, 1), (True, True)))
        before = g.snapshot(), g.bits.copy(), g.hints, len(g.past)
        self.player.click((686, 36))
        self.assertEqual(g.mode, "brief")
        for bits in product((0, 1), repeat=3):
            for pin, bit, key in zip("ABC", bits, (pg.K_1, pg.K_2, pg.K_3), strict=True):
                if g.preview.bits[pin] != bit:
                    self.key(key)
            self.app.draw()
            self.assertEqual(g.preview.outputs["L"], str(int(bits[0] == bits[1] and bits[2])))
        self.player.click((970, 589))
        self.assertEqual((g.snapshot(), g.bits, g.hints, len(g.past)), before)
        self.key(pg.K_3)
        self.assertIn("C Away", reports())
        self.assertFalse(g.is_lit("L"))
        self.assertEqual(gate_values(g, gate), ((0, 1), (True, True)))

    def test_flag_goal_shows_the_current_height_on_the_first_frame(self):
        g = self.g
        self.mounted(34, "NOT")
        board_state = g.snapshot(), g.bits.copy(), g.hints, len(g.past)
        pole = pg.Rect(998, 227, 48, 66)

        def frame(raised, lit, delay=0):
            art = self.frame(pole, delay)
            self.assertEqual(g.preview.bits["B"], int(raised))
            self.assertEqual(g.preview.outputs["L"], lit)
            for height, y in ((True, 234), (False, 273)):
                stripe = g.c.screen.get_at((1040, y)) == pg.Color(WHITE)
                self.assertEqual(stripe, height == raised)
            return art

        for still in (False, True):
            g.c.reduced_motion = still
            g.problem()
            frame(False, "0")
            self.key(pg.K_KP2)
            moving = frame(True, "1")
            self.assertEqual(moving == frame(True, "1", .31), still)
            self.key(pg.K_2)
            frame(False, "0")
            self.key(pg.K_KP2)
            frame(True, "1")
            self.key(pg.K_2)
            self.key(pg.K_2)
            frame(True, "1")
            self.player.click((1024, 389))
            frame(True, "0")
            self.key(pg.K_ESCAPE)
            self.assertEqual((g.snapshot(), g.bits, g.hints, len(g.past)), board_state)

    def test_feeder_lesson_keeps_the_requests_when_enable_is_open(self):
        g = self.g
        self.mounted(12, "NOT")
        before = g.snapshot(), g.bits.copy(), len(g.past)
        for still in (False, True):
            if g.c.reduced_motion != still:
                preferences.toggle(self.app, "reduced_motion")
            g.teach()
            self.app.draw()
            demo = g.example
            for a, b, storm in product((0, 1), repeat=3):
                for pin, value, key in zip("ABC", (a, b, storm), (pg.K_1, pg.K_2, pg.K_KP3), strict=True):
                    if demo.bits[pin] != value:
                        self.key(key)
                expected = {"L": int((a or b) and not storm)}
                self.assertEqual(demo.result, expected)
                area = pg.Rect(559, 308, 578, 269)
                self.assertEqual(self.frame(area, .1) == self.frame(area, .65), still)
                self.key(pg.K_e)
                self.assertEqual(demo.result, {"L": None})
                self.assertIn("no signal from NOT", demo.coach(""))
                self.key(pg.K_e)
                self.assertEqual(demo.result, expected)
            self.key(pg.K_ESCAPE)
            self.assertEqual((g.snapshot(), g.bits, len(g.past)), before)

    def test_feeder_readouts_trace_the_chips_without_grading_the_output(self):
        g = self.g
        i, gate, _ = self.mounted(12, "NOT")
        self.key(pg.K_1)
        self.key(pg.K_3)
        self.assertEqual(gate_values(g, gate), ((1, 0), (True, True)))
        cells = island_monitor.launch_cells(g)
        self.assertEqual(len(cells), 3)
        for (j, rect), pin in zip(cells, "ONP", strict=True):
            self.assertGreater(rect.top, board.library_bottom(g) + 30)
            self.assertLess(rect.bottom, island_monitor.monitor_area(g, board.library_bottom(g)).top)
            self.hover(rect.center)
            self.assertEqual(board.signal_at(g, rect.center), (j, pin))
            self.assertEqual(board.lamp_at(g) is not None, pin == "P")
            self.player.click(rect.center)
            self.assertEqual(g.view.framed, j)
            self.player.click((830, 694))
        self.assertEqual(g.stage, 0)
        g.remove(normalized_wire(g.pins["N-"], g.pins["-"]))
        self.assertEqual(gate_values(g, gate), ((1, None), (True, False)))
        self.assertEqual(board.signal_at(g, cells[1][1].center), (i, "N"))
        self.assertIsNone(g.live.levels.get("P"))
        self.assertFalse(g.hints)

    def test_full_tray_check_shows_the_actual_result_and_the_next_key(self):
        """Keep showing the selected inputs when a full tray stops the feeder."""
        self.mounted(12, "NOT")
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_3)
        self.player.check_circuit()
        self.assertEqual(g.stage, 0)
        self.assertIn("A on, B off, C on", g.message)
        self.assertIn("Stopped", g.message)
        self.assertIn("Turn C off", g.trial[1])
        self.key(pg.K_KP3)
        self.assertTrue(g.can_record)
        self.assertTrue(g.is_lit("L"))
        self.player.check_circuit()
        self.assertEqual(g.stage, 1)
        self.key(pg.K_3)
        self.assertFalse(g.is_lit("L"))
        self.player.check_circuit()
        self.assertTrue(g.ready)

    def test_memory_pulse_follows_only_a_clock_edge(self):
        _, m, _ = self.mounted(20, "D flip-flop")
        g = self.g
        g.toggle("A")
        self.assertIsNone(gate_phase(g, m))
        incoming = gate_values(g, m)[0][0]
        g.tick()
        self.assertEqual(gate_values(g, m)[0][-1], incoming)
        self.assertAlmostEqual(gate_phase(g, m), .56)
        self.app.advance(.2)
        self.assertGreater(gate_phase(g, m), .56)
        self.app.advance(.3)
        self.assertIsNone(gate_phase(g, m))

    def test_memory_case_keeps_every_name_pixel_and_both_signal_legs(self):
        _, memory, _ = self.mounted(40, "D flip-flop")
        for height, above in product((28, 30, 40), (False, True)):
            with self.subTest(height=height, pins_above=above):
                case = pg.Rect(40, 50, 83, height)
                pin_y = case.top - 17 if above else case.bottom + 16
                contacts = ((case.x + 16, pin_y), (case.x + 66, pin_y))
                name = pg.Surface(case.size, pg.SRCALPHA)
                lettering(name, "DFF", (case.w // 2, 7), SHINE, 22)
                letters = [point for point in product(range(case.w), range(13)) if name.get_at(point).a]
                self.assertEqual(len(letters), 104)
                edge = 0 if above else height - 1
                for phase in (None, .56, .73, .99):
                    image = gate_display.gate_frame(memory, case, contacts, (False, True), (), phase)
                    self.assertEqual(image.get_size(), case.size)
                    self.assertTrue(all(image.get_at(point) == pg.Color(SHINE) for point in letters))
                    self.assertEqual(image.get_at((16, edge)), pg.Color(LOW))
                    self.assertEqual(image.get_at((66, edge)), pg.Color(HIGH))

    def test_memory_windows_keep_saved_data_separate_from_unknown_pins_at_every_height(self):
        for height, above in product((28, 30, 40), (False, True)):
            row = height // 2 + 5
            side = min(row, height - 11)
            areas = (pg.Rect(6, side - 7, 12, 15), pg.Rect(43, row - 5, 9, 11), pg.Rect(64, side - 7, 12, 15))

            def windows(d, saved, q, phase=None):
                image = gate_display.memory_frame((83, height), above, (16, 66), (d, q), phase, saved)
                return tuple(pg.image.tobytes(image.subsurface(area), "RGB") for area in areas)

            with self.subTest(height=height, above=above):
                low, high = windows(0, 0, 0), windows(1, 1, 1)
                fault = windows(None, 1, None)
                self.assertEqual(fault[1], high[1])
                self.assertNotEqual(low[1], high[1])
                for i in (0, 2):
                    self.assertEqual(len({low[i], high[i], fault[i]}), 3)
                for phase in (.56, .68, .73, .9, .99):
                    self.assertEqual(windows(0, 1, 1, phase), (low[0], high[1], high[2]))
                    self.assertEqual(windows(1, 0, 0, phase), (high[0], low[1], low[2]))

    def test_fixing_crossed_data_changes_the_next_pair_without_rewriting_the_saved_pair(self):
        self.mounted(43, "D flip-flop")
        g = self.g
        correct = g.wires.copy()
        crossed = BUILDS[43].replace("A D0, B D1", "A D1, B D0")
        g.wires = dict.fromkeys(build(g.pins, crossed, alternate=True), "Auto")
        g.update()
        g.toggle("A")
        g.tick()
        self.assertEqual((g.bits["Q1"], g.bits["Q0"]), (1, 0))
        g.wires = correct
        g.update()
        self.assertEqual(g.pin_readout("Q1"), "Saved 1 · Next 0")
        self.assertEqual(g.pin_readout("Q0"), "Saved 0 · Next 1")
        g.tick()
        self.assertEqual((g.bits["Q1"], g.bits["Q0"]), (0, 1))
        g.remove(next(w for w in g.wires if g.pins["D1"] in w))
        self.assertEqual(g.pin_readout("D0"), "1 now · Tick paused")
        self.assertEqual(g.pin_readout("Q0"), "Saved 1 · Tick paused")

    def test_blocked_tick_interrupts_a_recent_capture_without_replacing_it(self):
        _, memory, rect = self.mounted(18, "D flip-flop")
        g = self.g
        # A drives enable, so releasing the low enable leaves D without a signal.
        plan = "A N-, - N1, N D0, Q0 L, K R1, R2 -"
        g.wires = dict.fromkeys(build(g.pins, plan, alternate=True), "Auto")
        g.update()
        self.hover(rect.center)
        self.frame(rect, .5)
        self.key(pg.K_t)
        self.frame(rect, .06)
        saved = g.last_sample, g.tick_at
        self.assertIsNotNone(gate_phase(g, memory))
        self.key(pg.K_1)
        self.frame(rect, .04)
        self.assertIsNone(g.next_memory)
        self.key(pg.K_t)
        self.frame(rect, .04)
        self.assertIsNotNone(g.blocked_tick_at)
        self.assertIsNone(gate_phase(g, memory))
        self.assertEqual((g.last_sample, g.tick_at), saved)
        self.assertEqual(g.pin_readout("Q0"), "Saved 1 · Tick paused")
        self.assertIn("? No signal", g.pin_readout("D0"))
        self.key(pg.K_1)
        self.assertIsNone(gate_phase(g, memory))

    def test_one_ticket_carries_both_bits_over_the_actual_jumper(self):
        """Live bits change instantly. Slow motion reaches OR after leaving XOR."""
        _, xor, _ = self.mounted(28, "XOR")
        g = self.g
        other = next(m for m in g.circuit.blocks if m.op == "OR")
        wire = normalized_wire(g.pins["X"], g.pins["O1"])
        path = board.paths(g)[wire]
        lengths = arc_lengths(path)
        self.hover((32, 32))
        for bit in (1, 0):
            g.toggle("A")
            self.assertEqual(gate_values(g, other)[0], (bit, 0, bit))
            self.assertEqual(gate_phase(g, xor), 0)
            self.assertIsNone(gate_phase(g, other))
            self.app.advance(CHIP_TIME + .4 * (PERIOD - CHIP_TIME))
            self.app.draw()
            self.assertIsNone(gate_phase(g, xor))
            self.assertIsNone(gate_phase(g, other))
            self.assertEqual(signal_markers(g).keys(), {wire})
            value, pos = signal_markers(g)[wire]
            self.assertEqual(value, bit)
            self.assertAlmostEqual(pos, .4 if wire[0] == g.pins["X"] else .6)
            head = along(path, lengths, pos * lengths[-1])[1]
            ink = gate_display.SHINE if bit else gate_display.DARK
            self.assertEqual(self.player.surface.get_at(head), pg.Color(ink))
            g.c.reduced_motion = True
            self.assertFalse(signal_markers(g))
            g.c.reduced_motion = False
            self.app.advance(.6 * (PERIOD - CHIP_TIME) + .16)
            self.assertFalse(signal_markers(g))
            self.assertIsNone(gate_phase(g, xor))
            self.assertAlmostEqual(gate_phase(g, other), .16 / CHIP_TIME)

    def test_one_bit_panels_predict_real_lamps_without_sampling_the_clock(self):
        g = self.g
        for n in SINGLE_MEMORY:
            self.mounted(n, "D flip-flop")
            lamp = next(m for m in g.level.modules if m.led)
            area = island_monitor.monitor_area(g, board.library_bottom(g))
            self.assertEqual(area.size, island_monitor.TICK_WINDOW.size)
            self.assertGreater(area.top, board.library_bottom(g))
            if g.level.open_gates:
                self.assertLess(area.bottom, 357)
            for bits in product((0, 1), repeat=len(g.bits)):
                g.bits.update(zip(g.bits, bits, strict=True))
                g.stage = 0
                before = g.snapshot(), g.bits.copy(), len(g.past), g.stage
                expected = island_monitor.lamp_after_tick(g, lamp)
                for x in (1016, 1188):
                    self.hover((x, area.centery))
                    self.assertEqual(g.level.modules[board.lamp_at(g)], lamp)
                self.assertEqual((g.snapshot(), g.bits, len(g.past), g.stage), before)
                g.tick()
                self.assertEqual((g.bits["Q0"], g.is_lit("L")), expected)
            g.remove(next(w for w in g.wires if g.pins["D0"] in w))
            self.assertIsNone(g.next_memory)
            self.assertNotEqual(island_monitor.monitor_area(g, board.library_bottom(g)).size, area.size)

    def test_one_bit_card_locates_either_contact_even_while_wiring(self):
        g = self.g
        for n in SINGLE_MEMORY:
            chip, _, _ = self.mounted(n, "D flip-flop")
            column = dict(board.memory_columns(g, chip))[chip]
            d = (column.centerx, column.centery - 9)
            q = (column.centerx, column.centery + 9)
            self.assertTrue(board.card(g, chip).contains(column))
            wire = next(w for w in g.wires if g.pins["D0"] in w)
            source = next(h for h in wire if h != g.pins["D0"])
            g.remove(wire)
            self.key(pg.K_t)
            self.assertIsNone(g.tick_at)
            self.player.click(board.point(source))
            self.hover(d)
            self.assertEqual(board.signal_at(g, d), (chip, "D0"))
            self.player.click(d)
            self.assertEqual((g.start, g.view.framed), (source, chip))
            self.player.click(g.view.screen(board.point(g.pins["D0"])))
            self.assertIn(wire, g.wires)
            self.assertFalse(g.circuit.error)
            self.player.click((829, 694))
            self.hover(q)
            self.assertEqual(board.signal_at(g, q), (chip, "Q0"))
            self.assertTrue(g.level.modules[board.lamp_at(g)].led)
            self.key(pg.K_f)
            self.assertEqual(g.view.framed, chip)
            self.hover(g.view.screen(board.point(g.pins["Q0"])))
            self.assertEqual(board.memory_at(g, g.pointer), (chip, "Q0"))
            self.player.click((829, 694))

    def test_uninspected_chip_shows_the_captured_bit_after_feedback_changes_d(self):
        _, memory, rect = self.mounted(41, "D flip-flop")
        g = self.g
        self.hover((436, 65))
        self.assertIsNone(g.inspected_gate)
        self.assertEqual(gate_values(g, memory)[0], (1, 0))
        with patch.object(gate_display, "storage_cell", wraps=gate_display.storage_cell) as draw:
            self.key(pg.K_t)
            self.frame(rect, .07)
            self.assertEqual(draw.call_args.args[4], (0, 1))
            self.assertGreater(draw.call_args.args[5], .56)
            self.frame(rect, .6)
            self.assertEqual(draw.call_args.args[4:], ((0, 1), None))
            g.c.reduced_motion = True
            self.key(pg.K_t)
            self.assertEqual(self.frame(rect, .07), self.frame(rect, .43))
            self.assertEqual(draw.call_args.args[4:], ((1, 0), None))

    def test_practice_capture_uses_saved_q_in_every_one_bit_lesson(self):
        g = self.g
        area = pg.Rect(559, 309, 578, 174)
        for n in SINGLE_MEMORY:
            self.mounted(n, "D flip-flop")
            saved = g.snapshot(), g.bits.copy(), g.stage, len(g.past)
            for still in (False, True):
                if g.c.reduced_motion != still:
                    preferences.toggle(self.app, "reduced_motion")
                g.teach()
                self.app.draw()
                demo = g.example
                for pattern, _ in demo.exercises:
                    for j, p in enumerate(demo.buttons):
                        if demo.bits[p] != int(pattern[j]):
                            self.key((pg.K_1, pg.K_KP2)[j])
                    incoming = demo.result["D0"]
                    self.assertEqual(self.frame(area, .06) == self.frame(area, .36), still)
                    self.key(pg.K_t)
                    self.assertEqual(demo.bits["Q0"], incoming)
                    self.assertTrue(demo.step_matched)
                    with patch.object(gate_display, "storage_cell", wraps=gate_display.storage_cell) as draw:
                        self.frame(area, .04)
                        self.assertEqual(draw.call_args.args[4], (demo.result["D0"], incoming))
                        self.assertEqual(draw.call_args.args[5] is None, still)
                    self.key(pg.K_RETURN)
                    self.app.draw()
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.bits, g.stage, len(g.past)), saved)

    def test_clock_lesson_keys_use_only_the_visible_practice_circuit(self):
        self.mounted(40, "D flip-flop")
        g = self.g
        before = g.snapshot(), g.bits.copy(), g.stage
        g.teach()
        self.app.draw()
        demo = g.example
        self.key(pg.K_1, mod=pg.KMOD_SHIFT)
        self.key(pg.K_1, repeat=True)
        self.key(pg.K_2)
        self.assertEqual(demo.bits, {"A": 0, "Q0": 0})
        self.key(pg.K_KP1)
        self.key(pg.K_t, repeat=True)
        self.key(pg.K_t, mod=pg.KMOD_CTRL)
        self.assertEqual(demo.bits, {"A": 1, "Q0": 0})
        self.assertIn("D0 is 1. Q0 still holds 0", demo.coach(""))
        self.key(pg.K_t)
        self.assertTrue(demo.step_matched)
        self.key(pg.K_RETURN)
        self.app.draw()
        self.key(pg.K_1)
        self.assertEqual(demo.bits, {"A": 0, "Q0": 1})
        self.assertIn("D0 is 0. Q0 still holds 1", demo.coach(""))
        self.key(pg.K_t)
        self.assertTrue(demo.step_matched)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.bits, g.stage), before)

    def test_visible_tick_key_finishes_the_first_memory_tasks_without_hover(self):
        _, _, case = self.mounted(40, "D flip-flop")
        g = self.g
        self.hover((412, 65))
        self.assertIsNone(g.inspected_gate)
        self.key(pg.K_1)
        self.frame(case, .1)
        self.assertIsNotNone(g.tick_key_target)
        for mod in (pg.KMOD_CTRL, pg.KMOD_ALT, pg.KMOD_SHIFT, pg.KMOD_GUI):
            self.key(pg.K_t, mod=mod)
        self.key(pg.K_t, repeat=True)
        self.assertIsNone(g.tick_at)
        self.key(pg.K_t)
        self.assertEqual((g.bits["Q0"], g.stage), (1, 1))
        g.c.reduced_motion = True
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.assertEqual((g.bits["Q0"], g.stage), (0, 2))
        self.assertTrue(g.ready)

    def test_tick_key_needs_a_visible_control_and_no_edit_or_help_overlay(self):
        _, _, case = self.mounted(41, "D flip-flop")
        g = self.g
        self.hover((412, 65))
        self.assertIsNotNone(g.tick_key_target)
        for edit in (lambda: g.connect(g.pins["Q0"]), lambda: g.pick_part(0),
                     lambda: setattr(g, "selected", next(iter(g.wires)))):
            edit()
            self.key(pg.K_t)
            self.frame(case, .4)
            self.assertIsNone(g.tick_key_target)
            self.key(pg.K_ESCAPE)
            self.key(pg.K_t)
            self.assertIsNone(g.tick_at)
            self.frame(case, .1)
        for mode in (g.controls, g.teach):
            mode()
            self.frame(case, .4)
            self.key(pg.K_t)
            self.assertIsNone(g.tick_at)
            self.key(pg.K_ESCAPE)
            self.key(pg.K_t)
            self.assertIsNone(g.tick_at)
            self.frame(case, .1)
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=case.center, rel=(0, 0), buttons=(0, 0, 0)))
        self.key(pg.K_t)
        self.assertIsNone(g.tick_at)
        self.frame(case, .4)
        self.key(pg.K_t)
        self.assertEqual(g.bits["Q0"], 1)

    def test_table_tick_only_works_while_its_own_clock_is_visible(self):
        _, _, case = self.mounted(41, "D flip-flop")
        g = self.g
        self.hover((412, 65))
        g.open_reference()
        self.key(pg.K_t)
        self.assertIsNone(g.tick_at)
        self.frame(case, .4)
        self.key(pg.K_t)
        self.assertEqual(g.bits["Q0"], 1)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_t)
        self.assertEqual(g.bits["Q0"], 1)

    def test_clock_inspection_can_still_sample_a_connected_d_on_an_incomplete_lamp(self):
        _, _, case = self.mounted(40, "D flip-flop")
        g = self.g
        g.remove(next(w for w in g.wires if g.pins["L"] in w))
        g.toggle("A")
        self.hover((430, 70))
        self.assertTrue(g.circuit.error)
        self.assertIsNotNone(g.next_memory)
        self.key(pg.K_t)
        self.assertEqual((g.bits["Q0"], g.stage), (1, 0))
        g.toggle("A")
        self.hover(case.center)
        self.frame(case, .44)
        self.key(pg.K_t)
        self.assertEqual((g.bits["Q0"], g.stage), (0, 0))
        g.remove(next(w for w in g.wires if g.pins["D0"] in w))
        self.hover(case.center)
        self.frame(case, .44)
        self.key(pg.K_t)
        self.assertIsNone(g.tick_at)

    def test_pair_memory_practice_captures_both_bits_on_one_edge(self):
        g = self.g
        area = pg.Rect(559, 309, 578, 184)
        for n in (43, 44, 45):
            self.mounted(n, "D flip-flop")
            saved = g.snapshot(), g.bits.copy(), g.stage, len(g.past)
            for still in (False, True):
                if g.c.reduced_motion != still:
                    preferences.toggle(self.app, "reduced_motion")
                g.teach()
                self.app.draw()
                demo = g.example
                pairs = []
                for pattern, _ in demo.exercises:
                    for j, p in enumerate(demo.buttons):
                        if demo.bits[p] != int(pattern[j]):
                            self.key((pg.K_1, pg.K_KP2)[j])
                    incoming = [demo.result[p] for p in ("D1", "D0")]
                    self.assertEqual(self.frame(area, .06) == self.frame(area, .36), still)
                    self.key(pg.K_t)
                    pairs.append(demo.stored)
                    self.assertTrue(demo.step_matched)
                    self.assertEqual(demo.stored, "".join(map(str, incoming)))
                    with patch.object(gate_display, "storage_cell", wraps=gate_display.storage_cell) as draw:
                        self.frame(area, .06)
                        upper, lower = draw.call_args_list[-2:]
                        self.assertEqual(upper.args[4], (demo.result["D1"], incoming[0]))
                        self.assertEqual(lower.args[4], (demo.result["D0"], incoming[1]))
                        self.assertEqual(upper.args[5], lower.args[5])
                        self.assertEqual(upper.args[5] is None, still)
                    self.key(pg.K_RETURN)
                    self.app.draw()
                if n == 45:
                    self.assertEqual(pairs, ["01", "10", "10", "11", "00"])
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.bits, g.stage, len(g.past)), saved)

    def test_forecast_uses_one_real_future_row_and_both_lamp_pictures_locate_their_pads(self):
        g = self.g
        for n in island_monitor.PAIRED:
            self.mounted(n, "D flip-flop")
            area = island_monitor.pair_window(g)
            self.assertGreater(area.top, board.library_bottom(g))
            if g.level.open_gates:
                self.assertLess(area.bottom, 357)
            self.assertIsNone(board.signal_at(g, area.center))
            pins = ("L0", "L1") if n == 20 else ("L1", "L0")
            for j in (0, 1):
                panel = island_monitor.tick_panel(area, j)
                for k, pin in enumerate(pins):
                    pos = island_monitor.lamp_cell(panel, 2, k).center
                    self.hover(pos)
                    lamp = board.lamp_at(g)
                    self.assertEqual(g.level.modules[lamp].pins[0], pin)
                    self.assertEqual(board.signal_at(g, pos), (lamp, pin))
                    self.player.click(pos)
                    self.assertEqual(g.view.framed, lamp)
                    self.player.click((830, 694))
            for bits in product((0, 1), repeat=len(g.bits)):
                g.bits.update(zip(g.bits, bits, strict=True))
                g.stage = 0
                before = g.snapshot(), g.bits.copy(), g.stage, len(g.past)
                with patch.object(island_monitor, "pixel_part", wraps=pixel_part) as icons:
                    island_monitor.monitor(g, board.library_bottom(g))
                future = [(call.args[0].pins[0], call.args[1]) for call in icons.call_args_list[2:]]
                self.assertEqual((g.snapshot(), g.bits, g.stage, len(g.past)), before)
                g.tick()
                expected = []
                for pin in pins:
                    state = (g.is_lit(pin),)
                    if n == inspection_belt.STOP:
                        # A real low selects Pass or Clear, with no motion in a forecast.
                        value = int(g.live.actual[g.level.outputs.index(pin)])
                        state += (0, value, False)
                    expected.append((pin, state))
                self.assertEqual(future, expected)
            g.remove(next(w for w in g.wires if g.pins["D1"] in w))
            self.assertIsNone(g.next_memory)
            self.assertIsNone(island_monitor.pair_window(g))
            self.assertIsNone(board.signal_at(g, pos))
            if n == 20:
                bottom = board.library_bottom(g)
                fallback = island_monitor.monitor_area(g, bottom)
                with patch.object(island_monitor, "pixel_part", wraps=pixel_part) as icons:
                    island_monitor.monitor(g, bottom)
                self.assertEqual(tuple(call.args[0].pins[0] for call in icons.call_args_list), pins)
                for k, pin in enumerate(pins):
                    self.hover(island_monitor.lamp_cell(fallback, 2, k).center)
                    self.assertEqual(g.level.modules[board.lamp_at(g)].pins[0], pin)

    def test_carry_follows_the_real_and_and_an_extra_count_during_the_hold(self):
        i, m, case = self.mounted(45, "AND")
        g = self.g
        self.hover(island_monitor.CARRY.center)
        self.assertEqual(board.signal_at(g, g.pointer), (i, "P"))
        self.assertFalse(any(island_monitor.CARRY.colliderect(board.card(g, j)) for j in board.visible_cards(g)))
        self.key(pg.K_f)
        self.assertEqual(g.view.framed, i)
        self.player.click((829, 694))
        self.hover(case.center)
        self.frame(case, .5)
        self.assertIsNone(island_monitor.carry_gate(g))
        self.assertIsNone(island_monitor.pair_window(g))
        self.assertIsNone(board.signal_at(g, island_monitor.CARRY.center))
        self.hover((434, 64))
        self.key(pg.K_1)
        for old, new, stage in ((0, 1, 1), (1, 2, 2), (2, 3, 2)):
            self.assertEqual(gate_values(g, m)[0][-1], old % 2)
            self.key(pg.K_t)
            self.frame(case, .14)
            self.assertEqual((g.memory_value(g.bits), g.stage), (new, stage))
        self.key(pg.K_1)
        self.assertIn("hold 3/4 cartons", g.trial[1])
        self.key(pg.K_t)
        self.frame(case, .14)
        self.key(pg.K_1)
        self.assertIn("from 11 to 00", g.trial[1])
        self.key(pg.K_t)
        self.assertEqual(g.memory_value(g.bits), 0)
        self.assertTrue(g.ready)

    def test_lighthouse_preview_advances_wraps_and_only_sweeps_the_new_beam(self):
        self.mounted(20, "D flip-flop")
        g = self.g
        saved = g.snapshot(), g.bits.copy(), len(g.past)
        west, east = pg.Rect(780, 212, 108, 92), pg.Rect(942, 212, 108, 92)
        self.assertEqual(g.level.outputs, ("L1", "L0", "D1", "D0"))
        icons = objective_icons(g.level, g.number, False, lights_on={"L0"})
        self.assertEqual([label for _, label in icons], ["W L0 K0", "E L1 K1"])
        for (sprite, label), lit in zip(icons, (True, False), strict=True):
            lamp = next(m for m in g.level.modules if m.pins[0] == label.split()[1])
            self.assertEqual(pg.image.tobytes(sprite, "RGBA"), pg.image.tobytes(pixel_part(lamp, (lit,), 2), "RGBA"))
        for still in (False, True):
            if g.c.reduced_motion != still:
                preferences.toggle(self.app, "reduced_motion")
            g.problem()
            self.app.draw()
            demo = g.preview
            for j, (pair, rising) in enumerate((("01", "L0"), ("01", None), ("10", "L1"), ("11", "L0"), ("00", None))):
                if j in (1, 2):
                    self.key(pg.K_KP2)
                self.assertIn(f"Tick {pair} ({int(pair, 2)})", demo.result(demo.outputs))
                self.key(pg.K_t)
                self.assertEqual(demo.outputs["L1"] + demo.outputs["L0"], pair)
                start = self.frame(west, 0), self.frame(east, 0)
                end = self.frame(west, .29), self.frame(east, 0)
                self.assertEqual(start[0] != end[0], rising == "L0" and not still)
                self.assertEqual(start[1] != end[1], rising == "L1" and not still)
                self.assertIn(f"Now {pair} ({int(pair, 2)})", demo.result(demo.outputs))
            self.key(pg.K_ESCAPE)
            self.assertEqual((g.snapshot(), g.bits, len(g.past)), saved)

    def test_duet_practice_reacts_only_to_the_new_note(self):
        self.mounted(43, "D flip-flop")
        self.g.teach()
        self.app.draw()
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.key(pg.K_RETURN)
        self.app.draw()
        self.key(pg.K_KP2)
        self.key(pg.K_t)
        demo = self.g.example
        self.assertEqual((demo.before_tick, demo.stored), ("01", "11"))
        top, bottom = pg.Rect(1032, 362, 48, 36), pg.Rect(1032, 421, 48, 36)
        self.app.draw()
        upper, lower = set(), set()
        for _ in range(7):
            upper.add(self.frame(top, .12))
            lower.add(self.frame(bottom, 0))
        self.assertGreater(len(upper), 1)
        self.assertEqual(len(lower), 1)
        self.key(pg.K_t)
        self.assertEqual((demo.before_tick, demo.stored), ("11", "11"))
        self.assertEqual(self.frame(top, 0), self.frame(top, .32))

    def test_clock_art_follows_the_bit_that_rose_and_stops_on_hold(self):
        g = self.g
        seen = set()
        # Input patterns exercise a hold, a rising edge on each lamp and simultaneous storage.
        for n, cases in {40: ("1", "1"), 18: ("0",), 41: ("",), 19: ("1", "0"), 42: ("10", "11"),
                         43: ("11",), 44: ("10", "11"), 45: ("1", "1"), 20: ("10", "10"),
                         48: ("10", "00"), 49: ("", "", "", ""), 50: ("10", "10", "01")}.items():
            g.begin(n)
            g.place_all()
            g.wires = dict.fromkeys(build(g.pins, BUILDS[n]), "Auto")
            g.update()
            self.assertFalse(g.circuit.error)
            self.hover((432, 66))
            lamps = [(i, part) for i, part in enumerate(g.level.modules) if part.led]
            for inputs in cases:
                g.bits.update(zip("AB", map(int, inputs)))
                old = {m: g.is_lit(m.pins[0]) for _, m in lamps}
                self.key(pg.K_t)
                self.assertIsNotNone(g.tick_at)
                for i, m in lamps:
                    with self.subTest(fixture=m.fixture, inputs=inputs):
                        if old[m] or not g.is_lit(m.pins[0]):
                            self.assertEqual(clock_frame(g, m), 0)
                            continue
                        seen.add(m.fixture)
                        case = board.body(g, i)
                        g.c.reduced_motion = True
                        steady = self.frame(case, 0)
                        self.assertEqual(clock_frame(g, m), 0)
                        g.c.reduced_motion = False
                        pictures = set()
                        for step in range(6):
                            g.tick_at = g.time - .12 * step - .06
                            self.assertEqual(clock_frame(g, m), step + 1)
                            pictures.add(self.frame(case, 0))
                        self.assertGreaterEqual(len(pictures), 2)
                        self.assertEqual(self.frame(case, .17), steady)
                        g.tick_at = g.time
                self.app.advance(.85)
        self.assertEqual(seen, CLOCK_ART)

    def test_inspect_clock_captures_old_d_before_feedback_changes_it(self):
        i, memory, case = self.mounted(41, "D flip-flop")
        g = self.g
        self.hover(case.center)
        self.key(pg.K_t)
        self.frame(case, .44)
        self.assertEqual(g.inspected_gate, i)
        self.key(pg.K_t, mod=pg.KMOD_CTRL)
        self.assertIsNone(g.tick_at)
        self.assertEqual(gate_values(g, memory)[0], (1, 0))
        self.key(pg.K_t)
        self.key(pg.K_t, repeat=True)
        self.assertEqual(g.stage, 1)
        self.assertEqual(gate_values(g, memory)[0], (0, 1))
        with patch.object(g.c, "text", wraps=g.c.text) as draw:
            first = self.frame(case, .07)
        labels = [call.args[0] for call in draw.call_args_list if call.args[1] == 1100]
        self.assertEqual(labels, ["0 to 1", "1 to 0"])
        self.assertNotEqual(first, self.frame(case, .23))
        self.assertEqual(self.frame(case, .82), self.frame(case, .64))
        g.c.reduced_motion = True
        self.key(pg.K_t)
        self.assertEqual(gate_values(g, memory)[0], (1, 0))
        self.assertEqual(g.stage, 2)
        for area in (case, pg.Rect(940, 16, 322, 276)):
            self.assertEqual(self.frame(area, .05), self.frame(area, .34))
        other = next(j for j, m in enumerate(g.level.modules) if m.op == "NOT")
        self.hover(board.body(g, other).center)
        self.frame(case, .43)
        self.assertEqual(g.inspected_gate, other)
        self.key(pg.K_t)
        self.assertEqual(g.bits["Q0"], 0)

    def test_inspect_pair_can_hold_and_requires_both_clock_inputs(self):
        i, memory, case = self.mounted(50, "D flip-flop")
        g = self.g
        self.hover(case.center)
        self.frame(case, .42)
        self.assertEqual(g.inspected_gate, i)
        self.key(pg.K_t)
        with patch.object(g.c, "text", wraps=g.c.text) as draw:
            self.frame(case, .21)
        self.assertIn("held 00", [call.args[0] for call in draw.call_args_list])
        self.key(pg.K_1)
        self.assertEqual(gate_values(g, memory)[0], (1, 0))
        self.player.click((1141, 532))
        self.frame(case, .53)
        self.assertEqual(g.inspected_gate, i)
        self.assertEqual(g.memory_value(g.bits), 1)
        self.assertEqual(g.memory_value(g.next_memory), 3)
        g.remove(next(w for w in g.wires if g.pins["D1"] in w))
        self.hover(case.center)
        with patch.object(gate_display, "wrap", wraps=gate_display.wrap) as draw:
            self.frame(case, .53)
        self.assertIn("No signal at D1", draw.call_args.args[1])
        self.assertIsNone(g.next_memory)
        self.key(pg.K_t)
        self.assertIsNone(g.tick_at)
        self.assertEqual(g.memory_value(g.bits), 1)
        self.assertFalse(g.alert)
        self.assertIsNotNone(g.blocked_tick_at)
        with patch.object(gate_display, "paused_wave", wraps=gate_display.paused_wave) as stopped:
            self.frame(case, .08)
        self.assertEqual(g.inspected_gate, i)
        stopped.assert_called_once()
        self.assertAlmostEqual(stopped.call_args.args[-1], .08)

    def test_short_hides_pin_signals_but_does_not_erase_either_saved_bit(self):
        self.mounted(43, "D flip-flop")
        g = self.g
        self.hover((432, 66))
        self.key(pg.K_1)
        self.app.draw()
        self.key(pg.K_t)
        self.assertEqual((g.bits["Q1"], g.bits["Q0"]), (0, 1))
        for pin in ("+", "-"):
            self.player.click(board.point(g.pins[pin]))
        self.assertTrue(g.circuit.short)
        before = g.snapshot(), g.bits.copy(), g.past[:]
        for i, part in enumerate(g.level.modules):
            if part.label != "D flip-flop":
                continue
            d, q = part.pins
            case = board.body(g, i)
            self.hover(case.center)
            self.frame(case, .45)
            self.key(pg.K_t)
            with patch.object(gate_display, "center", wraps=gate_display.center) as labels, patch.object(
                    gate_display, "storage_cell", wraps=gate_display.storage_cell) as cells:
                self.frame(case, .12)
            self.assertEqual(g.inspected_gate, i)
            inspector, = (c for c in cells.call_args_list if c.kwargs.get("inspector"))
            self.assertEqual(inspector.kwargs["saved"], g.bits[q])
            self.assertEqual(g.pin_readout(q), f"Conflict · Saved {g.bits[q]}")
            self.assertEqual(g.pin_readout(d), "? Conflict")
            self.assertEqual(inspector.args[4], (None, None))  # The leads still have no valid reading.
            mounted = [c.kwargs["saved"] for c in cells.call_args_list if c.kwargs.get("mounted")]
            self.assertCountEqual(mounted, [0, 1])
            text = [call.args[1] for call in labels.call_args_list]
            self.assertIn("Clock paused", text)
            self.assertIn(f"{d} = ?", text)
            self.assertIn(f"{q} = {g.bits[q]}", text)
            self.assertEqual(gate_values(g, part)[0], (None, None))
            self.assertIsNone(g.next_memory)
            self.assertEqual((g.snapshot(), g.bits, g.past), before)

    def test_quick_click_cannot_reach_cards_under_an_inspection(self):
        """A click or hotkey can arrive after mouse motion and before the next frame."""
        i, _, case = self.mounted(41, "D flip-flop")
        g = self.g
        hidden = board.card(g, i).center
        before = g.snapshot(), dict(g.bits)
        for action in (1, 3, "Tick"):
            self.hover(case.center)
            self.frame(case, .42)
            self.assertEqual(g.inspected_gate, i)
            self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=hidden, rel=(0, 0), buttons=(0, 0, 0)))
            if action == "Tick":
                self.key(pg.K_t)
            else:
                for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                    self.app.event(pg.event.Event(kind, pos=hidden, button=action))
            self.assertIsNone(g.moving)
            self.assertEqual(before, (g.snapshot(), g.bits))
        # Once the library is visible, the same right-click returns the part.
        self.player.click(hidden, 3)
        self.assertIsNone(g.slots[i])

    def test_monitor_distinguishes_unsafe_open_and_valid_off(self):
        g = self.g
        self.mounted(8, "AND")

        def status():
            with patch.object(island_monitor, "center", wraps=island_monitor.center) as draw:
                self.app.draw()
            return draw.call_args.args[1].split()[-1]

        self.assertEqual(status(), "OFF")
        for pin in ("+", "-"):
            self.player.click(board.point(g.pins[pin]))
        self.assertEqual(status(), "!")
        self.assertEqual(gate_display.source_caption(g.circuit, "P1"), "Conflict")
        g.history()
        g.remove(normalized_wire(g.pins["A"], g.pins["P1"]))
        self.assertEqual(status(), "?")
        g.history()
        g.toggle("A")
        g.toggle("B")
        self.assertEqual(status(), "ON")
        for pin in ("R1", "R2"):
            self.player.click(board.point(g.pins[pin]))
        self.assertEqual(status(), "!")

    def test_inspection_isolates_the_gate_and_its_live_wires(self):
        _, xor, _ = self.mounted(28, "XOR")
        g = self.g
        i = next(i for i, m in enumerate(g.level.modules) if m.op == "OR")
        rect = board.body(g, i)
        g.toggle("A")
        self.hover(rect.center)
        self.frame(rect, .46)
        nodes = g.circuit.nodes
        self.assertEqual(signal_inks(g), {nodes["C"]: LOW, nodes["X"]: HIGH, nodes["O"]: HIGH})
        self.assertIsNone(gate_phase(g, xor))
        self.assertIsNotNone(gate_phase(g, g.level.modules[i]))
        self.key(pg.K_2)
        g.c.reduced_motion = True
        self.assertEqual(signal_inks(g), {nodes["C"]: LOW, nodes["X"]: LOW, nodes["O"]: LOW})
        self.assertFalse(signal_markers(g))
        self.player.click(board.point(g.pins["O1"]))
        g.c.reduced_motion = False
        self.app.advance(1.6)
        self.assertTrue(g.start)
        self.assertFalse(signal_inks(g))
        self.assertFalse(signal_markers(g))

    def test_separate_branches_and_the_clock_boundary(self):
        self.mounted(37, "AND")
        g = self.g
        self.assertEqual(signal_chain(g.circuit).layers, {"P": 0, "O": 0, "T": 1, "H": 2})
        g.toggle("A")
        for step, active in enumerate(({"O", "P"}, {"T"}, {"H"})):
            self.app.advance(PERIOD if step else .15)
            live = {m.pins[-1] for m in g.circuit.blocks if gate_phase(g, m) is not None}
            self.assertEqual(live, active)
        _, memory, _ = self.mounted(50, "D flip-flop")
        self.assertEqual(signal_chain(g.circuit).layers, {"E": 0, "N": 0, "P": 1, "T": 1})
        g.toggle("A")
        g.tick()
        stored = dict(g.bits)
        self.assertEqual(stored["Q0"], 1)
        self.assertIsNotNone(gate_phase(g, memory))
        self.assertTrue(all(gate_phase(g, m) is None for m in g.circuit.blocks))
        self.app.advance(CLOCK_CAPTURE + PERIOD + CHIP_TIME + .31)
        expected = {normalized_wire(g.pins[p], g.pins[d]) for p, d in (("P", "D0"), ("T", "D1"))}
        self.assertEqual(signal_markers(g).keys(), expected)
        self.assertIsNone(gate_phase(g, memory))
        self.assertEqual(g.bits, stored)

    def test_cross_board_detour_uses_the_right_side_of_each_badge(self):
        self.mounted(28, "XOR")
        g = self.g
        a, b = g.pins["X"], g.pins["O1"]
        via = hole(1, 4, 1)
        first, second = normalized_wire(a, via), normalized_wire(via, b)
        g.pages = 2
        g.wires.pop(normalized_wire(a, b))
        g.wires.update({first: "Auto", second: "Auto"})
        g.update()
        self.assertFalse(g.circuit.error)
        g.toggle("A")
        dt = (PERIOD - CHIP_TIME) / 4
        self.app.advance(CHIP_TIME + dt / 2)
        for wire, page in ((first, 0), (first, 1), (second, 1), (second, 0)):
            for view in (0, 1):
                g.page = view
                self.app.draw()
                marks = signal_markers(g)
                if view == page:
                    self.assertEqual(marks.keys(), {wire})
                    self.assertAlmostEqual(marks[wire][1], .5)
                else:
                    self.assertFalse(marks)
            self.app.advance(dt)

    def test_signal_follows_a_resistive_input_and_stops_on_disconnection(self):
        self.mounted(34, "NOT")
        g = self.g
        plan = BUILDS[34].replace("X N1", "X R2, R1 N1").replace("K R1, R2 -", "K -")
        g.wires = dict.fromkeys(build(g.pins, plan), "Auto")
        g.update()
        chain = signal_chain(g.circuit)
        for hop, pins in enumerate((("X", "R2"), ("R1", "N1"))):
            a, b = (g.pins[p] for p in pins)
            self.assertEqual(chain.wires[normalized_wire(a, b)], ("X", a, hop, 2))
        g.remove(normalized_wire(g.pins["X"], g.pins["R2"]))
        self.assertFalse(signal_chain(g.circuit).wires)

    def test_nano_lessons_send_real_signals_without_changing_the_wired_board(self):
        g = self.g
        area = pg.Rect(559, 308, 578, 269)
        for n in (15, 16, 17):
            self.mounted(n, "MCU • copy" if n == 15 else "MCU • mask")
            g.toggle("A")
            before = g.snapshot(), g.bits.copy(), len(g.past), g.stage, g.hints
            for still in (False, True):
                if g.c.reduced_motion != still:
                    preferences.toggle(self.app, "reduced_motion")
                g.teach()
                self.app.draw()
                demo = g.example
                if n == 15:
                    self.key(pg.K_1)
                    self.assertIsNone(demo.result["L"])
                    self.key(pg.K_RETURN)
                    self.app.draw()
                    self.assertTrue(demo.powered)
                self.key(pg.K_1, repeat=True)
                self.key(pg.K_KP1, mod=pg.KMOD_CTRL)
                self.assertFalse(any(demo.bits.values()))
                for index, expected in enumerate(g.level.table):
                    mask = format(index, f"0{len(demo.bits)}b")
                    for j, pin in enumerate(demo.buttons):
                        if demo.bits[pin] != int(mask[j]):
                            self.key((pg.K_1, pg.K_KP2, pg.K_3)[j])
                    self.assertEqual(demo.result, {"L": int(expected)})
                    self.assertEqual(self.frame(area, .12) == self.frame(area, .65), still)
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.bits, len(g.past), g.stage, g.hints), before)

    def test_duet_sheet_samples_both_bits_but_ticks_only_the_selected_practice_chip(self):
        self.mounted(43, "D flip-flop")
        g = self.g
        for code in (pg.K_1, pg.K_t, pg.K_1, pg.K_2):
            self.app.draw()
            self.key(code)
        self.assertEqual((g.live.inputs, g.live.actual), ("0101", "0110"))
        before = g.snapshot(), g.bits.copy(), g.stage, g.tick_at, len(g.past)
        self.player.click((840, 36))
        self.assertEqual((g.pin_setting, g.pin_stored), (0, 1))
        future, paused = memory_forecast(g)
        self.assertEqual((future.inputs, future.actual, paused), ("0110", "1010", ""))
        self.app.draw()
        self.key(pg.K_t, repeat=True)
        self.key(pg.K_t, mod=pg.KMOD_CTRL)
        self.assertEqual(g.pin_stored, 1)
        self.key(pg.K_t)
        self.assertEqual((g.pin_setting, g.pin_stored), (0, 0))
        self.player.click((365, 466))  # D still matches, but the stored bit has changed.
        self.assertEqual((g.pin_setting, g.pin_stored), (0, 1))
        self.player.click((226, 290))
        self.assertEqual(g.sheet_module.pins, ("D1", "Q1"))
        self.assertEqual((g.pin_setting, g.pin_stored), (1, 0))
        self.player.click((143, 559))
        self.assertEqual(g.pin_setting, 0)
        self.key(pg.K_KP1)
        self.key(pg.K_t)
        self.key(pg.K_1)
        self.assertEqual((g.pin_setting, g.pin_stored), (0, 1))
        self.assertIs(memory_forecast(g)[0], future)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.tick_at, len(g.past)), before)
        self.app.draw()
        self.key(pg.K_t)
        self.assertIs(g.live, future)

    def test_detached_data_keeps_stored_bit_and_stops_the_pair_forecast(self):
        self.mounted(49, "D flip-flop")
        g = self.g
        self.app.draw()
        self.key(pg.K_t)
        g.remove(next(w for w in g.wires if g.pins["D0"] in w))
        self.player.click(board.point(g.pins["D0"]))
        before = g.start, g.snapshot(), g.bits.copy(), g.hints
        self.assertEqual(g.start, g.pins["D0"])
        self.player.click((840, 36))
        self.assertIsNone(practice_setup(g, g.sheet_module))
        self.assertEqual(g.pin_stored, 1)
        self.assertEqual(memory_forecast(g), (None, "No signal at D0"))
        self.app.draw()
        self.key(pg.K_t)
        self.assertEqual(g.pin_stored, 0)
        g.select_pin_demo(next(m for m in g.level.modules if m.pins[0] == "D1"))
        self.assertEqual((g.pin_setting, g.pin_stored), (1, 0))
        self.assertEqual(memory_forecast(g), (None, "No signal at D0"))
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.start, g.snapshot(), g.bits, g.hints), before)

    def test_sheet_clock_follows_feedback_and_lamp_wiring_without_changing_the_copy(self):
        for n in (41, 46):
            self.mounted(n, "D flip-flop")
            g = self.g
            if n == 46:
                self.key(pg.K_1)
            self.player.click((840, 36))
            self.assertEqual((g.pin_setting, g.pin_stored), (1, 0))
            future, _ = memory_forecast(g)
            self.assertEqual(future.actual, "10" if n == 41 else "01")
            self.app.draw()
            for still in (False, True):
                self.app.settings["reduced_motion"] = g.c.reduced_motion = still
                self.key(pg.K_t)
                self.assertEqual((g.pin_setting, g.pin_stored), (1, 1))
                self.assertEqual(g.bits["Q0"], 0)
                rect = (214, 279 + 32 * (len(g.level.modules) + 1), 135, 51)
                self.assertEqual(self.frame(rect, .07) == self.frame(rect, .5), still)
            self.key(pg.K_ESCAPE)
            self.app.draw()
            self.key(pg.K_t)
            self.assertIs(g.live, future)

    def test_exit_sign_cycles_only_the_practice_program(self):
        self.mounted(38, "MCU • program")
        g = self.g
        self.player.check_circuit()
        before = g.snapshot(), g.bits.copy(), len(g.past), g.stage, g.hints
        g.teach()
        self.app.draw()
        demo = g.example
        self.key(pg.K_p, mod=pg.KMOD_CTRL)
        self.key(pg.K_p, repeat=True)
        for name, states in (("Copy", "01"), ("Invert", "10"), ("Always on", "11")):
            self.assertEqual(demo.program, name)
            for state in states:
                self.assertEqual(demo.result["L"], int(state))
                self.assertIn(name, demo.coach(""))
                self.key(pg.K_1)
            self.key(pg.K_p)
        self.assertEqual(demo.program, "Copy")
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.program, "Invert")
        self.assertEqual((g.snapshot(), g.bits, len(g.past), g.stage, g.hints), before)

    def test_nano_sheet_keeps_power_and_open_contacts_out_of_the_practice_word(self):
        g = self.g
        _, module, _ = self.mounted(15, "MCU • copy")
        g.toggle("A")
        g.remove(next(w for w in g.wires if g.pins["G"] in w))
        self.player.check_circuit()
        self.player.click(board.point(g.pins["-"]))
        held = g.start, g.snapshot(), g.bits.copy(), g.hints
        self.assertEqual(g.start, g.pins["-"])
        self.player.click((843, 36))
        self.assertIsNone(practice_setup(g, module))
        self.assertEqual(sheet_keys(module), {"1": ("I", 1)})
        note = nano_path(g, module, *gate_values(g, module))
        self.assertIn("no output", note)
        self.assertIn("Check the return at G", note)
        self.app.draw()
        self.key(pg.K_1)
        self.assertIsNone(g.live.levels.get("E"))
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.start, g.snapshot(), g.bits, g.hints), held)
        self.player.click(board.point(g.pins["G"]))
        self.assertEqual(g.live.levels["E"], 1)
        g.remove(next(w for w in g.wires if g.pins["I"] in w))
        g.datasheet()
        self.assertIsNone(practice_setup(g, module))
        self.assertIn("D2 (I)", nano_path(g, module, *gate_values(g, module)))

    def test_nano_sheet_uses_actual_header_order_and_leaves_the_fault_intact(self):
        g = self.g
        _, module, _ = self.mounted(16, "MCU • mask")
        plan = BUILDS[16].replace("A I, B J", "A J, B I")
        g.wires = dict.fromkeys(build(g.pins, plan), "Auto")
        g.update()
        self.player.check_circuit()
        self.player.click((640, 692))
        before = g.snapshot(), g.bits.copy(), g.marked_case, g.indication, g.hints
        self.player.click((845, 36))
        self.assertEqual((g.bits, g.pin_setting), ({"A": 0, "B": 1}, 2))
        self.assertIn("B feeds I", nano_path(g, module, *gate_values(g, module)))
        self.app.draw()
        self.key(pg.K_1)
        self.assertEqual(g.pin_setting, 0)
        top = island_guide.practice_area(g.level).top + 64
        self.player.click(nano_sheet.card(top, "J").center)  # D3 in the practice diagram
        self.assertEqual(g.pin_setting, 1)
        self.player.click(nano_sheet.copy_button(top).center)
        self.assertEqual(g.pin_setting, 2)
        self.key(pg.K_KP2)
        self.assertEqual(g.pin_setting, 3)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.bits, g.marked_case, g.indication, g.hints), before)

    def test_exit_sign_sheet_tracks_the_lesson_program_separately_from_the_board(self):
        g = self.g
        self.mounted(38, "MCU • program")
        g.teach()
        self.app.draw()
        self.key(pg.K_1)
        self.assertEqual((g.example.program, g.program), ("Copy", "Invert"))
        self.player.click((665, 645))
        self.assertEqual(g.pin_setting, 1)
        with patch("battery_quest.island.island_guide.programmed_output", return_value=1) as output:
            self.app.draw()
            output.assert_called_once_with("Copy", 1)
        self.key(pg.K_1)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.example.bits["A"], g.program), ("lesson", 1, "Invert"))
        self.key(pg.K_ESCAPE)
        self.player.click((845, 36))
        self.assertEqual(g.pin_setting, 0)
        self.assertEqual(g.live.actual, "1")

    def test_nano_sheet_distinguishes_the_relay_output_and_stored_light_from_e(self):
        g = self.g
        for n, pin, word, phrase in ((17, "C", 0, "OR reads E = 0 and C = 1"),
                                     (39, "A", 2, "AND reads E = 1 and C = 0"),
                                     (48, "Q0", 2, "Q0 drives L"),
                                     (50, "A", 2, "E feeds P1, T1")):
            with self.subTest(n=n):
                _, module, _ = self.mounted(n, "MCU • mask")
                g.bits[pin] = 1
                g.datasheet()
                self.app.draw()
                self.assertEqual(g.pin_setting, word)
                self.assertIn(phrase, nano_path(g, module, *gate_values(g, module)))
                before = g.snapshot(), g.bits.copy(), g.stage, g.live.actual
                self.key(pg.K_1)
                self.key(pg.K_2)
                self.assertEqual(g.pin_setting, 3 - word)
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.bits, g.stage, g.live.actual), before)

    def test_nano_readings_share_no_click_targets_with_parts_or_each_other(self):
        g = self.g
        for n, names in ((15, "VGIE"), (38, "VGIE"), (16, "VGIJE"), (39, "VGIJEP"), (17, "VGIJEO")):
            g.begin(n)
            self.assertFalse(island_monitor.nano_cells(g))
            self.player.place_wires(n, alternate=True)
            cells = island_monitor.nano_cells(g)
            self.assertEqual("".join(p for _, p, _ in cells), names)
            occupied = [board.card(g, j) for j in board.visible_cards(g)]
            occupied.append(island_monitor.monitor_area(g, board.library_bottom(g)))
            before = g.snapshot(), len(g.past)
            for i, pin, rect in cells:
                self.assertEqual(rect.collidelist(occupied), -1)
                occupied.append(rect)
                self.hover(rect.center)
                self.assertEqual(board.signal_at(g, g.pointer), (i, pin))
                self.assertEqual(board.lamp_at(g) is not None, pin == names[-1])
                if pin == "E":
                    self.key(pg.K_f)
                else:
                    self.player.click(rect.center)
                self.assertEqual(g.view.framed, i)
                self.hover(g.view.screen(board.point(g.pins[pin])))
                self.assertEqual(board.target_at(g, g.pointer)[0], g.pins[pin])
                self.assertEqual(self.player.surface.get_at(rect.topleft), pg.Color(island_monitor.GOLD))
                self.player.click((828, 694))
            self.assertEqual((g.snapshot(), len(g.past)), before)

    def test_nano_input_sources_survive_bad_wiring_and_zoom_with_a_loose_supply(self):
        g = self.g
        i, m, _ = self.mounted(16, "MCU • mask")
        plan = BUILDS[16].replace("A I, B J", "A J, B I")
        g.wires = dict.fromkeys(build(g.pins, plan, alternate=True), "Auto")
        g.update()
        self.player.check_circuit()
        self.assertEqual(g.marked_case.pin, "I")
        self.player.click((640, 692))

        def read(p):
            return island_monitor.nano_reading(g, m, p)[0]

        self.assertEqual((read("I"), read("J")), ("B = 1", "A = 0"))
        g.wires = dict.fromkeys(build(g.pins, BUILDS[16]), "Auto")
        g.update()
        for pin in ("PWR", "I", "G"):
            g.remove(next(w for w in g.wires if g.pins[pin] in w))
        self.assertEqual((read("I"), read("J"), read("E")), ("Open", "B = ?", "Need G"))
        self.assertEqual(g.pin_readout("J"), "? B has no power")
        g.wires[normalized_wire(g.pins["G"], g.pins["+"])] = "Auto"
        g.update()
        self.assertEqual((read("G"), read("E")), ("Wrong", "Check G"))
        g.remove(next(w for w in g.wires if g.pins["G"] in w))
        self.assertEqual(read("G"), "Open")
        self.player.click(board.point(g.pins["-"]))
        cell = next(rect for _, pin, rect in island_monitor.nano_cells(g) if pin == "G")
        self.player.click(cell.center)
        self.assertEqual((g.start, g.view.framed), (g.pins["-"], i))
        self.player.click(g.view.screen(board.point(g.pins["G"])))
        self.assertEqual(read("G"), "0 V")

    def test_curtain_has_an_independent_preview_and_no_hidden_readings(self):
        g = self.g
        i, _, rect = self.mounted(39, "AND")
        before = g.snapshot(), g.bits.copy(), len(g.past)
        pos = island_monitor.nano_cells(g)[-1][2].center
        scene = pg.Rect(753, 203, 324, 110)
        for still in (False, True):
            if g.c.reduced_motion != still:
                preferences.toggle(self.app, "reduced_motion")
            g.problem()
            self.app.draw()
            self.assertIsNone(board.signal_at(g, pos))
            self.assertEqual(g.preview.outputs["L"], "0")
            self.key(pg.K_2)
            self.assertEqual(g.preview.outputs["L"], "1")
            self.assertEqual(self.frame(scene, .05) == self.frame(scene, .48), still)
            self.key(pg.K_3)
            self.assertEqual(g.preview.outputs["L"], "0")
            self.key(pg.K_ESCAPE)
            self.assertEqual((g.snapshot(), g.bits, len(g.past)), before)
        self.hover(rect.center)
        self.frame(rect, .4)
        self.assertEqual(g.inspected_gate, i)
        self.assertIsNone(board.signal_at(g, pos))
        self.hover((500, 65))
        self.assertEqual(board.signal_at(g, pos), (i, "P"))
        self.key(pg.K_g)
        self.assertIsNone(board.signal_at(g, pos))
        g.pick_gate("NOT")
        j = g.moving
        slot = next(s for s in board.positions(g.placement_part(j), 0) if g.available(j, s))
        self.player.click(board.block(slot).center)
        self.assertTrue(g.extra_gates)
        self.assertIsNone(board.signal_at(g, pos))

    def test_first_grove_lamps_keep_their_final_picture_without_motion(self):
        """A berry glints, a star crosses the moon and both keys lift the shackle."""
        g = self.g
        for level, initial, change in ((26, "", "A"), (7, "A", "A"), (8, "A", "B")):
            self.g.c.reduced_motion = False
            g.begin(level)
            self.player.place_wires(level)
            lamp = next(m for m in g.level.modules if m.led)
            for pin in initial:
                g.toggle(pin)
            self.assertFalse(g.is_lit("L"))
            self.assertEqual(clock_frame(g, lamp), 0)
            g.toggle(change)
            self.assertTrue(g.is_lit("L"))
            frames = set()
            for step in range(1, 7):
                self.assertEqual(clock_frame(g, lamp), step)
                frames.add(pg.image.tobytes(pixel_part(lamp, icon_state(g, lamp)), "RGBA"))
                self.app.advance(.121)
            self.assertEqual(len(frames), 6)
            self.assertEqual(icon_state(g, lamp), (True,))
            g.c.reduced_motion = True
            g.toggle(change)
            self.assertEqual(icon_state(g, lamp), (False,))
            g.toggle(change)
            self.assertEqual(icon_state(g, lamp), (True,))

    def test_nano_objectives_each_react_only_to_a_lit_lamp(self):
        g = self.g
        for n, start, change in ((15, "", "A"), (38, "A", "A"), (16, "AB", "B"), (39, "ABC", "B"), (17, "AB", "C")):
            g.begin(n)
            self.player.place_wires(n)
            lamp = next(m for m in g.level.modules if m.led)
            for pin in start:
                g.toggle(pin)
            self.assertFalse(g.is_lit("L"))
            self.assertEqual(clock_frame(g, lamp), 0)
            g.toggle(change)
            self.assertTrue(g.is_lit("L"))
            images = set()
            for frame in range(1, 7):
                self.assertEqual(clock_frame(g, lamp), frame)
                images.add(pg.image.tobytes(pixel_part(lamp, icon_state(g, lamp)), "RGBA"))
                self.app.advance(.121)
            self.assertEqual(len(images), 6)
            self.assertEqual(icon_state(g, lamp), (True,))
            g.c.reduced_motion = True
            g.toggle(change)
            g.toggle(change)
            self.assertEqual(icon_state(g, lamp), (True,))
            g.c.reduced_motion = False

    def test_fixture_flash_tracks_the_lamp_state_and_the_signpost_direction(self):
        g = self.g
        g.begin(37)
        self.player.place_wires(37)
        vote = next(m for m in g.level.modules if m.led)
        g.toggle("A")
        g.toggle("B")
        self.app.advance(.242)
        self.assertEqual(clock_frame(g, vote), 3)
        g.toggle("C")
        self.assertEqual(clock_frame(g, vote), 3)
        self.app.advance(.72)
        g.toggle("C")
        self.assertEqual(icon_state(g, vote), (True,))
        g.toggle("B")
        self.assertEqual(icon_state(g, vote), (False,))
        g.toggle("C")
        self.assertEqual(clock_frame(g, vote), 1)

        g.begin(14)
        self.player.place_wires(14)
        signpost = next(m for m in g.level.modules if m.led)
        g.toggle("A")
        g.toggle("B")
        self.app.advance(.76)
        self.assertEqual(icon_state(g, signpost), (True, 0, 0))
        g.toggle("C")
        self.assertEqual(icon_state(g, signpost), (True, 1, 1))

    def test_nano_signals_keep_live_digits_below_real_pads_and_clear_of_moving_bits(self):
        _, module, rect = self.mounted(16, "MCU • mask")
        g = self.g
        self.hover((22, 25))

        def painted(values):
            for delay in (.03, .48, .29, .43):
                self.frame(rect, delay)
                for pin, bit in zip("IJE", values, strict=True):
                    x, y = board.point(g.pins[pin])
                    tile = gate_display.nano_signal(pin, bit)
                    area = tile.get_rect(centerx=x, top=y + 16)
                    self.assertLess(area.width, 25)
                    self.assertGreaterEqual(area.height, 38)
                    self.assertTrue(rect.contains(area))
                    self.assertEqual(pg.image.tobytes(self.player.surface.subsurface(area), "RGB"),
                                     pg.image.tobytes(tile, "RGB"), (pin, bit, delay))

        g.toggle("A")
        painted((1, 0, 1))
        self.assertEqual(g.pin_readout("E"), "1 High")
        g.toggle("B")
        painted((1, 1, 0))
        self.assertEqual(g.pin_readout("E"), "0 Low")
        g.remove(next(w for w in g.wires if g.pins["J"] in w))
        self.assertEqual(gate_values(g, module)[0][-3:], (1, None, None))
        painted((1, None, None))
        self.assertEqual((g.pin_readout("J"), g.pin_readout("E")), ("? Open", "? Unknown"))

    def test_nano_tracks_program_power_and_reduced_motion(self):
        _, module, rect = self.mounted(38, "MCU • program")
        g = self.g
        self.hover((22, 25))
        for y, rule, expected in ((284, "E = I", 0), (465, "E = 1", 1), (375, "E = NOT I", 1)):
            self.player.click((1100, 376))
            self.player.click((371, y))
            with patch.object(gate_display, "center", wraps=gate_display.center) as draw:
                start = self.frame(rect, .14)
            self.assertTrue(any(call.args[1] == rule for call in draw.call_args_list))
            # Closing the program picker must not scatter its sparks over the input.
            x, y = board.point(g.pins["I"])
            tile = gate_display.nano_signal("I", 0)
            area = tile.get_rect(centerx=x, top=y + 16)
            self.assertEqual(pg.image.tobytes(self.player.surface.subsurface(area), "RGB"),
                             pg.image.tobytes(tile, "RGB"))
            self.assertEqual(gate_values(g, module)[0][-1], expected)
            self.assertNotEqual(start, self.frame(rect, .52))
        g.remove(next(w for w in g.wires if g.pins["G"] in w))
        self.assertEqual(gate_values(g, module), ((1, None, 0, None), (True, False)))
        with patch.object(gate_display, "center", wraps=gate_display.center) as draw:
            self.assertEqual(self.frame(rect, .21), self.frame(rect, .67))
        self.assertIn("Check G", [call.args[1] for call in draw.call_args_list])
        self.assertNotIn("G to −", [call.args[1] for call in draw.call_args_list])
        _, module, rect = self.mounted(16, "MCU • mask")
        g.c.reduced_motion = True
        g.toggle("A")
        before = self.frame(rect, .24)
        self.assertEqual(gate_values(g, module)[0][-3:], (1, 0, 1))
        self.assertEqual(before, self.frame(rect, .61))
        g.toggle("B")
        self.assertEqual(gate_values(g, module)[0][-3:], (1, 1, 0))
        self.assertNotEqual(before, self.frame(rect, .28))

    def test_pin_identity_precedes_the_rest_of_its_net(self):
        i, m, _ = self.mounted(8, "AND")
        g = self.g

        def status(pos):
            with patch.object(g.c, "text", wraps=g.c.text) as text:
                self.hover(pos)
            return " ".join(call.args[0] for call in text.call_args_list
                            if call.args[1] == 32 and 677 <= call.args[2] < 715)
        for pin, role in (("P1", "Logic input"), ("P", "Logic out"), ("P+", "5 V supply"), ("P-", "0 V return")):
            _, page, col, _ = g.pins[pin]
            for contact in (g.pins[pin], hole(page, col, 0)):
                self.assertIn(f"{pin}  {role}", status(board.point(contact)))
        self.assertIn(f"{m.power} to +", status(board.card(g, i).center))

    def test_sandbox_keeps_the_same_gate_in_view_while_pressing_buttons(self):
        s = self.player.open_sandbox()
        self.app = self.player.app
        s.replace_board("Two-button AND")
        i = next(i for i, m in enumerate(s.level.modules) if m.op == "AND")
        case = board.body(s, i)
        self.hover(case.center)
        self.frame(case, .4)
        self.assertEqual(s.inspected_gate, i)
        for j in (0, 1):
            self.player.click(sandbox_library.button_rect(j).center)
            self.frame(case, .6)
            self.assertEqual(s.inspected_gate, i)
        self.assertEqual(gate_values(s, s.level.modules[i])[0], (1, 1, 1))
        self.key(pg.K_2)
        self.assertEqual(gate_values(s, s.level.modules[i])[0], (1, 0, 0))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(gate_values(s, s.level.modules[i])[0], (1, 1, 1))
        self.hover(sandbox_library.card("red").center)
        self.assertIsNone(s.inspected_gate)

    def test_meter_faces_are_larger_and_show_the_live_reading(self):
        for level in (5, 22, 23, 24, 25):
            with self.subTest(level=level):
                _, m, case = self.mounted(level, "Meter")
                self.assertEqual(case.size, (98, 44))
                self.assertFalse(case.collidepoint(board.point(self.g.pins[m.pins[0]])))
                with patch.object(island_gauges, "center", wraps=island_gauges.center) as draw:
                    self.app.draw()
                value = island_gauges.measurement(self.g)[2]
                self.assertTrue(any(call.args[1] == value and case.collidepoint(call.args[2])
                                    and call.args[3] >= 18 for call in draw.call_args_list))

    def test_guides_leave_the_meter_and_nearby_labels_clear_even_when_zoomed(self):
        """Check the actual pointing layer over a faulty lab and two different chip layouts."""
        g = self.g
        layer = pg.Surface(self.player.surface.get_size(), pg.SRCALPHA)
        canvas = SimpleNamespace(screen=layer, reduced_motion=False)
        for level, pin, gesture in ((25, "4", None), (8, "P1", island_elephant.point_at),
                                    (50, "D0", six_seven.point_at)):
            g.begin(level)
            if level == 25:
                self.player.click((676, 34))
                self.player.click((862, 93))
                self.player.check_circuit()
                target = g.indication[0]
                self.assertIn("Pin 4", g.message)
            else:
                g.place_all()
                target = board.point(g.pins[pin])
            for zoom in (0, 3):
                g.view.reset()
                g.view.change(zoom, target)
                clearance = board.guide_clearance(g)
                location = g.view.screen(target)
                for age in (.32, .7, 5):
                    with self.subTest(level=level, zoom=zoom, age=age):
                        layer.fill((0, 0, 0, 0))
                        canvas.reduced_motion = age == .7
                        point_out(canvas, location, age, (-1, -1), gesture=gesture, clearance=clearance)
                        visible = layer.get_bounding_rect()
                        self.assertGreater(visible.width, 2 * clearance.radius)
                        self.assertTrue(board.BOARD.contains(visible))
                        r = clearance.radius // 2
                        center = pg.Rect(*location, 1, 1).inflate(r * 2, r * 2)
                        self.assertFalse(layer.subsurface(center).get_bounding_rect())
                        for area in clearance.occupied:
                            overlap = area.clip(visible)
                            if overlap and not area.collidepoint(location):
                                self.assertFalse(layer.subsurface(overlap).get_bounding_rect())

    def test_pointing_character_leaves_wires_and_probe_handles_visible(self):
        layer = pg.Surface(self.player.surface.get_size(), pg.SRCALPHA)
        canvas = SimpleNamespace(screen=layer, reduced_motion=False)
        s = self.player.open_sandbox()
        s.replace_board("NOT with enable")
        for pin in ("+", "-"):
            self.player.click(board.point(s.pins[pin]))
        self.player.meter_key(pg.K_m)
        self.assertEqual(s.tips, [])
        for pin in ("O1", "-"):
            self.player.click(board.point(s.pins[pin]))
        self.assertEqual(s.tips, [s.pins["O1"], s.pins["-"]])
        self.player.click(sandbox_library.RUN.center)
        self.assertTrue(s.wire_marker)
        self.assertEqual(s.tips, [s.pins["O1"], s.pins["-"]])
        for zoom in (0, 4):
            s.view.change(zoom, s.indication[0])
            clearance = board.guide_clearance(s)
            location = s.view.screen(s.indication[0])
            for age in (.3, .7):
                layer.fill((0, 0, 0, 0))
                canvas.reduced_motion = age == .7
                point_out(canvas, location, age, (-1, -1), clearance=clearance)
                self.assertGreater(layer.get_bounding_rect().w, 2 * clearance.radius)
                handles = [s.view.screen(base) for _, _, base in board.probe_badges(s) if base]
                self.assertTrue(handles)
                for p in handles:
                    self.assertFalse(layer.get_at(p).a)
                # The ring itself is supposed to cross the wire at the socket.
                pg.draw.circle(layer, (0, 0, 0, 0), location, clearance.radius + 10)
                wires = pg.Surface(layer.get_size(), pg.SRCALPHA)
                for path in board.paths(s).values():
                    pg.draw.lines(wires, "white", False, [s.view.screen(p) for p in path], round(7 * s.view.zoom))
                self.assertIsNone(pg.mask.from_surface(wires).overlap(pg.mask.from_surface(layer), (0, 0)))

    def test_legacy_cases_compact_without_moving_their_contacts(self):
        level = make_level(["and", "or"])
        slots = [(0, 7, 3), (0, 7, 5)]
        self.assertEqual(board.obstruction(level.modules[1], slots[1], level.modules, slots[:1]), 0)
        self.assertTrue(valid_slots(level, slots, 1))
        restored, pages = fit_saved_slots(level, slots, 1)
        self.assertEqual((list(map(bay, restored)), pages), (slots, 1))
        first, second = board.installed(board.page_parts(level.modules, restored, 0)).values()
        self.assertEqual((first[0].h, second[0].h), (28, 28))
        self.assertTrue(all(r.collidelist(second) < 0 for r in first))
