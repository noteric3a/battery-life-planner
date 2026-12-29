"""Follow one crowded-board jumper without changing the wire tools."""

from itertools import pairwise
from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, WHITE
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, normalized_wire, strip
from battery_quest.island import contact_bar, island_board as board
from battery_quest.island.island_art import DEEP
from battery_quest.island.island_editor import wire_preview
from battery_quest.workbench import board_workspace as ui
from tests.island.test_board_workspace import BoardWindowFixture, pg
from tests.island.test_island import build
from tests.island.test_lagoon_levels import ALTERNATES


class WireHoverFocus(BoardWindowFixture):
    def prepare_vote(self):
        self.begin(37)
        for wire in build(self.g.pins, ALTERNATES[37], alternate=True):
            for h in wire:
                self.use(board.point(h), delay=.05)
            self.assertIn(wire, self.g.wires)
        self.move((0, 0))
        self.frame(.75)
        self.assertFalse(self.g.circuit.error)

    def wire_points(self):
        """Find an actionable mid-stroke point on each jumper, away from the pads."""
        g = self.g
        found = {}
        for wire, path in board.paths(g).items():
            for a, b in pairwise(path):
                if pg.Vector2(a).distance_to(b) < 26:
                    continue
                for portion in (.5, .3, .7):
                    point = tuple(round(c + (d - c) * portion) for c, d in zip(a, b, strict=True))
                    if board.target_at(g, point) == (None, wire):
                        found[wire] = point
                        break
                if wire in found:
                    break
        return found

    def strokes(self):
        g = self.g
        with patch.object(pg.draw, "lines", wraps=pg.draw.lines) as draw, \
                patch.object(pg.draw, "circle", wraps=pg.draw.circle) as circles:
            self.frame(.08)
        paths = {wire: tuple(path) for wire, path in board.paths(g).items()}
        styles = {wire: [(pg.Color(call.args[1]), call.args[4])
                         for call in draw.call_args_list if len(call.args) >= 5 and tuple(call.args[3]) == path]
                  for wire, path in paths.items()}
        rings = {tuple(call.args[2]) for call in circles.call_args_list
                 if len(call.args) == 5 and call.args[3:] == (9, 2)}
        return styles, rings

    def test_hover_follows_the_same_wire_and_keeps_its_real_contacts(self):
        self.prepare_vote()
        g = self.g
        choices = self.wire_points()
        wire = next(w for w in choices if sum(g.circuit.net(v[0]) == g.circuit.net(w[0]) for v in g.wires) == 2)
        peer = next(w for w in g.wires if w != wire and g.circuit.net(w[0]) == g.circuit.net(wire[0]))
        other = next(w for w in g.wires if g.circuit.net(w[0]) != g.circuit.net(wire[0]))
        target = self.ui.project(choices[wire])
        original = g.snapshot(), g.past.copy()
        baseline_paths = board.wire_paths(g.level.modules, g.slots, g.page, g.wires)
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                self.move(target)
                styles, rings = self.strokes()
                self.assertEqual(board.target_at(g, g.pointer), (None, wire))
                self.assertEqual(styles[wire], [(pg.Color(DEEP), 13), (pg.Color(board.GOLD), 10),
                                                (pg.Color(board.wire_color(g, wire)), 5)])
                self.assertTrue({board.point(h) for h in wire} <= rings)
                self.assertIn((pg.Color(board.wire_color(g, peer)), 5), styles[peer])
                self.assertIn((pg.Color(board.wire_color(g, other)).lerp("#e9e6dc", .57), 3), styles[other])
                self.move((0, 0))
                neutral, _ = self.strokes()
                self.assertIn((pg.Color(board.wire_color(g, other)), 5), neutral[other])
        self.assertEqual((g.snapshot(), g.past), original)
        self.assertEqual(board.wire_paths(g.level.modules, g.slots, g.page, g.wires), baseline_paths)
        self.click(target)
        self.assertEqual(g.selected, wire)
        styles, _ = self.strokes()
        self.assertIn((pg.Color(board.GOLD), 11), styles[wire])
        self.assertNotIn((pg.Color(board.GOLD), 10), styles[wire])

    def test_follow_stays_out_of_loose_wire_and_check_tools(self):
        self.prepare_vote()
        g = self.g
        wire, point = next(iter(self.wire_points().items()))
        target = self.ui.project(point)
        original = g.snapshot(), g.past.copy()
        self.use(board.point(g.pins["+"]))
        self.move(target)
        styles, _ = self.strokes()
        self.assertEqual(g.start, g.pins["+"])
        self.assertNotIn((pg.Color(board.GOLD), 10), styles[wire])
        self.key(pg.K_ESCAPE)

        self.key(pg.K_2)
        self.click(ui.PRIMARY.center, delay=.02)
        self.assertEqual(g.mode, "flow")
        self.move(target)
        styles, _ = self.strokes()
        self.assertNotIn((pg.Color(board.GOLD), 10), styles[wire])
        self.click(ui.QUICK.center)
        self.assertEqual((g.mode, g.stage, g.snapshot(), g.past), ("play", 0, *original))

    def test_click_and_enter_show_their_own_wire_destinations(self):
        self.prepare_vote()
        g = self.g
        anchor, old, spare = hole(0, 5, 9), hole(0, 7, 0), hole(0, 27, 1)
        wire = normalized_wire(anchor, old)
        original, history = g.snapshot(), g.past.copy()
        for docked in (False, True):
            with self.subTest(docked=docked):
                self.app.settings["reduced_motion"] = docked
                if docked:
                    self.key(pg.K_F2)
                home = self.ui.project(board.point(old))
                click = self.ui.project(board.point(spare))
                self.click(self.ui.project(self.wire_points()[wire]))
                self.key(pg.K_RIGHT)
                self.assertEqual(g.c.keyboard_contact, old)
                body = self.ui.project(board.body(g, 0).center)
                for point in (home, body, (0, 0)):
                    self.move(point)
                    self.frame()
                    self.assertIsNone(g.c.wire_drop)

                self.move(click)
                with patch.object(contact_bar, "show", wraps=contact_bar.show) as labels, \
                        patch.object(contact_bar, "draw_contacts", wraps=contact_bar.draw_contacts) as marks:
                    self.frame()
                self.assertEqual(g.c.wire_drop[0], spare)
                self.assertEqual(marks.call_args.args[2][0][0].center, board.point(spare))
                self.assertIn("Click B28", labels.call_args.args[2])
                self.assertIn("Enter A8", labels.call_args.args[2])
                self.assertEqual((g.c.keyboard_contact, g.snapshot(), g.past), (old, original, history))
                self.key(pg.K_RIGHT)
                self.assertNotEqual(g.c.keyboard_contact, old)
                self.assertEqual(g.c.wire_drop[0], spare)
                self.key(pg.K_LEFT)
                self.assertEqual(g.c.keyboard_contact, old)
                if not docked:
                    self.key(pg.K_F10)
                    self.assertTrue(self.app.settings_open)
                    self.move(body)
                    self.key(pg.K_ESCAPE)
                    self.frame(.8)
                    self.assertIsNone(g.c.wire_drop)
                    self.assertEqual(g.c.keyboard_contact, old)
                    self.move(click)
                    self.frame()
                    self.assertEqual(g.c.wire_drop[0], spare)
                if docked:
                    self.use(contact_bar.KEYS[pg.K_RETURN].center)
                else:
                    self.key(pg.K_RETURN)
                self.assertIsNone(g.moving_wire)
                self.assertEqual((g.snapshot(), g.past), (original, history))

                self.click(self.ui.project(self.wire_points()[wire]))
                self.key(pg.K_RIGHT)
                self.move(click)
                self.frame()
                self.click(click)
                self.assertIn(normalized_wire(anchor, spare), g.wires)
                self.assertNotIn(wire, g.wires)
                self.assertIsNone(g.c.wire_drop)
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual((g.snapshot(), g.past), (original, history))

    def test_aim_can_select_one_existing_jumper_after_the_offer_is_drawn(self):
        self.prepare_vote()
        g = self.g
        end = hole(0, 7, 0)
        wire = normalized_wire(hole(0, 5, 9), end)
        self.assertIn(wire, g.wires)
        self.move(self.ui.project(board.point(end)))
        self.frame()
        original = g.snapshot(), g.past.copy(), g.future.copy()

        self.player.meter_key(pg.K_w)
        self.player.meter_key(pg.K_s)
        self.assertIsNone(g.selected)
        with patch.object(contact_bar, "show", wraps=contact_bar.show) as labels:
            self.frame()
        self.assertEqual(g.drawn_trace_wire, (end, wire))
        self.assertIn("Start wire", labels.call_args.args[2])
        self.assertIn("Select wire [S]", labels.call_args.kwargs["second_line"])
        self.key(pg.K_s, repeat=True)
        self.key(pg.K_s, mod=pg.KMOD_ALT)
        self.assertIsNone(g.selected)

        self.key(pg.K_s)
        self.assertEqual(g.selected, wire)
        self.assertIsNone(g.c.keyboard_contact)
        self.assertIsNone(g.start)
        self.key(pg.K_TAB)
        first = g.located_end
        self.assertIn(first, wire)
        self.key(pg.K_TAB)
        self.assertEqual(g.located_end, next(h for h in wire if h != first))
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.selected)
        self.assertEqual((g.snapshot(), g.past, g.future), original)

    def test_multiple_plugs_at_the_same_socket_keep_normal_aim_and_enter(self):
        self.prepare_vote()
        g = self.g
        end = hole(0, 7, 0)
        spare = hole(0, 27, 1)
        self.use(board.point(end))
        self.use(board.point(spare))
        self.assertIn(normalized_wire(end, spare), g.wires)
        original = g.snapshot(), g.past.copy()
        self.move(self.ui.project(board.point(end)))
        self.key(pg.K_w)
        self.assertEqual(g.c.keyboard_contact, end)
        self.assertIsNone(g.drawn_trace_wire)
        self.key(pg.K_s)
        self.assertIsNone(g.selected)
        self.key(pg.K_RETURN)
        self.assertEqual(g.start, end)
        self.key(pg.K_s)
        self.assertEqual(g.start, end)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.start)
        self.assertEqual((g.snapshot(), g.past), original)

    def test_click_preview_warns_when_that_drop_would_disconnect_a_pin(self):
        self.begin(8, wired=True)
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_2)
        self.assertTrue(g.is_lit("L"))
        a, p1 = (g.pins[pin] for pin in ("A", "P1"))
        wire = normalized_wire(a, p1)
        spare = hole(0, a[2], 0)
        original = g.snapshot()
        self.click(self.ui.project(self.wire_points()[wire]))
        self.key(pg.K_RIGHT)
        self.assertEqual((g.start, g.c.keyboard_contact), (a, p1))
        click = self.ui.project(board.point(spare))
        self.move(click)
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            self.frame()
        lines = [call.args[2] for call in labels.call_args_list]
        self.assertIn("Click A7   •   Would disconnect P1.", lines)
        self.assertIn("Enter D21 (keep wire)", lines)
        self.assertTrue(g.is_lit("L"))
        self.click(click)
        self.assertFalse(g.is_lit("L"))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.snapshot(), original)
        self.assertTrue(g.is_lit("L"))

        self.click(self.ui.project(self.wire_points()[wire]))
        self.key(pg.K_RIGHT)
        self.move(self.ui.project(board.point(a)))
        self.key(pg.K_w)
        self.assertEqual(g.c.keyboard_contact, a)
        self.move(click)
        with patch.object(contact_bar, "show", wraps=contact_bar.show) as labels:
            self.frame()
        self.assertEqual(labels.call_args.kwargs["second_line"], "Enter D7 (keep wire)")
        self.key(pg.K_RETURN)
        self.assertEqual(g.snapshot(), original)
        self.assertIsNone(g.moving_wire)

    def test_new_jumper_names_each_actions_actual_risk(self):
        self.begin(1, wired=True)
        g = self.g
        self.assertTrue(g.is_lit("A"))
        origin = hole(0, g.pins["R1"][2], 1)
        safe = hole(0, origin[2] + 1, 1)
        risky = hole(0, g.pins["R2"][2], 1)
        before = g.snapshot(), g.past.copy(), g.drafts.path.read_bytes()

        for guide in (False, True):
            if guide:
                self.key(pg.K_F2)
            for aim, click in ((safe, risky), (risky, safe)):
                for enter in (False, True):
                    with self.subTest(guide=guide, aim=aim, enter=enter):
                        self.use(board.point(origin))
                        self.move(self.ui.project(board.point(aim)))
                        self.key(pg.K_w)
                        click_position = self.ui.project(board.point(click))
                        self.move(click_position)
                        with patch.object(board_text, "show", wraps=board_text.show) as labels:
                            self.frame()
                        self.assertEqual((g.c.keyboard_contact, g.c.wire_drop[0]), (aim, click))
                        lines = {call.args[2]: call.args[3] for call in labels.call_args_list if len(call.args) > 3}
                        for name, target in (("Click", click), ("Enter", aim)):
                            label = f"{name} {contact_bar.drop_address(target)}"
                            if target == risky:
                                self.assertEqual(lines[f"{label}   •   LED without a resistor."], GOLD)
                            else:
                                self.assertEqual(lines[label], WHITE)
                        self.assertEqual((g.snapshot(), g.past, g.drafts.path.read_bytes()), before)
                        if enter:
                            self.key(pg.K_RETURN)
                        else:
                            self.click(click_position)
                        landed = aim if enter else click
                        self.assertIn(normalized_wire(origin, landed), g.wires)
                        self.assertEqual(g.is_lit("A"), landed == safe)
                        self.key(pg.K_z, mod=pg.KMOD_CTRL)
                        self.assertEqual((g.snapshot(), g.past), before[:2])

    def test_new_jumper_at_origin_labels_enter_as_cancel(self):
        self.begin(1, wired=True)
        g = self.g
        origin = hole(0, g.pins["R1"][2], 1)
        risky = hole(0, g.pins["R2"][2], 1)
        before = g.snapshot(), g.past.copy()
        self.move(self.ui.project(board.point(origin)))
        self.key(pg.K_w)
        self.key(pg.K_RETURN)
        self.assertEqual((g.start, g.c.keyboard_contact), (origin, origin))
        self.assertIsNone(g.c.wire_drop)
        self.move(self.ui.project(board.point(risky)))
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            self.frame()
        lines = [call.args[2] for call in labels.call_args_list]
        self.assertIn(f"Click {contact_bar.drop_address(risky)}   •   LED without a resistor.", lines)
        self.assertIn("Enter cancels", lines)
        self.key(pg.K_RETURN)
        self.assertIsNone(g.start)
        self.assertEqual((g.snapshot(), g.past), before)

        r1, k = g.pins["R1"], g.pins["K"]
        self.use(board.point(r1))
        self.move(self.ui.project(board.point(risky)))
        self.key(pg.K_w)
        self.move(self.ui.project(board.point(k)))
        self.frame()
        self.assertEqual(g.c.keyboard_contact, risky)
        self.assertIsNone(g.c.wire_drop)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.past), before)

    def test_tutorial_origin_preserves_find_and_shows_actual_click(self):
        self.player.click_stop(0)
        self.frame()
        self.key(pg.K_ESCAPE, .8)
        g = self.g
        red = g.pins["+"]
        r1 = g.pins["R1"]
        spare = hole(0, r1[2], 1)
        ground = hole(0, 10, TOP_MINUS)
        before = g.snapshot(), g.past.copy()

        for target in (ground, r1, spare):
            with self.subTest(target=target):
                self.move(self.ui.project(board.point(red)))
                self.key(pg.K_w)
                self.key(pg.K_RETURN)
                self.assertEqual((g.start, g.c.keyboard_contact), (red, red))
                physical = self.ui.project(board.point(target))
                self.move(physical)
                with patch.object(board_text, "show", wraps=board_text.show) as labels:
                    self.frame()
                lines = [call.args[2] for call in labels.call_args_list]
                self.assertIn(pg.K_j, g.c.contact_buttons)
                click = f"Click {contact_bar.drop_address(target)}"
                if target == ground:
                    self.assertIn(f"{click}   •   Short circuit!", lines)
                    self.assertIn("Enter cancels", lines)
                else:
                    self.assertIn(f"{click}   •   Enter cancels", lines)
                self.assertFalse(any("need to stay separate" in line for line in lines))
                self.click(physical)
                self.assertIn(normalized_wire(red, target), g.wires)
                self.assertEqual(bool(g.circuit.short), target == ground)
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual((g.snapshot(), g.past), before)

        self.move(self.ui.project(board.point(red)))
        self.key(pg.K_w)
        self.key(pg.K_RETURN)
        self.key(pg.K_j)
        self.assertEqual(g.c.keyboard_contact, r1)
        self.key(pg.K_RETURN)
        self.assertIn(normalized_wire(red, r1), g.wires)

    def test_split_button_power_warning_keeps_the_short_in_both_action_rows(self):
        for level, tied in ((26, "PWR"), (7, "+")):
            with self.subTest(level=level):
                self.begin(level)
                g = self.g
                power = g.pins["PWR"]
                signal = g.pins["A"]
                red = hole(0, 10, TOP_PLUS)
                spare = hole(0, 20, 8)
                self.assertEqual(wire_preview(g.circuit, power, signal, compact=True),
                                 "Keep A separate from PWR.")
                self.use(board.point(signal))
                self.use(board.point(g.pins[tied]))
                self.assertFalse(g.circuit.short)
                before = g.snapshot(), g.past.copy()
                self.assertIn("causes a short", wire_preview(g.circuit, power, red))
                for aim, click in ((red, spare), (spare, red)):
                    self.use(board.point(power))
                    self.move(self.ui.project(board.point(aim)))
                    self.key(pg.K_w)
                    physical = self.ui.project(board.point(click))
                    self.move(physical)
                    with patch.object(board_text, "show", wraps=board_text.show) as labels:
                        self.frame()
                    lines = [call.args[2] for call in labels.call_args_list]
                    action = "Enter" if aim == red else "Click"
                    other = "Click" if aim == red else "Enter"
                    self.assertIn(f"{action} Top + 11   •   Powering PWR would short A.", lines)
                    self.assertIn(f"{other} {contact_bar.drop_address(spare)}", lines)
                    if aim == red:
                        self.key(pg.K_RETURN)
                    else:
                        self.click(physical)
                    self.assertTrue(g.circuit.short)
                    self.key(pg.K_z, mod=pg.KMOD_CTRL)
                    self.assertEqual((g.snapshot(), g.past), before)

    def test_split_safe_passage_keeps_both_resistance_readings(self):
        self.begin(2)
        g = self.g
        for pin in ("+", "R1", "R2", "A", "K"):
            self.use(board.point(g.pins[pin]))
        ground = hole(0, 10, TOP_MINUS)
        self.move(self.ui.project(board.point(ground)))
        self.key(pg.K_w)
        self.move(self.ui.project(board.point(hole(0, 20, 8))))
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            self.frame()
        lines = [call.args[2] for call in labels.call_args_list]
        self.assertIn("Enter Top − 11   •   100 Ω • Goal 320 Ω.", lines)
        self.key(pg.K_RETURN)
        self.assertTrue(g.is_lit("A"))

    def test_split_amp_supply_names_actual_and_required_voltage(self):
        self.begin(25)
        g = self.g
        wrong = g.pins["4"], g.pins["-"]
        self.assertEqual(wire_preview(g.circuit, *wrong), "Pin 4 would be at ground (0 V). It needs −5 V from Z.")
        for ends in (wrong, wrong[::-1]):
            self.assertEqual(wire_preview(g.circuit, *ends, compact=True), "Pin 4 gets 0 V, needs −5 V from Z.")
        self.assertIsNone(wire_preview(g.circuit, g.pins["4"], g.pins["Z"], compact=True))

    def test_probe_view_keeps_its_own_cues_on_a_busy_lab_board(self):
        self.begin(5, wired=True)
        g = self.g
        used = {strip(h) for h in g.pins.values()}
        spare = [hole(0, col, 9) for col in range(30) if strip(hole(0, col, 9)) not in used]
        for a, b in zip(spare[:18:2], spare[1:18:2], strict=True):
            self.use(board.point(a), delay=.04)
            self.use(board.point(b), delay=.04)
            self.assertIn(normalized_wire(a, b), g.wires)
        self.assertGreaterEqual(len(g.wires), 12)
        wire, point = next(iter(self.wire_points().items()))
        target = self.ui.project(point)
        self.move(target)
        styles, _ = self.strokes()
        self.assertIn((pg.Color(board.GOLD), 10), styles[wire])
        self.key(pg.K_m)
        self.move(target)
        styles, _ = self.strokes()
        self.assertIsNotNone(g.tips)
        self.assertNotIn((pg.Color(board.GOLD), 10), styles[wire])
