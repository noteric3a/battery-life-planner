"""Interact with the actual window, including the space outside the original board."""

import unittest
from unittest.mock import patch

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import GOLD, MINT
from battery_quest.common.wiring import LOWER_MINUS, LOWER_PLUS, TOP_MINUS, TOP_PLUS, hole, normalized_wire, strip
from battery_quest.island import board_pages, radio_scanner, switch_control, wire_controls
from battery_quest.island import island_board as board
from battery_quest.island.island_drafts import Drafts, wiring_preview
from battery_quest.island.island_art import SUN
from battery_quest.island.island_branches import EXPLORE, GAP_BUTTONS
from battery_quest.island.island_editor import (
    CLEAR_WIRES, FIND_END, MOVE_MARKED, MOVE_TIP, WIRE_ENDS, jumper_advice, wire_preview,
)
from battery_quest.island.island_entry import ENTER
from battery_quest.island.island_gauges import measurement
from battery_quest.island.island_hint import EXPLAIN, HELP_BUTTON
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_meter import readout
from battery_quest.island.island_monitor import FLIGHT
from battery_quest.island.island_parts import icon_state
from battery_quest.island.island_table import table_layout
from battery_quest.sandbox import sandbox
from battery_quest.sandbox.sandbox import EXAMPLES
from battery_quest.sandbox.sandbox_library import button_rect, card
from battery_quest.workbench import board_workspace as ui
from tests.island import test_campaign as play
from tests.island.test_island import BUILDS, build

pg = play.pg


class BoardWindowFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.g = self.player.g
        self.app = self.player.app
        self.app.attach_window()
        self.ui = self.app.workspace

    def frame(self, delay=.35):
        self.app.advance(delay)
        self.app.draw()

    def key(self, key, delay=.35, **kwargs):
        self.player.meter_key(key, **kwargs)
        self.frame(delay)

    def click(self, pos, delay=.32, button=1):
        self.player.click(pos, button)
        self.frame(delay)

    def use(self, target, **kwargs):
        pos = self.ui.project(target)
        self.assertIsNotNone(pos, target)
        self.click(pos, **kwargs)

    def move(self, pos, buttons=(0, 0, 0)):
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, buttons=buttons, rel=(0, 0)))

    def press(self, pos, button=1):
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=pos, button=button))

    def release(self, pos, button=1):
        self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=pos, button=button))

    def begin(self, number, wired=False):
        g = self.g
        g.begin(number)
        self.frame()
        self.assertIs(self.ui.active, g)
        self.assertFalse(self.ui.panels)
        if number and g.installing:
            self.click(ui.QUICK.center)
            self.assertFalse(g.installing)
        if wired:
            for wire in build(g.pins, BUILDS[number]):
                if wire not in g.wires:
                    for h in wire:
                        self.use(board.point(h))
                    self.assertIn(wire, g.wires)
            self.assertFalse(g.circuit.error)


class BoardWindowChecks(BoardWindowFixture):
    def test_place_all_leads_before_check_and_yields_after_placement(self):
        g = self.g
        g.begin(1)
        self.frame()
        self.assertTrue(g.installing)

        def actions():
            with patch.object(self.ui, "button", wraps=self.ui.button) as button:
                self.frame(.05)
            return {
                call.args[2]: call.kwargs.get("accent", False)
                for call in button.call_args_list
                if call.args[1] in (ui.PRIMARY, ui.QUICK)
            }

        self.assertEqual(actions(), {"Check circuit": False, "Place all": True})
        self.key(pg.K_F3)
        self.key(pg.K_RETURN)
        self.assertIsNotNone(g.moving)
        self.assertEqual(actions(), {"Check circuit": False, "Place all": False})
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.moving)
        self.assertEqual(actions(), {"Check circuit": False, "Place all": True})
        self.click(ui.QUICK.center)
        self.assertFalse(g.installing)
        self.assertTrue(actions()["Check circuit"])
        self.use(board.point(g.pins["A"]))
        self.assertTrue(g.check_paused)

    def test_campaign_check_keeps_a_new_or_moving_wire_in_hand(self):
        self.begin(1, wired=True)
        g = self.g
        wire = next(iter(g.wires))
        for moving, panels in ((False, False), (True, True)):
            with self.subTest(moving=moving, panels=panels):
                if moving:
                    g.selected = wire
                    self.key(pg.K_F2)
                    self.use(WIRE_ENDS[0].center)
                    self.assertEqual(g.moving_wire, wire)
                else:
                    self.use(board.point(hole(0, 29, 0)))
                source = g.start
                self.assertIsNotNone(source)
                self.assertEqual(self.ui.panels, panels)
                unchanged = g.snapshot(), g.past.copy(), g.future.copy()
                for action in (lambda: self.use(ui.CHECK.center), lambda: self.key(pg.K_RETURN)):
                    action()
                    self.assertEqual((g.mode, g.start, g.moving_wire), ("play", source, wire if moving else None))
                    self.assertTrue(g.check_paused)
                    self.assertIn("paused", g.input_message)
                    self.assertEqual((g.snapshot(), g.past, g.future), unchanged)
                self.key(pg.K_ESCAPE)
                self.assertIsNone(g.start)
                self.assertIsNone(g.moving_wire)
                self.assertFalse(g.check_paused)
                self.assertEqual((g.snapshot(), g.past, g.future), unchanged)
        self.key(pg.K_RETURN, delay=.01)
        self.assertEqual(g.mode, "flow")

    def test_optical_parallel_check_links_to_the_visible_read_only_comparison(self):
        self.begin(2)
        g = self.g
        for jumper in build(g.pins, "+ R1 S1, A R2 S2, K -", alternate=True):
            for contact in jumper:
                self.use(board.point(contact))
        self.assertFalse(g.checked_optical_parallel)
        self.assertIn("Try a break", g.path_preview_label)
        self.key(pg.K_RETURN, .85)
        if g.mode == "flow":
            self.key(pg.K_SPACE, .85)
        self.frame()
        self.assertTrue(g.checked_optical_parallel)
        self.assertIn("Compare paths [B]", g.path_preview_label)
        self.assertIn("Compare paths [B]", g.indication[2])
        baseline = g.snapshot(), g.past.copy(), g.indication, g.hints, g.rating

        self.use(EXPLORE.center)
        self.assertEqual(g.mode, "paths")
        self.key(pg.K_2)
        self.assertEqual(g.preview.current.caption(2, g.preview.opened), "100 Ω")
        self.assertEqual(g.preview.goal.caption(2, g.preview.opened), "No path")
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.past, g.indication, g.hints, g.rating), baseline)

        self.key(pg.K_h, .8)
        self.assertIn("share both ends", g.hint_visit.lines[0])
        self.assertIn("Compare paths [B]", g.hint_visit.lines[-1])
        self.key(pg.K_ESCAPE, .8)
        self.key(pg.K_b)
        self.assertEqual(g.mode, "paths")
        self.assertFalse(g.preview.opened)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.past, g.indication, g.hints, g.rating), baseline)

    def test_optical_other_attempts_keep_their_existing_help(self):
        for plan, comparison in ((BUILDS[2], True), ("+ R1, R2 A, K -", False), ("+ A, K -", False)):
            with self.subTest(plan=plan):
                self.begin(2)
                g = self.g
                for jumper in build(g.pins, plan, alternate=True):
                    for contact in jumper:
                        self.use(board.point(contact))
                self.assertFalse(g.checked_optical_parallel)
                self.assertEqual(g.can_explore_paths, comparison)
                self.key(pg.K_RETURN, .85)
                if g.mode == "flow":
                    self.key(pg.K_SPACE, .85)
                self.frame()
                self.assertFalse(g.checked_optical_parallel)
                if comparison:
                    self.assertEqual((g.mode, g.rating), ("win", 3))
                else:
                    self.assertEqual(g.mode, "play")
                    self.assertIsNone(self.ui.project(EXPLORE.center))

    def test_fog_check_marks_the_bypassing_feed_without_marking_the_not_input(self):
        for reversed_resistor in (False, True):
            with self.subTest(reversed_resistor=reversed_resistor):
                self.begin(11)
                g = self.g
                self.app.settings["reduced_motion"] = g.c.reduced_motion = reversed_resistor
                plan = BUILDS[11]
                plan = (plan.replace("N L, K R1, R2 -", "P R2, R1 L, K -") if reversed_resistor
                        else plan.replace("N L", "P L"))
                for wire in build(g.pins, plan):
                    for end in wire:
                        self.use(board.point(end))
                feed = normalized_wire(g.pins["P"], g.pins["R2" if reversed_resistor else "L"])
                signal = normalized_wire(g.pins["P"], g.pins["N1"])
                self.key(pg.K_1)
                self.key(pg.K_RETURN, .05)
                self.key(pg.K_SPACE)
                before = g.snapshot(), g.bits.copy(), g.stage, g.hints
                self.assertEqual(g.checked_bypass_wire, feed)
                self.assertEqual(g.reviewed_hole, g.pins["N"])
                self.assertIsNone(g.wire_marker)
                self.assertIn("The dotted wire feeds the fog light.", g.indication[2])
                with patch.object(pg.draw, "lines", wraps=pg.draw.lines) as strokes:
                    self.frame()
                paths = board.paths(g)
                dotted = [call.args[3] for call in strokes.call_args_list if call.args[1] == "#77232a"]
                self.assertIn(paths[feed], dotted)
                self.assertNotIn(paths[signal], dotted)

                for end in feed:
                    self.use(board.point(end))
                self.assertEqual(g.selected, feed)
                self.key((pg.K_LEFT, pg.K_RIGHT)[feed.index(g.pins["P"])])
                self.assertEqual(g.moving_wire, feed)
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), before)

    def test_fog_check_does_not_mark_one_of_two_parallel_feeds(self):
        self.begin(11)
        g = self.g
        plan = BUILDS[11].replace("N L", "P L")
        parallel = build(g.pins, "P L", alternate=True, power_buttons=False, power_gates=False)
        for wire in (*build(g.pins, plan), *parallel):
            if wire in g.wires:
                continue
            for end in wire:
                self.use(board.point(end))
        self.key(pg.K_1)
        self.key(pg.K_RETURN, .05)
        self.key(pg.K_SPACE)
        self.assertEqual((g.circuit.unused_output, g.reviewed_hole), ("N", g.pins["N"]))
        self.assertIsNone(g.checked_bypass_wire)
        self.assertNotIn("dotted wire", g.indication[2])

    def test_fog_check_keeps_the_pin_cue_when_the_feed_goes_to_another_board(self):
        self.begin(11)
        g = self.g
        lamp = next(i for i, part in enumerate(g.level.modules) if "L" in part.pins)
        g.slots[lamp] = (1, 11, 3)
        g.pages = 2
        g.update()
        g.wires = dict.fromkeys(build(g.pins, BUILDS[11].replace("N L", "P L")), g.ink)
        g.update()
        self.frame()
        self.key(pg.K_1)
        self.key(pg.K_RETURN, .05)
        self.key(pg.K_SPACE)
        self.assertEqual((g.circuit.unused_output, g.reviewed_hole), ("N", g.pins["N"]))
        self.assertIsNone(g.checked_bypass_wire)
        self.assertNotIn("dotted wire", g.indication[2])

    def test_two_keys_check_marks_only_the_confirmed_lock_feed(self):
        cases = (
            ("A P2, B P1, P2 L, K R1, R2 -", "A", "P2", "P2", "L"),
            ("A P1, B P2, B R2, R1 L, K -", "B", "P2", "B", "R2"),
        )
        for plan, driver, gate_input, branch, load in cases:
            with self.subTest(plan=plan):
                self.begin(8)
                g = self.g
                self.app.settings["reduced_motion"] = g.c.reduced_motion = load == "R2"
                for wire in build(g.pins, plan):
                    for end in wire:
                        self.use(board.point(end))
                feed = normalized_wire(g.pins[branch], g.pins[load])
                signal = normalized_wire(g.pins[driver], g.pins[gate_input])
                self.key(pg.K_1 if driver == "A" else pg.K_2)
                self.key(pg.K_RETURN, .05)
                self.key(pg.K_SPACE)
                self.assertEqual(g.reviewed_hole, g.pins["P"])
                self.assertEqual(g.checked_bypass_wire, feed)
                self.assertIsNone(g.wire_marker)
                self.assertIn("The dotted wire feeds the lock.", g.indication[2])
                with patch.object(pg.draw, "lines", wraps=pg.draw.lines) as strokes:
                    self.frame()
                paths = board.paths(g)
                dotted = [call.args[3] for call in strokes.call_args_list if call.args[1] == "#77232a"]
                self.assertIn(paths[feed], dotted)
                self.assertNotIn(paths[signal], dotted)

                for end in feed:
                    self.use(board.point(end))
                self.assertEqual(g.selected, feed)
                self.key(pg.K_DELETE)
                self.assertIn(signal, g.wires)
                self.assertIsNone(g.checked_bypass_wire)
                for pin in ("P", load):
                    self.use(board.point(g.pins[pin]))
                self.assertFalse(g.circuit.error)
                self.assertEqual([row.actual for row in g.circuit.rows], ["0", "0", "0", "1"])

    def test_two_keys_check_keeps_the_pin_cue_for_ambiguous_feeds(self):
        self.begin(8)
        g = self.g
        plan = BUILDS[8].replace("P L", "A L")
        parallel = build(g.pins, "A L", alternate=True, power_buttons=False, power_gates=False)
        for wire in (*build(g.pins, plan), *parallel):
            if wire not in g.wires:
                for end in wire:
                    self.use(board.point(end))
        self.key(pg.K_1)
        self.key(pg.K_RETURN, .05)
        self.key(pg.K_SPACE)
        self.assertEqual(g.reviewed_hole, g.pins["P"])
        self.assertIsNone(g.checked_bypass_wire)
        self.assertNotIn("dotted wire", g.indication[2])

    def test_button_power_repair_keeps_the_feeder_in_either_wiring_order(self):
        for feed_first in (False, True):
            with self.subTest(feed_first=feed_first):
                self.app.settings["reduced_motion"] = not feed_first
                self.begin(7)
                g = self.g

                def captions():
                    with (patch.object(g.c, "text", wraps=g.c.text) as plain,
                          patch.object(board_text, "show", wraps=board_text.show) as fitted):
                        self.frame()
                    return {call.args[0] for call in plain.call_args_list} | {
                        call.args[2] for call in fitted.call_args_list
                    }

                signal, power, red = (g.pins[pin] for pin in ("A", "PWR", "+"))
                alternate = hole(power[1], power[2], 0) if feed_first else power
                bridge, feed = (signal, alternate), (red, power)
                order = (feed, bridge) if feed_first else (bridge, feed)
                for first, second in order:
                    self.use(board.point(first))
                    advice = wire_preview(g.wiring_circuit, g.start, second)
                    if (first, second) == feed:
                        if feed_first:
                            self.assertIsNone(advice)
                        else:
                            self.assertIn("Adding 5 V causes a short", advice)
                    elif feed_first:
                        self.assertIn("Output conflict", advice)
                    else:
                        self.assertIn("Keep it separate from PWR", advice)
                    self.use(board.point(second))

                self.assertTrue(g.circuit.short)
                self.assertIn("Short detected. Use Check circuit.", captions())
                before = g.snapshot()
                self.key(pg.K_RETURN)
                self.frame(12)
                self.assertEqual(g.wire_marker, normalized_wire(*bridge))
                shown = captions()
                self.assertIn("Short found. See the mark.", shown)
                self.assertNotIn("Short detected. Use Check circuit.", shown)
                if not feed_first:
                    self.use(board.point(hole(0, 27, 9)))
                    lamp = next(i for i, part in enumerate(g.level.modules) if part.led)
                    self.use(board.body(g, lamp).center)
                    self.assertTrue(g.start and g.alert and g.indication)
                    self.assertIn("Short detected. Use Check circuit.", captions())
                    self.assertNotIn("Short found. See the mark.", captions())
                    self.key(pg.K_ESCAPE)
                    self.assertEqual(g.snapshot(), before)
                    self.key(pg.K_RETURN)
                    self.frame(12)
                    self.assertEqual(g.wire_marker, normalized_wire(*bridge))
                    for saved_end in (signal, power):
                        g.drafts.boards[g.number]["checked_hole"] = list(saved_end)
                        g.drafts.flush()
                        g.drafts = Drafts(g.drafts.path)
                        self.assertIn(wiring_preview(g.number, g.drafts.boards[g.number])[0], bridge)
                        self.assertTrue(g.drafts.restore(g))
                        self.frame()
                        self.assertEqual(g.wire_marker, normalized_wire(*bridge))
                self.use(wire_controls.REMOVE_MARKED.center)
                self.assertFalse(g.circuit.short)
                self.assertNotIn("Short found. See the mark.", captions())
                self.assertEqual(set(g.wires), {normalized_wire(*feed)})
                self.assertEqual(g.circuit.nodes["PWR"], g.circuit.nodes["+"])
                self.assertEqual(g.live.levels["A"], 0)
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual(g.snapshot(), before)
                self.assertTrue(g.circuit.short)

    def test_safe_passage_previews_the_resistance_in_the_path_without_connecting_it(self):
        for resistor, ohms, guide in (("R", 100, False), ("S", 220, True)):
            with self.subTest(ohms=ohms, guide=guide):
                self.begin(2)
                g = self.g
                g.c.reduced_motion = guide
                if guide:
                    self.key(pg.K_F2)

                def footer():
                    with (
                        patch.object(g.c, "text", wraps=g.c.text) as text,
                        patch.object(board_text, "show", wraps=board_text.show) as scaled,
                        patch.object(board, "draw_loose_wire", wraps=board.draw_loose_wire) as route,
                    ):
                        self.frame()
                    labels = [call.args[0] for call in text.call_args_list if 675 <= call.args[2] < 715]
                    labels.extend(call.args[2] for call in scaled.call_args_list if 675 <= pg.Rect(call.args[1]).y < 715)
                    return " ".join(labels), route.call_args.args[2]

                first, second, ground = (g.pins[pin] for pin in (resistor + "1", resistor + "2", "-"))
                self.move(self.ui.project(board.point(first)))
                if guide:
                    self.key(pg.K_w)
                self.assertIn(f"{ohms} Ω resistor", footer()[0])
                if guide:
                    self.key(pg.K_ESCAPE)
                for pin in ("+", "A", "K", resistor + "1", resistor + "2"):
                    self.use(board.point(g.pins[pin]))

                before = g.snapshot(), g.past.copy(), self.ui.board_frame()
                self.move(self.ui.project(board.point(ground)))
                if guide:
                    self.key(pg.K_w)
                    self.assertEqual(g.c.keyboard_contact, ground)
                label, rejected = footer()
                self.assertIn(f"Would light with {ohms} Ω. Goal is 320 Ω.", label)
                self.assertFalse(rejected or g.circuit.lit)
                self.assertEqual(g.start, second)
                self.assertEqual((g.snapshot(), g.past, self.ui.board_frame()), before)
                if guide:
                    self.key(pg.K_RETURN)
                else:
                    self.use(board.point(ground))
                self.assertTrue(g.is_lit("A"))
                self.assertFalse(g.ready)

    def test_pier_wire_warning_marks_the_live_preview_and_leaves_the_choice_open(self):
        for guide in (False, True):
            with self.subTest(guide=guide):
                self.begin(1)
                g = self.g
                g.c.reduced_motion = guide
                if guide:
                    self.key(pg.K_F2)

                def preview(pin):
                    self.move(self.ui.project(board.point(g.pins[pin])))
                    with (
                        patch.object(g.c, "text", wraps=g.c.text) as text,
                        patch.object(board_text, "show", wraps=board_text.show) as scaled,
                        patch.object(board, "draw_loose_wire", wraps=board.draw_loose_wire) as route,
                    ):
                        self.frame()
                    captions = [call.args[0] for call in text.call_args_list]
                    captions.extend(call.args[2] for call in scaled.call_args_list)
                    return captions, route.call_args.args[2]

                self.use(board.point(g.pins["K"]))
                before = g.snapshot(), g.past.copy(), self.ui.board_frame()
                watch, marked = preview("+")
                self.assertIn("Keep these holes apart. Try another contact.", watch)
                self.assertTrue(marked)
                self.assertFalse(preview("-")[1])
                self.assertEqual((g.snapshot(), g.past, self.ui.board_frame()), before)

                # Commit the mistake, undo it, then check the other safety message.
                self.use(board.point(g.pins["+"]))
                self.assertIn(normalized_wire(g.pins["K"], g.pins["+"]), g.wires)
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertFalse(g.wires)
                for pin in ("+", "A", "K"):
                    self.use(board.point(g.pins[pin]))
                watch, marked = preview("-")
                self.assertIn("This would power the LED without a resistor.", " ".join(watch))
                self.assertTrue(marked)
                self.assertFalse(preview("R2")[1])

    def test_missing_part_cue_leaves_wide_rail_pixels_clear(self):
        g = self.g
        for level in (1, 9):
            g.begin(level)
            self.frame()
            g.c.reduced_motion = True
            frame = self.ui.board_frame()
            before = pg.image.tobytes(g.c.screen.subsurface(frame), "RGB")
            self.key(pg.K_RETURN)
            self.frame(10)
            self.assertTrue(g.installing and g.alert and g.indication)
            self.assertGreaterEqual(g.indication[0][0], board.BOARD.right)
            self.assertEqual(frame, self.ui.board_frame())
            self.assertEqual(pg.image.tobytes(g.c.screen.subsurface(frame), "RGB"), before)
            self.click(ui.PARTS.center)
            self.assertEqual(self.ui.drawer, "parts")

    def test_campaign_missing_link_keeps_wide_and_explain_until_the_repair(self):
        self.begin(1, wired=True)
        g = self.g
        wire = next(w for w in g.wires if g.pins["-"] in w)
        g.remove(wire)
        self.frame()
        pos = board.point(g.pins["K"])
        projected, frame = self.ui.project(pos), self.ui.board_frame()
        self.move(projected)
        self.key(pg.K_RETURN)
        with patch.object(g.c, "text", wraps=g.c.text) as text, patch.object(
            board_text, "show", wraps=board_text.show
        ) as show:
            self.frame(10)
        captions = [call.args[0] for call in text.call_args_list] + [call.args[2] for call in show.call_args_list]
        self.assertTrue(g.alert)
        self.assertFalse(g.wire_marker or self.ui.panels)
        self.assertEqual((self.ui.board_frame(), self.ui.project(pos)), (frame, projected))
        self.assertIn(g.indication[2], captions)
        target, snapshot = g.indication[0], g.snapshot()
        self.use(EXPLAIN.center)
        self.assertIsNotNone(g.hint_visit)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.hint_visit)
        self.assertEqual((g.indication[0], g.snapshot(), self.ui.board_frame()), (target, snapshot, frame))
        self.key(pg.K_F2)
        self.assertTrue(self.ui.panels)
        self.key(pg.K_F2)
        self.assertEqual(self.ui.board_frame(), frame)
        for h in reversed(wire):
            self.use(board.point(h))
        self.assertTrue(g.is_lit("A"))
        self.assertEqual(self.ui.board_frame(), frame)

    def test_wide_mounted_meter_separates_open_reading_from_the_repair(self):
        self.begin(24, wired=True)
        g = self.g
        wire = next(w for w in g.wires if g.pins["M"] in w)
        g.remove(wire)
        self.frame()
        frame = self.ui.board_frame()
        self.key(pg.K_RETURN)
        with patch.object(board_text, "show", wraps=board_text.show) as show:
            self.frame(10)
        self.assertFalse(self.ui.panels)
        self.assertEqual(self.ui.board_frame(), frame)
        self.assertTrue(g.alert and g.indication)
        readings = [call for call in show.call_args_list if "OPEN" in str(call.args[2])]
        self.assertTrue(any("M to ground" in call.args[2] and pg.Rect(call.args[1]).top == 4 for call in readings))
        self.assertFalse(any("Build two dividers" in call.args[2] for call in readings))
        self.use(EXPLAIN.center)
        self.assertIsNotNone(g.hint_visit)

    def test_half_tide_case_marks_the_wiring_reference_only(self):
        self.begin(5)
        g = self.g
        meter = next(i for i, module in enumerate(g.level.modules) if module.label == "Meter")
        case = board.body(g, meter)
        mark = case.right - 11, case.centery - 1
        pos = self.ui.project(mark)
        reference = self.app.canvas.screen.get_at(pos)
        self.assertGreater(reference.b, reference.r)

        self.click(pos)
        self.assertEqual(g.moving, meter)
        self.assertIsNone(g.start)
        self.key(pg.K_ESCAPE)
        self.assertEqual(board.body(g, meter), case)
        self.use(board.point(g.pins["M"]))
        self.assertEqual(g.start, g.pins["M"])
        self.use(board.point(g.pins["+"]))
        self.assertEqual(measurement(g)[1], 5)

        self.key(pg.K_m)
        face = self.app.canvas.screen.get_at(pos)
        self.assertGreater(face.r, face.b)
        for pin in ("-", "+"):
            self.use(board.point(g.pins[pin]))
        self.assertEqual(measurement(g)[1], -5)

    def test_explain_checked_memory_input_without_spending_or_changing_the_build(self):
        self.begin(40)
        g = self.g
        clock_wire = next(wire for wire in build(g.pins, BUILDS[40]) if g.pins["D0"] in wire)
        for wire in build(g.pins, BUILDS[40]):
            if wire != clock_wire:
                for h in wire:
                    self.use(board.point(h))
        self.key(pg.K_h)
        self.assertIsNone(g.hint_visit)
        self.key(pg.K_RETURN)
        self.key(pg.K_SPACE)
        self.assertEqual(g.checked_hole, g.pins["D0"])
        before = g.snapshot(), g.bits.copy(), g.stage, g.past.copy(), g.future.copy(), g.hints, g.rating
        for steady in (False, True):
            with self.subTest(steady=steady):
                g.c.reduced_motion = steady
                self.frame()
                self.player.meter_key(pg.K_h)
                visit = g.hint_visit
                self.assertEqual(visit.target, g.pins["D0"])
                self.assertIn("memory input", visit.lines[0])
                self.player.meter_key(pg.K_RETURN)
                self.player.meter_key(pg.K_KP_ENTER)
                self.assertEqual(visit.page, 0)
                self.frame(30)
                self.assertEqual(visit.painted_page, 0)
                self.assertTrue(visit.focus[1].bounds.collidepoint(visit.focus[0]))
                self.player.meter_key(pg.K_SPACE)
                self.player.meter_key(pg.K_KP_ENTER)
                self.frame(.2)
                self.assertEqual(visit.page, 1)
                self.click(visit.controls[1].center)
                self.assertEqual(visit.page, 0)
                self.key(pg.K_RIGHT)
                self.key(pg.K_RIGHT)
                self.assertEqual(visit.page, 2)
                self.press(visit.controls[2].center)
                self.release(visit.controls[2].center)
                self.player.meter_key(pg.K_KP_ENTER)
                self.player.meter_key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual(g.mode, "play")
                self.frame(.7)
                self.assertIsNone(g.hint_visit)
                self.assertEqual((g.snapshot(), g.bits, g.stage, g.past, g.future, g.hints, g.rating), before)
        if not self.ui.panels:
            self.key(pg.K_F2)
        self.use(HELP_BUTTON.center)
        self.assertEqual(g.hints, 1)
        self.assertIsNone(g.hint_visit.target)

    def test_explain_failed_logic_row_keeps_real_repair_and_reports_the_observation(self):
        self.begin(30)
        g = self.g
        for wire in build(g.pins, "A O1, B O2, O P1, B P2, P L, K R1, R2 -"):
            for h in wire:
                self.use(board.point(h))
        self.key(pg.K_3)
        self.key(pg.K_RETURN)
        self.key(pg.K_SPACE)
        case = g.marked_case
        self.assertEqual(case.inputs, "001")
        self.assertIsNotNone(case.input_move)
        before = g.wires.copy(), g.past.copy(), g.hints
        self.assertIsNotNone(self.ui.project(EXPLAIN.center))
        self.key(pg.K_F5)
        self.key(pg.K_h)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.ui.drawer, "tools")
        self.key(pg.K_ESCAPE, delay=.02)
        self.assertIsNone(self.ui.project(EXPLAIN.center))
        self.click(ui.QUICK_EXPLAIN.center, delay=.02)
        self.assertIsNone(g.hint_visit)
        self.frame(.35)
        self.assertIsNotNone(self.ui.project(EXPLAIN.center))
        self.click(ui.TASKS.center)
        self.use(EXPLAIN.center, delay=.71)
        visit = g.hint_visit
        self.assertEqual(visit.target, g.pins[case.pin])
        self.assertEqual(visit.lines[0], case.result)
        self.assertNotIn(case.advice, visit.lines)
        # Only the upper edge of the frozen board may replace the hidden repair prompt.
        chrome = pg.Rect(128, 4, 650, 60)
        expected = pg.Surface(chrome.size)
        expected.fill(g.c.screen.get_at(chrome.topleft))
        edge = chrome.clip(visit.pointing_area.bounds)
        source = edge.move(0, ui.LARGE.y - visit.pointing_area.bounds.y)
        expected.blit(visit.board, edge.move(-chrome.x, -chrome.y), source)
        expected.blit(visit.shade, edge.move(-chrome.x, -chrome.y), edge)
        self.assertEqual(pg.image.tobytes(expected, "RGB"), pg.image.tobytes(g.c.screen.subsurface(chrome), "RGB"))
        self.key(pg.K_ESCAPE, delay=.62)
        self.assertIs(g.marked_case, case)
        self.assertEqual((g.wires, g.past, g.hints), before)

    def test_quiet_water_guide_sidebar_explains_the_marked_fault_without_spending_a_star(self):
        self.begin(30)
        g = self.g
        for wire in build(g.pins, BUILDS[30].replace("P L", "C L"), alternate=True):
            for h in wire:
                self.use(board.point(h))
        self.key(pg.K_1)
        self.key(pg.K_3)
        self.key(pg.K_RETURN)
        self.key(pg.K_SPACE)
        self.assertEqual((g.live.inputs, g.live.actual), ("101", "1"))
        self.assertEqual(g.circuit.unused_output, "P")
        self.key(pg.K_F2)
        self.assertTrue(self.ui.panels)
        before = g.snapshot(), g.stage, g.hints, g.rating
        self.use(HELP_BUTTON.center)
        visit = g.hint_visit
        self.assertEqual(visit.target, g.reviewed_hole)
        self.assertEqual((g.snapshot(), g.stage, g.hints, g.rating), before)
        self.key(pg.K_ESCAPE, delay=.7)
        self.key(pg.K_h)
        self.assertEqual(g.hint_visit.target, visit.target)
        self.key(pg.K_ESCAPE, delay=.7)
        self.key(pg.K_F4)
        self.use(HELP_BUTTON.center, delay=.8)
        self.assertIsNone(g.hint_visit.target)
        self.assertEqual(g.hint_visit.title, "Hint 1")
        self.assertEqual(g.hints, before[2] + 1)

    def test_skipping_the_story_still_requires_a_real_first_jumper_before_check(self):
        g = self.g
        self.player.click_stop(0)
        self.frame()
        self.assertEqual(g.mode, "story")
        self.key(pg.K_ESCAPE, .8)
        self.assertFalse(g.installing or g.wires or g.past)
        self.assertTrue(g.dock.needs_first_wire and g.check_paused)
        self.assertIsNone(g.check_shortcut)
        self.assertIn("Start at either end", g.dock.next_step().tip)
        with patch.object(g, "start_flow", wraps=g.start_flow) as run:
            self.key(pg.K_RETURN)
            self.click(ui.PRIMARY.center)
            self.assertEqual(g.indication[0], board.point(g.pins["+"]))
            self.key(pg.K_F4)
            self.assertEqual(self.ui.drawer, "tasks")
            self.key(pg.K_RETURN)
            if self.ui.drawer:
                self.key(pg.K_ESCAPE)
            self.use(board.point(g.pins["A"]))
            self.key(pg.K_RETURN)
            self.click(ui.PRIMARY.center)
            run.assert_not_called()
            self.assertEqual(g.start, g.pins["A"])
            self.assertIn("Esc lets go", g.dock.next_step().tip)
            self.assertFalse(g.wires or g.past or g.unlocked(1))
            self.assertTrue(g.dock.needs_first_wire)

            # Lamp first, with the supply attached at the second click.
            self.use(board.point(g.pins["+"]))
            self.assertEqual(set(g.wires), {normalized_wire(g.pins["A"], g.pins["+"])})
            self.assertFalse(g.dock.needs_first_wire or g.unlocked(1))
            self.assertEqual(g.check_shortcut, "Enter")
            self.key(pg.K_RETURN)
            run.assert_called_once()

        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(g.dock.needs_first_wire)
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertFalse(g.dock.needs_first_wire)
        first = g.snapshot()
        self.use(board.point(g.pins["K"]))
        g = self.g = self.player.reopen_island()
        self.app = self.player.app
        self.app.attach_window()
        self.ui = self.app.workspace
        self.frame()
        self.player.click_stop(0)
        self.frame()
        self.assertEqual(g.snapshot(), first)
        self.assertFalse(g.start or g.dock.needs_first_wire or g.check_paused)
        for pin in ("K", "R2", "R1", "-"):
            self.use(board.point(g.pins[pin]))
        self.assertTrue(g.ready and g.is_lit("A"))
        self.assertFalse(g.unlocked(1))
        self.key(pg.K_RETURN)
        self.frame(10)
        self.player.finish_spare_lantern()
        self.assertEqual((g.mode, g.best), ("win", {0: 0}))
        self.click((750, 615), .8)
        self.player.skip_intro()
        self.frame()
        self.assertEqual((g.number, g.dock), (1, None))
        self.click(ui.QUICK.center)
        self.assertFalse(g.installing or g.wires or g.check_paused)
        with patch.object(g, "start_flow", wraps=g.start_flow) as run:
            self.key(pg.K_RETURN)
            run.assert_called_once()

    def test_first_jumper_names_an_unpowered_rail_and_marks_the_actual_wire(self):
        self.player.click_stop(0)
        self.frame()
        self.key(pg.K_ESCAPE, .8)
        g = self.g
        free = hole(0, 1, LOWER_PLUS)
        _, page, col, row = g.pins["R1"]
        same_strip = hole(page, col, row - 1)

        self.use(board.point(free))
        self.assertEqual(g.start, free)
        self.assertIn("no supply", g.dock.next_step().action)
        self.use(board.point(same_strip))
        attempt = g.snapshot()
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertEqual(g.snapshot(), attempt)
        self.assertIn("no supply", g.message)
        self.assertEqual(g.wire_marker, normalized_wire(free, same_strip))
        self.key(pg.K_DELETE)
        self.assertTrue(g.dock.needs_first_wire)
        self.assertFalse(g.wires)

        powered = hole(0, 2, LOWER_PLUS)
        for contact in (g.pins["+"], free, powered):
            self.use(board.point(contact))
        self.assertEqual(g.start, powered)
        self.assertEqual(g.circuit.rail_label(powered), "5 V")
        self.assertNotIn("no supply", g.dock.next_step().action)
        self.use(board.point(same_strip))
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertNotIn("no supply", g.message)
        self.assertFalse(g.wire_marker)

    def test_first_jumper_counts_distinct_strips_even_when_the_first_wire_is_a_short(self):
        self.player.click_stop(0)
        self.frame()
        self.key(pg.K_ESCAPE, .8)
        self.key(pg.K_F2)
        g = self.g
        for h in (hole(0, 16, 7), hole(0, 16, 8)):
            self.use(board.point(h))
        self.assertEqual(len(g.wires), 1)
        self.assertTrue(g.dock.needs_first_wire)
        with patch.object(g, "start_flow", wraps=g.start_flow) as run:
            self.click(ui.CHECK.center)
            run.assert_not_called()
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        for pin in ("-", "+"):
            self.use(board.point(g.pins[pin]))
        self.assertFalse(g.dock.needs_first_wire)
        self.click(ui.CHECK.center)
        self.frame(10)
        self.assertTrue(g.circuit.short and g.wire_marker)
        self.assertFalse(g.unlocked(1))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(g.dock.needs_first_wire)

    def test_dock_check_marks_the_remaining_bypass_after_a_rail_short(self):
        self.player.click_stop(0)
        self.frame()
        self.key(pg.K_ESCAPE, .8)
        g = self.g
        for pin in ("+", "A", "K", "-", "+", "-"):
            self.use(board.point(g.pins[pin]))

        self.click(ui.PRIMARY.center)
        self.frame(10)
        self.assertTrue(g.circuit.short)
        self.key(pg.K_DELETE)
        self.assertFalse(g.circuit.short)
        self.assertEqual(g.circuit.bare_leds, {"A"})

        self.click(ui.PRIMARY.center)
        self.frame(10)
        bypass = normalized_wire(g.pins["K"], g.pins["-"])
        self.assertEqual(g.wire_marker, bypass)
        self.assertIn("Remove", g.dock.next_step().action)
        self.use(wire_controls.REMOVE_MARKED.center)
        self.assertFalse(g.circuit.bare_leds)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertIn(bypass, g.wires)
        self.assertEqual(g.circuit.bare_leds, {"A"})
        self.key(pg.K_y, mod=pg.KMOD_CTRL)

        for pin in ("K", "R2", "R1", "-"):
            self.use(board.point(g.pins[pin]))
        self.key(pg.K_RETURN)
        self.frame(10)
        self.player.finish_spare_lantern()
        self.assertEqual((g.mode, g.best), ("win", {0: 0}))

    def test_dock_check_finds_a_shunt_at_spare_holes_across_the_resistor(self):
        self.player.click_stop(0)
        self.frame()
        self.key(pg.K_ESCAPE, .8)
        g = self.g
        a, b = (hole(0, g.pins[pin][2], 1) for pin in ("R1", "R2"))
        self.use(board.point(a))
        self.use(board.point(b))
        for pin in ("+", "R1", "R2", "A", "K", "-"):
            self.use(board.point(g.pins[pin]))
        original = tuple(g.wires)
        self.assertEqual(g.circuit.bare_leds, {"A"})

        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertEqual(g.wire_marker, normalized_wire(a, b))
        self.assertIn("Remove", g.dock.next_step().action)
        self.key(pg.K_DELETE)
        self.assertTupleEqual(tuple(g.wires), original[1:])
        self.assertTrue(g.ready and g.is_lit("A"))

    def test_dock_abort_keeps_the_confirmation_visible_over_a_part_or_contact(self):
        g = self.g
        self.begin(0)
        for spot in (2, 8):
            self.click(ui.QUICK.center)
            self.use(board.block(spot).center)
        for pin in ("+", "R1"):
            self.use(board.point(g.pins[pin]))
        before = g.snapshot(), g.past.copy(), g.future.copy(), g.hints
        for panels in (False, True):
            if panels:
                self.key(pg.K_F2)
            for missed in (False, True):
                for mouse in (False, True):
                    with self.subTest(panels=panels, missed=missed, mouse=mouse):
                        self.use(board.point(g.pins["R2"]))
                        target = board.body(g, 1).center if missed else board.point(g.pins["A"])
                        point = self.ui.project(target)
                        if missed:
                            self.click(point)
                            self.assertIn("part body", g.message)
                        else:
                            self.move(point)
                            self.frame(.08)
                        self.assertEqual(g.start, g.pins["R2"])
                        if mouse:
                            self.click(point, delay=.04, button=3)
                        else:
                            self.key(pg.K_ESCAPE, delay=.04)
                        with patch.object(g.c, "text", wraps=g.c.text) as labels:
                            self.frame(0)
                        self.assertTrue(any("Wire canceled. Your parts and wires are unchanged." in str(call.args[0])
                                            for call in labels.call_args_list))
                        self.assertIsNone(g.start)
                        self.assertFalse(g.alert or g.indication)
                        self.assertEqual((g.snapshot(), g.past, g.future, g.hints), before)
                        self.assertEqual(g.dock.next_step().link, ("R2", "A"))
        for pin in ("R2", "A", "K", "-"):
            self.use(board.point(g.pins[pin]))
            self.assertIsNone(g.input_message)
        self.assertTrue(g.ready and g.is_lit("A"))
        self.assertEqual(len(g.wires), 3)

    def test_testbench_row_stays_open_and_check_waits_for_the_drawn_board(self):
        self.begin(8, wired=True)
        g = self.g
        self.key(pg.K_F2)
        self.use((1100, 604))
        self.assertEqual((g.mode, g.drawn_mode), ("table", "table"))
        for _ in range(3):
            self.key(pg.K_DOWN)
        self.player.meter_key(pg.K_RETURN)
        self.assertEqual((g.mode, g.drawn_mode, g.live.inputs), ("table", "table", "11"))
        self.player.meter_key(pg.K_KP_ENTER)
        self.assertEqual((g.mode, g.stage), ("table", 0))
        self.player.meter_key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.drawn_mode, g.live.inputs), ("play", "table", "11"))
        self.player.meter_key(pg.K_KP_ENTER)
        self.assertEqual((g.mode, g.stage), ("play", 0))
        self.frame(.03)
        self.key(pg.K_KP_ENTER, .03)
        self.assertEqual(g.mode, "flow")
        self.frame(8)
        self.assertEqual((g.mode, g.stage), ("play", 1))

    def test_live_table_cannot_tick_while_a_jumper_is_held(self):
        self.begin(41, wired=True)
        g = self.g
        self.key(pg.K_F2)
        reference = (1094, 604)
        top, _, _ = table_layout(len(g.circuit.rows))
        clock = (671, top + 35)
        self.use(reference)
        idle_tick, = [action for rect, action in g.c.targets if rect.collidepoint(clock)]
        self.click(clock)
        self.assertEqual((g.stage, g.bits["Q0"]), (1, 1))
        self.key(pg.K_ESCAPE)

        occupied = set(g.pins.values()) | {h for wire in g.wires for h in wire}
        loose = next(h for col in range(12, 28)
                     if (h := hole(0, col, 9)) not in occupied and board.target_at(g, board.point(h))[0] == h)
        self.use(board.point(loose))
        snapshot = g.snapshot(), g.past.copy(), g.future.copy(), g.bits.copy(), g.stage
        self.use(reference)
        self.assertEqual((g.mode, g.start), ("table", loose))
        self.key(pg.K_SPACE, delay=.04)
        self.frame(1)
        self.assertEqual(g.tested_cases, len(g.circuit.rows))
        with patch.object(g.c, "button", wraps=g.c.button) as buttons:
            self.frame()
        caption, = [call.args[1] for call in buttons.call_args_list if pg.Rect(call.args[0]).collidepoint(clock)]
        self.assertEqual(caption, "Paused")
        self.click(clock)
        self.assertIsNotNone(g.edit_tick_at)
        idle_tick()
        self.assertEqual((g.snapshot(), g.past, g.future, g.bits, g.stage), snapshot)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.start), ("play", loose))
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.start)
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.bits["Q0"]), (2, 0))

    def test_applying_a_logic_reference_row_cannot_run_before_the_board_draws(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.key(pg.K_n)
        pair, wires = g.tips.copy(), g.wires.copy()
        self.key(pg.K_t)
        self.assertEqual((g.mode, g.drawn_mode), ("truth", "truth"))
        for _ in range(2):
            self.key(pg.K_DOWN)
        self.player.meter_key(pg.K_RETURN)
        self.assertEqual((g.mode, g.drawn_mode, g.manual_reading), ("play", "truth", "0.00 V"))
        self.player.meter_key(pg.K_KP_ENTER)
        self.assertEqual((g.mode, g.tips, g.wires), ("play", pair, wires))
        self.frame(.03)
        self.key(pg.K_KP_ENTER, .03)
        self.assertEqual((g.mode, g.tips, g.wires), ("flow", pair, wires))

    def test_radio_resume_names_the_action_that_recovers_the_lab_meter(self):
        g = self.g
        g.best = dict.fromkeys((*play.STORY[:7], 21, 22), 3)
        self.begin(23, wired=True)
        self.key(pg.K_UP)
        self.key(pg.K_m)
        for pin in ("W", "-"):
            self.use(board.point(g.pins[pin]))
        parked = g.tips.copy()
        circuit = g.snapshot()
        self.assertEqual((g.probe_index, g.measured), (1, 1))

        self.click((62, 33))
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.verb, "Resume")
        self.assertIn("Return to the meter", g.entry.goal)
        self.click(ENTER.center)
        self.assertEqual((g.mode, g.tips, g.snapshot()), ("play", parked, circuit))
        self.assertFalse(self.ui.panels)
        with patch.object(board_buttons, "draw", wraps=board_buttons.draw) as buttons:
            self.frame(0)
        labels = [call.args[2] for call in buttons.call_args_list if call.args[1] == ui.QUICK]
        self.assertEqual(labels, ["Return to meter   [M]"])

        self.click(ui.QUICK.center)
        self.assertIsNone(g.tips)
        self.key(pg.K_DOWN)
        self.assertEqual((g.probe_index, g.measured, g.snapshot()), (2, 2, circuit))
        self.assertEqual(readout(g.reading, g.now, g.probes[g.probe_index]), "1.00 V")

    def test_radio_retry_stays_visible_over_transmitter_comparison(self):
        g = self.g

        def shown(prompt):
            with patch.object(g.c, "text", wraps=g.c.text) as labels:
                self.frame(0)
            self.assertTrue(any(prompt in str(call.args[0]) and call.args[4] == GOLD
                                for call in labels.call_args_list if len(call.args) > 4))
            self.assertTrue(g.comparing_wave)

        def held_point(point, tint):
            region = pg.Rect(0, 0, 34, 34)
            region.center = point
            frames = set()
            for delay in (0, .09, .09, .09, .22):
                self.frame(delay)
                self.assertEqual(g.c.screen.get_at(point), pg.Color(tint))
                frames.add(pg.image.tobytes(g.c.screen.subsurface(region), "RGB"))
            self.assertTrue(len(frames) == 1 if g.c.reduced_motion else len(frames) >= 3)

        for reduced in (False, True):
            with self.subTest(reduced=reduced):
                g.c.reduced_motion = reduced
                self.begin(23, wired=True)
                transmitter = next(i for i, module in enumerate(g.level.modules) if "W" in module.pins)
                native = board.body(g, transmitter).center
                self.move(self.ui.project(native))
                self.frame()
                wires = g.snapshot(), len(g.past), g.hints
                self.key(pg.K_DOWN)
                shown("Hold crest [Up]")
                self.assertEqual((g.probe_index, g.measured), (0, 0))
                self.key(pg.K_UP)
                self.assertEqual((g.probe_index, g.measured), (1, 1))
                self.assertIsNone(g.input_message)
                self.key(pg.K_UP)
                shown("Hold trough [Down]")
                self.frame(3)
                shown("Hold trough [Down]")
                self.key(pg.K_F2)
                self.assertTrue(self.ui.panels)
                self.move(self.ui.project(native))
                self.frame()
                self.key(pg.K_UP)
                shown("Hold trough [Down]")
                self.assertEqual(readout(g.reading, g.now, g.probes[g.probe_index]), "2.33 V")
                self.key(pg.K_DOWN, delay=.03)
                self.assertIsNone(g.input_message)
                self.assertEqual((g.probe_index, g.measured), (2, 2))
                self.assertEqual(readout(g.reading, g.now, g.probes[g.probe_index]), "1.00 V")
                held_point((1183, 339), MINT)
                self.click((1079, 292), delay=.03)
                self.assertEqual((g.probe_index, g.measured), (1, 2))
                self.move((455, 15))
                held_point((1079, 292), SUN)
                self.assertEqual((g.snapshot(), len(g.past), g.hints), wires)
                self.key(pg.K_F2)

    def test_contact_cursor_places_a_jumper_through_color_and_guide_changes(self):
        self.begin(7)
        g, w = self.g, self.ui
        before = g.snapshot(), len(g.past)
        self.key(pg.K_w)
        self.assertEqual(w.contacts.target, g.pins["PWR"])
        self.key(pg.K_TAB)
        self.key(pg.K_RETURN)
        self.key(pg.K_TAB)
        self.assertEqual((g.start, w.contacts.target), (g.pins["A"], g.pins["N1"]))
        self.key(pg.K_c)
        self.key(pg.K_6)
        self.assertEqual((g.ink, g.bits["A"]), ("Violet", 0))
        for key in (pg.K_F2, pg.K_F2, pg.K_F10, pg.K_F10):
            self.key(key, delay=.045)
            self.assertEqual(g.start, g.pins["A"])
            self.assertEqual(w.contacts.target, g.pins["N1"])
        self.key(pg.K_RETURN, repeat=True)
        self.key(pg.K_RETURN, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.key(pg.K_KP_ENTER)
        wire = normalized_wire(g.pins["A"], g.pins["N1"])
        self.assertEqual(g.wires, {wire: "Violet"})
        self.assertEqual(len(g.past), before[1] + 1)
        self.key(pg.K_RETURN)
        self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
        self.key(pg.K_RETURN)
        self.assertEqual(g.selected, wire)
        self.assertIsNone(w.contacts.target)
        self.assertEqual(len(g.past), before[1] + 1)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertFalse(g.wires)
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertEqual(g.wires, {wire: "Violet"})

    def test_contact_cursor_skips_plastic_and_restores_column_after_rail_gap(self):
        self.begin(7)
        g = self.g
        self.move(self.ui.project(board.point(hole(0, 5, 0))))
        self.key(pg.K_w)
        for key, col, row in ((pg.K_UP, 4, -1), (pg.K_UP, 4, -2), (pg.K_DOWN, 4, -1),
                              (pg.K_DOWN, 5, 0), (pg.K_UP, 4, -1), (pg.K_RIGHT, 6, -1)):
            self.key(key)
            self.assertEqual(self.ui.contacts.target, hole(0, col, row))
        self.key(pg.K_ESCAPE)
        self.move(self.ui.project(board.point(g.pins["N1"])))
        self.key(pg.K_w)
        self.key(pg.K_DOWN)
        self.assertGreater(self.ui.contacts.target[3], g.pins["N1"][3] + 1)
        self.assertIsNone(board.part_at(g, g.pointer))
        self.key(pg.K_UP)
        self.assertEqual(self.ui.contacts.target, g.pins["N1"])
        self.key(pg.K_RETURN)
        self.use(board.point(g.pins["A"]))
        self.assertIsNone(self.ui.contacts.target)
        self.assertEqual(list(g.wires), [normalized_wire(g.pins["N1"], g.pins["A"])])
        self.assertIsNone(g.moving)

    def test_drawers_hold_keyboard_aim_while_the_other_end_is_attached(self):
        self.begin(7)
        g, w = self.g, self.ui
        for key in (pg.K_w, pg.K_TAB, pg.K_RETURN, pg.K_TAB):
            self.key(key)
        start, target = g.pins["A"], g.pins["N1"]
        before = g.snapshot(), len(g.past), g.view.crop.copy()
        for key in (pg.K_F3, pg.K_F4, pg.K_F5, pg.K_c):
            self.key(key)
            self.assertIsNotNone(w.drawer)
            self.assertEqual((g.start, w.contacts.target), (start, target))
            for h in (start, target):
                point = ui.convert(g.view.screen(board.point(h)), board.BOARD, ui.LARGE)
                self.assertFalse(w.cover.inflate(34, 34).collidepoint(point))
            self.click(ui.RESUME_AIM.center)
            self.assertIsNone(w.drawer)
            self.assertEqual((g.start, w.contacts.target), (start, target))
            self.assertEqual((g.snapshot(), len(g.past), g.view.crop), before)
        self.key(pg.K_RETURN)
        self.assertEqual(g.wires, {normalized_wire(start, target): "Auto"})

    def test_reference_panels_return_to_the_contact_but_a_new_board_does_not(self):
        self.begin(7)
        g, w = self.g, self.ui
        for key in (pg.K_w, pg.K_TAB, pg.K_RETURN, pg.K_TAB, pg.K_F5, pg.K_RETURN):
            self.key(key)
        self.assertEqual(g.mode, "controls")
        self.assertIsNone(g.c.keyboard_contact)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.start, w.contacts.target), (g.pins["A"], g.pins["N1"]))
        for key in (pg.K_F5, pg.K_END, pg.K_LEFT, pg.K_RETURN):
            self.key(key)
        self.assertEqual(g.mode, "sheet")
        self.key(pg.K_ESCAPE)
        self.assertEqual(w.contacts.target, g.pins["N1"])
        g.begin(7)
        self.frame()
        self.assertFalse(g.start or w.contacts.target or g.c.keyboard_contact)

    def test_actions_follow_a_relocated_sheet_and_spools_at_high_zoom(self):
        self.begin(7)
        g, w = self.g, self.ui
        for h, key in ((hole(0, 26, -2), pg.K_F5), (hole(0, 10, 11), pg.K_c)):
            g.view.reset()
            g.view.change(5, board.point(h))
            self.frame()
            self.move(w.project(g.view.screen(board.point(h))))
            self.key(pg.K_w)
            self.assertEqual(w.contacts.target, h)
            initial = g.view.crop.copy()
            self.key(key)
            pos = ui.convert(g.view.screen(board.point(h)), board.BOARD, ui.LARGE)
            self.assertFalse(w.cover.collidepoint(pos))
            if key == pg.K_F5:
                self.assertNotEqual(w.options, ui.OPTIONS)
                self.assertTrue(w.cover.contains(w.options))
                self.click(w.options.center)
                self.assertTrue(self.app.settings_open)
                self.key(pg.K_ESCAPE)
                self.key(pg.K_ESCAPE)
            else:
                self.assertNotEqual(w.cover, ui.COLORS)
                self.click(w.picker.keys[6].center)
                self.assertEqual(g.ink, "Violet")
            self.assertEqual((g.view.crop, w.contacts.target), (initial, h))
            self.key(pg.K_w)

    def test_keyboard_tasks_require_an_explicit_visible_hint_choice(self):
        self.begin(20)
        g, w = self.g, self.ui
        self.key(pg.K_F4, delay=.01)
        self.assertNotEqual(w.menu_keys.focus, ui.HELP_BUTTON)
        self.key(pg.K_END, delay=.01)
        self.assertEqual(w.menu_keys.focus, ui.HELP_BUTTON)
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN, repeat=True)
        self.key(pg.K_RETURN, mod=pg.KMOD_CTRL)
        self.assertEqual((w.drawer, g.hints), ("tasks", 0))
        self.key(pg.K_RETURN, delay=.8)
        self.assertTrue(g.hint_visit)
        self.assertEqual(g.hints, 1)
        self.key(pg.K_ESCAPE, delay=.8)
        self.key(pg.K_F4)
        self.key(pg.K_LEFT)
        self.assertEqual((g.shown_hint, g.hints, w.drawer), (0, 1, "tasks"))
        self.key(pg.K_RIGHT)
        self.assertEqual((g.shown_hint, g.hint_page, g.hints, w.drawer), (1, 0, 1, "tasks"))
        self.key(pg.K_ESCAPE)
        self.assertIsNone(w.drawer)

    def test_paid_hint_must_be_drawn_before_enter_even_with_reduced_motion(self):
        self.app.canvas.reduced_motion = self.app.settings["reduced_motion"] = True
        self.begin(7)
        g, w = self.g, self.ui
        self.key(pg.K_F4)
        self.key(pg.K_END)
        # A previously visible price should not arm a newly opened menu.
        for k in (pg.K_F5, pg.K_RIGHT, pg.K_F4, pg.K_END, pg.K_RETURN):
            self.player.meter_key(k)
        self.frame()
        self.assertEqual((w.drawer, w.menu_keys.focus, g.hints), ("tasks", ui.HELP_BUTTON, 0))
        for k in (pg.K_HOME, pg.K_END, pg.K_KP_ENTER):
            self.player.meter_key(k)
        self.frame()
        self.assertIsNone(g.hint_visit)
        self.key(pg.K_RETURN)
        self.assertTrue(g.hint_visit)
        self.assertEqual(g.hints, 1)

    def test_logic_drawer_shortcuts_choose_examples_and_keep_probes_on_cancel(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        for k in (pg.K_F4, pg.K_RIGHT, pg.K_KP_ENTER):
            self.key(k)
        self.assertEqual(g.manual_reading, "2.50 V")
        initial = g.snapshot(), g.probe_contacts, g.path.read_bytes()
        for key in (pg.K_F5, pg.K_TAB, pg.K_TAB, pg.K_RETURN):
            self.key(key)
        self.assertEqual(g.mode, "examples")
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.probe_contacts, g.path.read_bytes()), initial)

    def test_hidden_drawer_hover_keeps_a_deliberate_keyboard_choice(self):
        self.begin(7)
        g, w = self.g, self.ui
        original = g.snapshot(), len(g.past), g.hints
        for shortcut, target in ((pg.K_F3, board.card(g, 1)), (pg.K_F4, ui.HELP_BUTTON)):
            self.key(shortcut, delay=.01)
            where = w.project(target.center)
            before = g.pointer, w.menu_keys.focus, w.card_keys
            self.assertFalse(w.cover.collidepoint(where))
            self.move(where)
            self.frame(.005)
            self.assertEqual((g.pointer, w.menu_keys.focus, w.card_keys), before)
            self.assertEqual(w.locate(where), (-1, -1))
            self.press(where)
            self.release(where)
            self.frame()
            self.assertIsNone(w.drawer)
            self.assertEqual((g.snapshot(), len(g.past), g.hints), original)

        self.key(pg.K_c, delay=.01)
        self.key(pg.K_RIGHT, delay=.005)
        swatch = w.picker.keys[2]
        self.assertFalse(w.cover.collidepoint(swatch.center))
        self.move(swatch.center)
        self.assertEqual(w.picker.focus, 1)
        self.key(pg.K_RETURN)
        self.assertEqual((w.drawer, g.ink), (None, "Red"))
        self.assertEqual(g.hints, 0)

    def test_drawer_keys_never_repeat_or_activate_under_the_settings_overlay(self):
        self.begin(7, True)
        g, w = self.g, self.ui
        initial = g.snapshot()
        for k in (pg.K_F4, pg.K_F5):
            self.key(k, repeat=True)
            self.key(k, mod=pg.KMOD_ALT)
        self.assertIsNone(w.drawer)
        self.key(pg.K_F5)
        self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
        self.key(pg.K_RETURN)
        self.assertTrue(self.app.settings_open)
        for k in (pg.K_F4, pg.K_F5, pg.K_F3):
            self.key(k)
        self.key(pg.K_ESCAPE)
        self.assertEqual(w.drawer, "tools")
        self.key(pg.K_F5)
        self.assertFalse(w.drawer)
        self.assertEqual(g.snapshot(), initial)

    def test_keyboard_placement_returns_from_a_task_sheet_to_the_same_holes(self):
        g = self.g
        g.begin(1)
        self.frame()
        for key in (pg.K_F3, pg.K_RETURN, pg.K_RIGHT):
            self.key(key)
        initial = (g.moving, self.ui.landing_cursor, g.pointer, g.snapshot())
        self.assertIsNotNone(initial[0])
        for key in (pg.K_F4, pg.K_F5, pg.K_F3):
            self.key(key)
            self.key(pg.K_ESCAPE)
            self.assertEqual((g.moving, self.ui.landing_cursor, g.pointer, g.snapshot()), initial)

    def test_contact_cursor_crosses_existing_boards_without_creating_a_third(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.use((902, 642))
        self.key(pg.K_w)
        self.key(pg.K_PAGEUP)
        self.key(pg.K_RETURN)
        self.key(pg.K_PAGEDOWN)
        self.key(pg.K_PAGEDOWN)
        self.assertEqual((g.page, g.pages, g.start), (1, 2, g.pins["+"]))
        self.key(pg.K_RETURN)
        wire = normalized_wire(g.pins["+"], hole(1, 1, -2))
        self.assertIn(wire, g.wires)
        self.assertEqual(g.circuit.rail_label(hole(1, 4, -2)), "5 V")
        self.key(pg.K_LEFT)
        self.key(pg.K_RETURN)
        self.key(pg.K_PAGEUP)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.page, g.pages, list(g.wires)), ("play", 0, 2, [wire]))
        self.assertFalse(g.start or self.ui.contacts.target)

    def test_contact_cursor_keeps_the_reading_until_a_probe_can_land(self):
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_n)
        g = self.g.sandbox
        tips, reading = g.tips.copy(), g.manual_reading
        self.key(pg.K_TAB)
        self.assertEqual(g.moving_tip, 0)
        self.move(self.ui.project(board.point(tips[1])))
        self.key(pg.K_w)
        self.key(pg.K_RETURN)
        self.assertTrue(g.tip_warning)
        self.assertEqual((g.tips, g.manual_reading), (tips, reading))
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.moving_tip)
        self.assertEqual((g.tips, g.manual_reading), (tips, reading))
        self.key(pg.K_w)
        self.key(pg.K_RETURN)
        self.key(pg.K_TAB)
        self.key(pg.K_RETURN)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.tips, [g.pins["A+"], g.pins["A"]])
        self.assertEqual(g.manual_reading, "5.00 V")

    def test_seated_probe_moves_without_replacing_the_measurement_pair(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        g.try_divider()
        self.frame()
        red, black = g.tips
        meter = g.manual_reading, g.last_pair, g.snapshot(), len(g.past)
        x, y = board.point(red)
        red_rim = x + board.PROBE_RING_RADIUS - 1, y
        x, y = board.point(black)
        black_rim = x, y - board.PROBE_RING_RADIUS + 1
        self.assertEqual(board.target_at(g, red_rim)[0], red)
        self.assertEqual(board.target_at(g, black_rim)[0], black)
        self.use(red_rim)
        self.assertEqual((g.moving_tip, g.tips), (0, [red, black]))
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.moving_tip)
        self.move(self.ui.project(black_rim))
        self.key(pg.K_w)
        self.assertEqual(self.ui.contacts.target, black)
        self.key(pg.K_RETURN)
        self.assertEqual((g.moving_tip, g.tips), (1, [red, black]))
        self.use(red_rim)
        self.assertTrue(g.tip_warning)
        self.assertEqual((g.moving_tip, g.tips), (1, [red, black]))
        self.assertEqual((g.manual_reading, g.last_pair, g.snapshot(), len(g.past)), meter)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.moving_tip)
        self.use(board.point(g.pins["+"]))
        self.assertEqual(g.tips, [g.pins["+"]])
        self.assertIsNone(g.manual_reading)
        self.use(board.point(black))
        self.assertEqual((g.tips, g.manual_reading), ([g.pins["+"], black], "5.00 V"))

    def test_nearby_probe_rings_do_not_overlap_other_tips_or_their_hit_areas(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.key(pg.K_m)
        red, black = hole(0, 2, TOP_PLUS), hole(0, 2, TOP_PLUS + 1)
        for h in (red, black):
            self.use(board.point(h))
        self.assertEqual((g.tips, g.manual_reading), ([red, black], "5.00 V"))
        radius = board.probe_ring_radius(g.tips)
        red_x, red_y = board.point(red)
        black_x, black_y = board.point(black)
        self.assertLess(2 * radius, black_y - red_y)
        for index, rim in enumerate(((red_x, red_y + radius - 1), (black_x, black_y - radius + 1))):
            self.assertEqual(board.target_at(g, rim)[0], (red, black)[index])
            self.use(rim)
            self.assertEqual(g.moving_tip, index)
            self.assertEqual((g.tips, g.manual_reading), ([red, black], "5.00 V"))
            self.key(pg.K_ESCAPE)

    def test_contact_cursor_keeps_the_full_meter_visible_at_the_edge_of_a_zoomed_board(self):
        self.begin(25, True)
        g = self.g
        meter = board.point(g.pins["M"])
        case = board.body(g, next(i for i, part in enumerate(g.level.modules) if part.label == "Meter"))
        g.view.change(5, case.center)
        self.assertFalse(g.view.crop.contains(case))
        zoom = g.view.zoom
        self.move(self.ui.project(g.view.screen(meter)))
        self.key(pg.K_w)
        self.assertEqual(self.ui.contacts.target, g.pins["M"])
        self.assertTrue(g.view.crop.contains(case))
        self.assertEqual(g.pointer, meter)
        self.assertEqual(g.view.zoom, zoom)
        self.assertAlmostEqual(g.reading[0], 2.5)

    def test_contact_cursor_cancels_and_finishes_a_marked_repair_at_high_zoom(self):
        g = self.g
        g.begin(22)
        g.start_repair()
        self.frame()
        self.key(pg.K_RETURN)
        self.frame(12)
        self.frame()
        wire, mark = g.wire_marker, g.marked_end
        loose = next(i for i, h in enumerate(wire) if strip(h) == strip(g.pins["S2"]))
        self.use(WIRE_ENDS[wire.index(mark)].center)
        before = g.snapshot(), len(g.past), g.view.crop.copy()
        for cancel in (True, False):
            self.use(MOVE_MARKED[loose].center)
            g.view.change(5)
            zoom = g.view.zoom
            self.key(pg.K_w)
            self.assertEqual(self.ui.contacts.target, wire[loose])
            for _ in range(len(g.pins) + 3):
                if self.ui.contacts.target == g.pins["M"]:
                    break
                self.key(pg.K_TAB, delay=.02)
                self.assertTrue(g.view.crop.contains(pg.Rect(g.pointer, (1, 1)).inflate(28, 28)))
                self.assertAlmostEqual(g.view.zoom, zoom)
            self.assertEqual(self.ui.contacts.target, g.pins["M"])
            self.assertAlmostEqual(g.reading[0], 5 / 3)
            if cancel:
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), len(g.past), g.view.crop), before)
                self.assertEqual((g.wire_marker, g.marked_end), (wire, mark))
            else:
                self.key(pg.K_RETURN)
                self.assertAlmostEqual(g.reading[0], 1)
                self.assertEqual(len(g.past), before[1] + 1)

    def test_contact_brackets_and_proposed_wire_move_only_when_motion_is_on(self):
        self.begin(7)
        g, w = self.g, self.ui
        a, b = g.pins["A"], g.pins["N1"]
        before = g.snapshot()
        for steady in (False, True):
            g.c.reduced_motion = steady
            self.move(w.project(board.point(a)))
            self.key(pg.K_w)
            self.key(pg.K_RETURN)
            self.frame(.4)
            self.key(pg.K_TAB, delay=.01)
            p, q = w.project(board.point(a)), w.project(board.point(b))
            boxes = [pg.Rect(q, (1, 1)).inflate(52, 52), pg.Rect(p[0] + 36, p[1] - 46, q[0] - p[0] - 72, 55)]
            images = [[], []]
            for dt in (.0, .035, .04, .05, .08, .21, .35):
                self.frame(dt)
                for frames, box in zip(images, boxes, strict=True):
                    frames.append(pg.image.tobytes(g.c.screen.subsurface(box), "RGB"))
                self.assertEqual(g.snapshot(), before)
                self.assertEqual(board.target_at(g, g.pointer), (b, None))
            for frames in images:
                self.assertEqual(frames[-1], frames[-2])
                self.assertEqual(len(set(frames)) == 1, steady)
            self.key(pg.K_ESCAPE)
            self.assertFalse(g.start or w.contacts.target)

    def test_every_dropdown_has_a_press_and_a_steady_open_state(self):
        self.begin(7, True)
        c = self.app.canvas
        original = self.g.snapshot()
        for steady in (False, True):
            c.reduced_motion = steady
            for key, rect in (("tasks", ui.TASKS), ("tools", ui.TOOLS),
                              ("parts", ui.PARTS), ("colors", ui.COLOR)):
                with self.subTest(drawer=key, steady=steady):
                    self.move(rect.center)
                    self.frame(.03)
                    self.frame(.22)
                    face = c.screen.subsurface(rect)
                    closed = pg.image.tobytes(face, "RGB")
                    self.press(rect.center)
                    self.release(rect.center)
                    self.assertEqual(self.ui.drawer, key)
                    frames = []
                    for dt in (.02, .06, .03, .05, .12, .36):
                        self.frame(dt)
                        self.assertEqual(self.ui.controls[key], rect)
                        self.assertEqual(self.ui.board_frame(), ui.LARGE)
                        frames.append(pg.image.tobytes(face, "RGB"))
                    self.assertEqual(frames[-1], frames[-2])
                    self.assertNotEqual(closed, frames[-1])
                    self.assertEqual(len(set(frames)), 1 if steady else 4)
                    self.key(pg.K_ESCAPE)
                    self.assertIsNone(self.ui.drawer)
        self.assertEqual(self.g.snapshot(), original)

    def test_arcade_inputs_match_the_mounted_button_and_leave_every_pin_live(self):
        self.begin(7, True)
        g, w = self.g, self.ui
        i = next(i for i, part in enumerate(g.level.modules) if part.is_button)
        cap = dict(board.button_faces(g, i))["A"]
        button = w.project((983, g.input_y + 17))
        switch = w.project(cap.center)

        def matches(p, shade):
            # The full board resamples the sprite, but the two colors remain distinct.
            area = g.c.screen.subsurface(pg.Rect(p, (1, 1)).inflate(34, 26))
            color = pg.Color(shade)
            return any(all(abs(v - target) <= 8 for v, target in zip(area.get_at((x, y)), color))
                       for x in range(area.get_width()) for y in range(area.get_height()))

        for expected, ink, plastic in ((0, "#ed525c", "#ff8068"), (1, "#61f1b3", "#34ed9c")):
            self.assertEqual(g.bits["A"], expected)
            self.assertTrue(matches(button, ink))
            self.assertTrue(matches(switch, plastic))
            for h in g.pins.values():
                dest = w.project(board.point(h))
                self.assertEqual(w.locate(dest), board.point(h))
            self.click(button)
        self.assertEqual((g.bits["A"], g.live.actual), (0, "1"))

    def test_first_two_cards_can_be_dragged_or_clicked_without_opening_the_sidebar(self):
        self.begin(0)
        g = self.g
        self.assertGreater(ui.LARGE.w * ui.LARGE.h, self.app.canvas.screen.get_width() * 784 * .75)
        self.assertEqual(self.ui.locate(ui.QUICK.center), board.card(g, 0).center)
        self.click(ui.QUICK.center)
        self.assertEqual(g.moving, 0)
        self.use(board.block(1).center)
        end = self.ui.project(board.block(11).center)
        self.assertGreater(end[0], board.BOARD.right)
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=ui.QUICK.center, button=1))
        self.move(end, (1, 0, 0))
        self.frame(.05)
        self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=end, button=1))
        self.frame()
        self.assertEqual(g.slots, [1, 11])
        self.assertFalse(g.installing)
        self.use((52, 643))
        self.assertTrue(g.installing)
        self.use((132, 643))
        self.assertEqual(g.dock.next_step().number, 4)
        self.assertEqual(g.slots, [1, 11])

    def test_parts_menu_click_returns_to_full_board_and_drag_lands_under_the_pointer(self):
        g = self.g
        g.begin(1)
        self.frame()
        self.click(ui.PARTS.center)
        self.assertEqual(self.ui.drawer, "parts")
        self.assertEqual(self.ui.board_frame(), ui.LARGE)
        p = self.ui.project(board.card(g, 0).center)
        self.press(p)
        self.frame(.03)
        near = p[0] + 1, p[1] + 2
        self.move(near, (1, 0, 0))
        self.release(near)
        self.frame()
        self.assertIsNone(self.ui.drawer)
        self.assertFalse(self.ui.panels)
        self.assertEqual(g.slots, [None, None])
        self.assertEqual(g.moving, 0)
        self.assertNotIn("colors", self.ui.controls)
        self.use(board.block(1).center)
        dest = self.ui.project(board.block(11).center)
        self.click(ui.PARTS.center)
        self.press(self.ui.project(board.card(g, 1).center))
        self.move(dest, (1, 0, 0))
        self.frame(.035)
        self.assertIsNone(self.ui.cover)
        self.release(dest)
        self.frame()
        self.assertEqual(g.slots, [1, 11])
        self.assertIn("colors", self.ui.controls)
        self.assertFalse(self.ui.panels)

    def test_parts_tray_clears_the_terminals_on_every_standard_layout(self):
        for n in range(len(ALL_LEVELS)):
            with self.subTest(level=n):
                g = self.g
                g.begin(n)
                if g.installing:
                    g.place_all()
                self.frame()
                self.click(ui.PARTS.center)
                self.assertTrue(ui.LARGE.contains(self.ui.cover))
                for i in board.visible_cards(g):
                    card_center = board.card(g, i).center
                    self.assertEqual(self.ui.locate(self.ui.project(card_center)), card_center)
                for pin, h in g.pins.items():
                    if pin not in ("+", "-") and h[1] == g.page:
                        pos = ui.convert(board.point(h), board.BOARD, ui.LARGE)
                        self.assertFalse(self.ui.cover.inflate(48, 48).collidepoint(pos), pin)

    def test_keyboard_placement_survives_a_tray_visit_and_guide_reversal(self):
        g = self.g
        g.begin(1)
        self.frame()
        before = g.snapshot(), len(g.past)
        self.key(pg.K_F3)
        self.key(pg.K_LSHIFT, mod=pg.KMOD_SHIFT)
        self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
        self.assertEqual(board.card_at(g, g.pointer), 1)
        self.key(pg.K_RETURN, delay=.02)
        self.assertEqual(g.moving, 1)
        self.key(pg.K_LEFT)
        self.key(pg.K_r)
        self.key(pg.K_DOWN)
        slot = g.drop_at(g.pointer)
        self.assertTrue(board.is_vertical(slot))
        for k in (pg.K_F3, pg.K_ESCAPE, pg.K_F2, pg.K_F2):
            self.key(k, delay=.04)
        self.frame()
        self.assertEqual(g.drop_at(g.pointer), slot)
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.assertTrue(g.c.keyboard_placement)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(g.slots, [None, slot])
        self.assertFalse(g.c.keyboard_placement)
        self.key(pg.K_F3)
        self.key(pg.K_RETURN)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.slots, [None, slot])
        self.assertEqual(g.mode, "play")
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), len(g.past)), before)

    def test_drag_ignores_enter_and_layout_shortcuts_until_release(self):
        g = self.g
        g.begin(1)
        self.frame()
        self.click(ui.PARTS.center)
        self.press(self.ui.project(board.card(g, 0).center))
        self.frame(.03)
        for k in (pg.K_F2, pg.K_F3, pg.K_RETURN):
            self.key(k, delay=.02)
            self.assertIsNone(self.ui.drawer)
            self.assertIsNotNone(g.drag)
            self.assertEqual(g.moving, 0)
            self.assertFalse(self.ui.panels)
        dest = self.ui.project(board.block(1).center)
        self.move(dest, (1, 0, 0))
        self.release(dest)
        self.frame()
        self.assertEqual(g.slots, [1, None])

    def test_logic_placement_keeps_its_aim_when_using_layout_buttons(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.key(pg.K_n)
        self.key(pg.K_m)
        before = g.snapshot(), len(g.past)
        for steady in (False, True):
            with self.subTest(reduced_motion=steady):
                g.c.reduced_motion = steady
                for k in (pg.K_F3, pg.K_RIGHT, pg.K_RETURN, pg.K_RIGHT, pg.K_RIGHT, pg.K_RIGHT):
                    self.key(k)
                spot = g.drop_at(g.pointer)
                self.assertIsNotNone(spot)
                self.assertEqual(g.pending, "r220")
                for handle in ("parts", "guide"):
                    self.click(self.ui.controls[handle].center)
                    self.assertTrue(self.ui.drawer == "parts" if handle == "parts" else self.ui.panels)
                    point = self.ui.controls[handle].center
                    self.move(point)
                    self.frame(.035)
                    self.press(point)
                    self.release(point)
                    self.assertIsNone(self.ui.drawer)
                    self.assertFalse(self.ui.panels)
                    self.assertEqual((g.snapshot(), len(g.past)), before)
                    if handle == "parts":
                        self.frame()
                        self.assertEqual(g.drop_at(g.pointer), spot)
                self.key(pg.K_RETURN)
                self.assertIsNone(g.pending)
                self.assertEqual(g.slots[-1], spot)
                self.assertEqual(g.wires, before[0]["wires"])
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual((g.snapshot(), len(g.past)), before)

    def test_logic_fault_keeps_the_large_board_and_explains_the_marked_pin(self):
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_F2)
        s = self.g.sandbox
        self.use(card("and").center)
        self.use(board.block(3).center)
        self.key(pg.K_F2)
        wide = self.ui.board_frame()
        target = s.view.screen(board.point(s.pins["O1+"]))
        self.assertFalse(self.ui.panels)
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertTrue(s.alert and s.indication)
        self.assertEqual(s.marked_hole, s.pins["O1+"])
        self.assertEqual((self.ui.panels, self.ui.board_frame()), (False, wide))
        self.assertEqual(self.ui.locate(self.ui.project(target)), target)
        self.assertEqual(self.ui.sandbox_prompt(s), s.indication[2])
        self.key(pg.K_F1)
        self.assertEqual(s.mode, "controls")
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.ui.board_frame(), wide)
        self.key(pg.K_F2)
        self.assertTrue(self.ui.panels)

    def test_undo_and_redo_fit_when_history_restores_a_different_board(self):
        self.begin(1, wired=True)
        for editor in (self.g, None):
            with self.subTest(logic=editor is None):
                if editor is None:
                    self.g.open_logic_board()
                    self.frame()
                    self.key(pg.K_n)
                    editor = self.g.sandbox
                    self.key(pg.K_m)

                wiring = editor.wires.copy()
                self.use(board_pages.ADD.center)
                self.assertEqual((editor.page, editor.pages), (1, 2))
                for key, restored in ((pg.K_z, (0, 1)), (pg.K_y, (1, 2))):
                    corner = board.BOARD.right - 22, board.BOARD.bottom - 48
                    self.move(self.ui.project(corner))
                    self.frame()
                    self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=5, precise_y=5))
                    self.frame()
                    self.assertGreater(editor.view.zoom, 2)
                    self.key(key, mod=pg.KMOD_CTRL)
                    self.assertEqual((editor.page, editor.pages), restored)
                    self.assertEqual(editor.view.crop, board.BOARD)
                    self.assertEqual(editor.view.zoom, 1)
                    self.assertEqual(editor.wires, wiring)

    def test_logic_zoom_releases_a_keyboard_placement_until_the_player_aims_again(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        before = g.snapshot(), len(g.past)
        for k in (pg.K_F3, pg.K_RIGHT, pg.K_RETURN, pg.K_RIGHT, pg.K_RIGHT, pg.K_RIGHT):
            self.key(k)
        self.assertEqual(g.pending, "r220")
        self.assertIsNotNone(self.ui.landing_cursor)
        zoom = g.view.zoom
        self.use((899, 694))
        self.assertGreater(g.view.zoom, zoom)
        self.assertIsNone(self.ui.landing_cursor)
        self.key(pg.K_RETURN)
        self.assertEqual(g.pending, "r220")
        self.assertEqual((g.snapshot(), len(g.past)), before)
        spot = g.drop_at(g.pointer)
        self.assertIsNotNone(spot)
        self.key(pg.K_RETURN)
        self.assertEqual(g.slots[-1], spot)

    def test_logic_keys_can_move_across_a_replacement_and_cancel_without_edits(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        for k in (pg.K_F3, pg.K_RIGHT, pg.K_RETURN, pg.K_RETURN):
            self.key(k)
        self.assertEqual(g.keys, ["r220"])
        saved = g.snapshot(), len(g.past)
        for k in (pg.K_F3, pg.K_RIGHT, pg.K_RIGHT, pg.K_RIGHT, pg.K_RETURN):
            self.key(k)
        self.assertEqual(g.pending, "r330")
        for _ in range(18):
            self.key(pg.K_LEFT, delay=.015)
        self.assertLess(board.bay(g.drop_at(g.pointer))[1], board.bay(g.slots[0])[1])
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), len(g.past)), saved)
        for k in (pg.K_F3, pg.K_DOWN, pg.K_RIGHT, pg.K_RETURN, pg.K_UP, pg.K_RETURN):
            self.key(k)
        gate = g.level.modules[-1]
        self.assertEqual(gate.op, "NOT")
        self.assertEqual(len({g.pins[p] for p in gate.terminals}), 4)

    def test_tray_moves_away_from_a_top_row_gate_and_drag_target_moves_with_it(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        for k in (pg.K_F3, pg.K_DOWN, pg.K_RIGHT, pg.K_RETURN, pg.K_UP, pg.K_UP, pg.K_UP, pg.K_RETURN):
            self.key(k)
        self.assertEqual(g.keys, ["not"])
        self.assertEqual(board.bay(g.slots[0])[2], 0)
        terminals = [self.ui.project(board.point(g.pins[p])) for p in g.level.modules[0].terminals]
        self.click(ui.PARTS.center)
        self.assertEqual(self.ui.cover.bottom, ui.LARGE.bottom)
        for point in terminals:
            self.assertFalse(self.ui.cover.inflate(48, 48).collidepoint(point))
        pos = self.ui.project(card("and").center)
        self.assertTrue(self.ui.cover.collidepoint(pos))
        self.press(pos)
        self.frame(.03)
        dest = self.ui.project(board.block(9).center)
        self.move(dest, (1, 0, 0))
        self.frame(.04)
        self.release(dest)
        self.frame()
        self.assertEqual((g.keys, g.slots[-1]), (["not", "and"], 9))

    def test_card_lift_and_landing_brackets_are_steady_with_reduced_motion(self):
        g = self.g
        for steady in (False, True):
            g.c.reduced_motion = steady
            g.begin(1)
            self.frame()
            self.click(ui.PARTS.center)
            card_rect = board.card(g, 1)
            pos = self.ui.project(card_rect.center)
            self.move(pos)
            self.frame(.01)

            def sample(box):
                cells = []
                for dt in (.01, .035, .04, .04, .13, .2):
                    self.frame(dt)
                    cells.append(pg.image.tobytes(g.c.screen.subsurface(box), "RGB"))
                self.assertEqual(cells[-2], cells[-1])
                self.assertEqual(len(set(cells)) == 1, steady)

            sample(pg.Rect(self.ui.project(card_rect.topleft), card_rect.size))
            self.click(pos)
            self.key(pg.K_RIGHT, delay=.01)
            area = board.block(g.drop_at(g.pointer)).inflate(32, 54)
            sample(self.ui.project_area(g, ui.LARGE, area))
            self.assertEqual(g.slots, [None, None])
            self.key(pg.K_ESCAPE)

    def test_custom_gate_pages_and_program_picker_follow_the_keyboard(self):
        self.begin(27)
        g = self.g
        for i in range(3):
            self.key(pg.K_g)
            self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
            self.assertEqual(g.choices.items[g.choices.focus], "NOT")
            self.key(pg.K_RETURN)
            self.key(pg.K_RIGHT)
            self.assertEqual(len(g.extra_gates), i)
            self.key(pg.K_RETURN)
        self.assertEqual(g.extra_gates, ("NOT",) * 3)
        self.key(pg.K_F3)
        self.assertEqual(g.inventory_page, 1)
        self.key(pg.K_PAGEUP)
        self.assertEqual(g.inventory_page, 0)
        self.key(pg.K_PAGEDOWN)
        self.assertEqual(board.card_at(g, g.pointer), len(g.slots) - 1)
        self.key(pg.K_ESCAPE)
        self.begin(38)
        self.key(pg.K_p)
        self.key(pg.K_TAB)
        self.key(pg.K_TAB)
        self.assertEqual(g.program, "Copy")
        self.key(pg.K_RETURN)
        self.assertEqual(g.program, "Invert")

    def test_parts_menu_exposes_the_gate_picker_and_dismissal_is_safe(self):
        self.begin(27)
        prior = self.g.snapshot()
        self.click(ui.PARTS.center)
        self.click(self.ui.regions[-1].window.center)
        self.assertIsNone(self.ui.drawer)
        self.assertEqual(self.g.snapshot(), prior)
        self.assertIsNone(self.g.start)
        self.click(ui.PARTS.center)
        self.use((1010, 370))
        self.assertEqual(self.g.mode, "gates")
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.g.snapshot(), prior)
        self.assertFalse(self.ui.panels)

    def assert_board_under_menu(self):
        undo = pg.Rect(18, 625, 76, 35)
        with patch.object(ui.board_buttons, "draw", wraps=ui.board_buttons.draw) as paint:
            self.frame()
        self.assertIsNone(self.ui.active)
        self.assertIn((undo, "Undo"), [(call.args[1], call.args[2]) for call in paint.call_args_list])
        self.assertFalse(any(rect.collidepoint(undo.center) for rect, _ in self.app.canvas.targets))

    def test_logic_menus_retain_but_do_not_activate_the_board_keycaps(self):
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_n)
        g = self.g.sandbox
        saved = g.snapshot(), g.path.read_bytes(), g.probe_contacts
        for mode, key in (("truth", pg.K_t), ("examples", pg.K_e), ("recent", pg.K_b), ("reset", None)):
            with self.subTest(mode=mode):
                if key:
                    self.key(key)
                else:
                    self.click(ui.TOOLS.center)
                    self.use((841, 35))
                self.assertEqual(g.mode, mode)
                self.assert_board_under_menu()
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), g.path.read_bytes(), g.probe_contacts), saved)

    def test_example_highlight_matches_enter_during_a_quick_reversal(self):
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_e)
        g = self.g.sandbox
        for step, index in ((pg.K_UP, -1), (pg.K_DOWN, 0), (pg.K_DOWN, 1)):
            with patch.object(ui.board_buttons, "draw", wraps=ui.board_buttons.draw) as paint:
                self.key(step, .02)
            keys = {call.args[2]: call.args[1] for call in paint.call_args_list if call.args[2] in EXAMPLES}
            self.assertEqual(tuple(keys), tuple(EXAMPLES))
            selected = tuple(EXAMPLES)[index]
            for name, box in keys.items():
                palette = ui.board_buttons.KEYS[ui.MINT if name == selected else ui.TILE]
                self.assertEqual(g.c.screen.get_at((box.left + 10, box.centery)), pg.Color(palette[0]))
        self.key(pg.K_RETURN, .02)
        self.assertEqual(g.keys, EXAMPLES[selected][0])

    def test_sandbox_experiment_prompts_stay_in_the_example_picker(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.key(pg.K_e)

        def row(name):
            return next(rect for rect, action in g.c.targets if getattr(action, "args", ()) == (name,))

        def experiment(name):
            with patch.object(sandbox, "wrap", wraps=sandbox.wrap) as draw:
                self.frame()
            self.assertIn(EXAMPLES[name][-1], [call.args[1] for call in draw.call_args_list])

        divider = row("Voltage divider")
        self.move(divider.center)
        experiment("Voltage divider")
        self.key(pg.K_UP)
        experiment("Two-button AND")
        self.key(pg.K_RETURN)
        self.assertEqual(g.keys, EXAMPLES["Two-button AND"][0])
        self.assertEqual(g.message, "")
        self.key(pg.K_1)
        self.assertFalse(g.is_lit("A1"))
        self.key(pg.K_2)
        self.assertTrue(g.is_lit("A1"))

        self.key(pg.K_F2)
        self.key(pg.K_e)
        self.click(row("Lamp and switch").center)
        self.assertEqual(g.keys, EXAMPLES["Lamp and switch"][0])
        self.assertEqual(g.message, "")
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.keys, EXAMPLES["Two-button AND"][0])
        self.assertTrue(g.is_lit("A1"))

    def test_campaign_keeps_its_keycaps_during_truth_table_and_score_review(self):
        self.begin(7, True)
        self.g.open_reference()
        self.assertEqual(self.g.mode, "table")
        self.assert_board_under_menu()
        self.key(pg.K_ESCAPE)
        self.begin(1, True)
        for row in (0, 1):
            self.use(board.point(hole(0, 0, row)))
        self.click(ui.PRIMARY.center)
        self.frame(10)
        self.assertEqual(self.g.mode, "confirm")
        self.assert_board_under_menu()

    def test_logic_overlays_keep_board_geometry_block_edits_and_restore_probes(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.key(pg.K_n)
        saved = g.snapshot(), g.path.read_bytes(), g.probe_contacts
        # This is part of the breadboard only when it spans the window.
        rail = (1200, 612)
        base = g.c.screen.get_at(rail)
        self.key(pg.K_t)
        self.assertEqual(g.mode, "truth")
        self.assertIsNone(self.ui.active)
        self.frame()
        expected = pg.Surface((1, 1))
        expected.fill(base)
        shade = pg.Surface((1, 1))
        shade.fill((3, 13, 28))
        shade.set_alpha(192)
        expected.blit(shade, (0, 0))
        for actual, target in zip(g.c.screen.get_at(rail), expected.get_at((0, 0))):
            self.assertLessEqual(abs(actual - target), 1)
        self.click(rail)
        self.key(pg.K_DOWN)
        self.assertEqual(g.truth_index, 1)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.path.read_bytes(), g.probe_contacts), saved)
        self.key(pg.K_b)
        self.key(pg.K_s)
        self.assertEqual(len(g.copies), 1)
        self.key(pg.K_ESCAPE)
        for index in range(5):
            self.key(pg.K_e)
            for _ in range(index):
                self.key(pg.K_DOWN, .018)
            self.key(pg.K_RETURN)
            self.assertEqual(g.mode, "play")
        self.key(pg.K_b)
        before = g.snapshot(), g.path.read_bytes()
        self.key(pg.K_PAGEDOWN)
        self.assertEqual(g.recent_page, 1)
        self.key(pg.K_END)
        self.assertEqual((g.snapshot(), g.path.read_bytes()), before)
        self.key(pg.K_RETURN)
        self.assertEqual((g.snapshot(), g.probe_contacts), (saved[0], saved[2]))
        self.assertEqual(g.manual_reading, "5.00 V")
        self.assertEqual(self.ui.board_frame(), ui.LARGE)

    def test_sandbox_parts_tray_swap_and_lifted_probe_prompts_in_steady_mode(self):
        self.g.c.reduced_motion = True
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.click(ui.TASKS.center, delay=0)
        self.use((800, 109))
        self.assertEqual(g.manual_reading, "2.50 V")
        tips = g.tips.copy()
        self.key(pg.K_TAB)
        self.assertIn("Esc cancels", self.ui.sandbox_prompt(g))
        self.assertNotIn("M returns", self.ui.sandbox_prompt(g))
        self.key(pg.K_ESCAPE)
        self.assertIn("M returns", self.ui.sandbox_prompt(g))
        self.click(ui.PARTS.center, delay=0)
        self.use(card("r680").center, delay=0)
        self.assertIsNone(self.ui.drawer)
        self.assertEqual(g.pending, "r680")
        self.assertFalse(self.ui.panels)
        self.use(board.block(2).center, delay=0)
        self.assertEqual(g.manual_reading, "1.63 V")
        self.assertEqual(g.tips, tips)
        self.assertFalse(g.motion.frames or g.motion.paths)

    def test_drawers_dismiss_without_wiring_through_them_or_losing_a_loose_end(self):
        self.begin(1)
        self.use(board.point(self.g.pins["+"]))
        saved = self.g.snapshot(), self.g.start
        self.click(ui.TASKS.center)
        self.assertEqual(self.ui.drawer, "tasks")
        self.click(self.ui.regions[-1].window.center)
        self.assertIsNone(self.ui.drawer)
        self.assertEqual((self.g.snapshot(), self.g.start), saved)
        self.click(ui.TOOLS.center)
        self.key(pg.K_ESCAPE)
        self.assertEqual((self.g.snapshot(), self.g.start), saved)
        self.click(ui.COLOR.center)
        self.use((463, 642))
        self.assertEqual(self.g.ink, "Red")
        self.use(board.point(self.g.pins["R1"]))
        self.assertEqual(list(self.g.wires.values()), ["Red"])
        self.assertIsNone(self.g.start)
        self.click(ui.TOOLS.center)
        self.use((838, 35))
        self.assertEqual(self.g.mode, "controls")
        self.key(pg.K_ESCAPE)
        self.assertFalse(self.ui.panels)

    def test_closing_a_drawer_keeps_its_painted_sockets_covered_until_redraw(self):
        self.begin(7, wired=True)
        g, w = self.g, self.ui
        start, first, second = hole(0, 18, 9), hole(0, 13, TOP_PLUS), hole(0, 27, TOP_PLUS)
        points = [w.project(board.point(h)) for h in (first, second)]
        self.use(board.point(start))
        self.assertEqual(g.start, start)
        before, depth = g.snapshot(), len(g.past)
        self.key(pg.K_F5)
        self.assertTrue(all(w.cover.collidepoint(p) for p in points))
        self.assertTrue(w.options.collidepoint(points[-1]))
        self.player.meter_key(pg.K_ESCAPE)
        for point in points:
            self.press(point)
            self.release(point)
        self.assertIsNone(w.drawer)
        self.assertFalse(self.app.settings_open)
        self.assertEqual((g.snapshot(), len(g.past), g.start), (before, depth, start))
        self.frame(.025)
        self.assertIsNone(w.cover)
        self.click(points[-1])
        self.assertIn(normalized_wire(start, second), g.wires)
        self.assertEqual((len(g.past), g.start), (depth + 1, None))

    def test_color_keys_preview_without_switching_inputs_and_allow_one_undo(self):
        self.begin(7, True)
        g = self.g
        self.use((456, 312))
        wire = g.selected
        self.assertIn(wire, g.wires)
        before, edits = g.snapshot(), len(g.past)
        self.key(pg.K_c)
        self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
        self.assertEqual(self.ui.picker.focus, 8)
        self.key(pg.K_RIGHT)
        self.assertEqual(self.ui.picker.focus, 0)
        self.key(pg.K_1, repeat=True)
        self.key(pg.K_DELETE)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.selected), (before, wire))
        self.key(pg.K_c, delay=0)
        self.key(pg.K_1)
        self.assertEqual(g.wires[wire], "Red")
        self.assertEqual(g.bits, {"A": 0})
        self.assertEqual(len(g.past), edits + 1)
        self.assertEqual(g.ink, "Auto")
        self.assertIn(board.wire_paths(g.level.modules, g.slots, g.page, g.wires)[wire], g.motion.paths)
        self.key(pg.K_c)
        self.key(pg.K_RETURN)
        self.assertEqual((len(g.past), g.mode), (edits + 1, "play"))
        self.key(pg.K_z, mod=pg.KMOD_CTRL, delay=.035)
        self.assertEqual(g.snapshot(), before)
        self.key(pg.K_y, mod=pg.KMOD_CTRL, delay=.035)
        self.assertEqual(g.wires[wire], "Red")
        self.key(pg.K_1)
        self.assertEqual(g.bits, {"A": 1})

    def test_recolor_history_marks_the_correct_lead_when_it_also_restores_a_board(self):
        g = self.g
        for steady in (False, True):
            with self.subTest(steady=steady):
                g.c.reduced_motion = steady
                self.begin(1)
                self.use(board_pages.ADD.center)
                self.key(pg.K_PAGEUP)
                source, end = hole(0, 25, 0), hole(1, 26, 0)
                self.use(board.point(source))
                self.key(pg.K_PAGEDOWN)
                self.use(board.point(end))
                wire = normalized_wire(source, end)
                self.assertIn(wire, g.wires)
                self.use(board.paths(g)[wire][-1], delay=.016)
                self.assertEqual((g.page, g.selected), (0, wire))
                self.key(pg.K_c, delay=.016)
                self.key(pg.K_7, delay=.016)
                self.assertEqual(g.wires[wire], "Pink")
                self.use(board.paths(g)[wire][-1], delay=.016)
                self.assertEqual((g.page, g.selected), (1, wire))
                for key, page, ink in ((pg.K_z, 0, "Auto"), (pg.K_y, 1, "Pink")):
                    self.key(key, mod=pg.KMOD_CTRL, delay=.016)
                    self.assertEqual((g.page, g.wires[wire]), (page, ink))
                    expected = [] if steady else [tuple(board.paths(g)[wire])]
                    self.assertEqual(g.motion.paths, expected)

    def test_cross_board_wire_history_animates_in_the_restored_board_geometry(self):
        g = self.g
        for steady in (False, True):
            with self.subTest(steady=steady):
                g.c.reduced_motion = steady
                self.begin(1)
                self.use(board_pages.ADD.center)
                self.key(pg.K_PAGEUP)
                source, end = hole(0, 25, 0), hole(1, 26, 0)
                self.use(board.point(source))
                self.key(pg.K_PAGEDOWN)
                self.use(board.point(end))
                wire = normalized_wire(source, end)
                original = g.wires.copy()
                self.key(pg.K_PAGEUP)
                self.use(board.paths(g)[wire][-1], delay=.016)
                self.assertEqual((g.page, g.selected), (1, wire))
                self.key(pg.K_DELETE, delay=.016)
                self.assertNotIn(wire, g.wires)
                self.key(pg.K_PAGEUP, delay=.016)
                self.key(pg.K_z, mod=pg.KMOD_CTRL, delay=.016)
                self.assertEqual((g.page, g.wires), (1, original))
                self.assertEqual(g.motion.paths, [] if steady else [tuple(board.paths(g)[wire])])
                self.key(pg.K_y, mod=pg.KMOD_CTRL, delay=.016)
                self.assertEqual(g.page, 0)
                self.assertNotIn(wire, g.wires)
                outgoing = board.wire_paths(g.level.modules, g.slots, 0, original)[wire]
                self.assertEqual(g.motion.retracting, [] if steady else [outgoing])

    def test_cross_board_history_does_not_retract_through_changed_board_geometry(self):
        g = self.g
        for changed_parts in (False, True):
            with self.subTest(changed_parts=changed_parts):
                self.begin(1)
                self.use(board_pages.ADD.center)
                self.key(pg.K_PAGEUP)
                original = g.slots.copy()
                if changed_parts:
                    self.use(board.body(g, 0).center, button=3)
                    self.assertNotEqual(g.slots, original)
                self.use(board.point(hole(0, 25, 0)))
                self.key(pg.K_PAGEDOWN)
                self.use(board.point(hole(1, 26, 0)))
                self.assertEqual((g.page, len(g.wires)), (1, 1))
                self.player.meter_key(pg.K_z, mod=pg.KMOD_CTRL)
                self.player.meter_key(pg.K_z, mod=pg.KMOD_CTRL)
                self.frame(.016)
                self.assertEqual((g.page, g.pages, g.slots), (0, 2 if changed_parts else 1, original))
                self.assertFalse(g.wires or g.motion.paths or g.motion.retracting)

    def test_color_rack_motion_click_and_steady_keyboard_control(self):
        self.begin(1)
        g = self.g
        self.use(board.point(g.pins["+"]))
        self.use(CLEAR_WIRES.center)
        self.assertEqual(g.start, g.pins["+"])
        for steady in (False, True):
            g.c.reduced_motion = steady
            self.click(ui.COLOR.center)
            self.move(self.ui.picker.keys[4].center)
            self.frame()
            self.key(pg.K_RIGHT, delay=.01)
            self.assertEqual(self.ui.picker.focus, 5)
            frames = []
            for dt in (.01, .03, .03, .12, .27):
                self.frame(dt)
                frames.append(pg.image.tobytes(g.c.screen.subsurface(ui.COLORS), "RGB"))
            self.assertEqual(frames[-1], frames[-2])
            self.assertEqual(len(set(frames)) == 1, steady)
            self.key(pg.K_KP_ENTER)
            self.assertEqual((g.ink, g.start), ("Blue", g.pins["+"]))
            self.key(pg.K_c)
            pos = self.ui.picker.keys[6].center
            self.click(pos, delay=.02)
            self.click(pos, delay=.03)
            self.frame()
            self.assertEqual((g.ink, g.start, len(g.wires)), ("Violet", g.pins["+"], 0))
        self.use(board.point(g.pins["R1"]))
        self.assertEqual(list(g.wires.values()), ["Violet"])

    def test_clear_click_from_before_the_meter_opened_cannot_delete_the_circuit(self):
        self.begin(22, True)
        before = self.g.snapshot()
        old_clear = next(action for rect, action in self.g.c.targets if rect == CLEAR_WIRES)
        self.key(pg.K_m)
        self.assertEqual(self.g.tips, [])
        old_clear()
        self.assertEqual(self.g.snapshot(), before)
        self.assertEqual(self.g.tips, [])

    def test_logic_colors_save_immediately_and_leave_the_meter_and_inputs_alone(self):
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_n)
        game = self.g.sandbox
        before = game.tips.copy()
        self.key(pg.K_c)
        self.assertIsNone(self.ui.drawer)
        self.assertEqual(game.tips, before)
        self.key(pg.K_m)
        self.use((186, 312))
        wire = game.selected
        self.assertIn(wire, game.wires)
        saved = game.path.read_bytes()
        self.key(pg.K_c)
        self.key(pg.K_KP1)
        self.assertEqual(game.wires[wire], "Red")
        self.assertNotEqual(game.path.read_bytes(), saved)
        self.assertFalse(any(game.bits.values()))

    def test_circuit_check_names_the_result_action_instead_of_a_steady_animation(self):
        self.begin(1, wired=True)
        for sandbox in (False, True):
            if sandbox:
                self.g.open_logic_board()
                self.frame()
                self.key(pg.K_e)
                self.key(pg.K_RETURN)
            g = self.g.sandbox if sandbox else self.g
            for reduced, caption in ((True, "Show result"), (False, "Skip animation")):
                self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = reduced
                for docked in (False, True):
                    with self.subTest(sandbox=sandbox, reduced=reduced, docked=docked):
                        if self.ui.panels != docked:
                            self.key(pg.K_F2)
                        self.key(pg.K_RETURN, delay=.08)
                        self.assertEqual(g.mode, "flow")
                        with patch.object(board_buttons, "draw", wraps=board_buttons.draw) as buttons:
                            self.frame(.06)
                        rect = (ui.RUN if sandbox else ui.CHECK) if docked else ui.PRIMARY
                        action, = [call.args[2] for call in buttons.call_args_list if pg.Rect(call.args[1]) == rect]
                        self.key(pg.K_ESCAPE)
                        self.assertEqual(g.mode, "play")
                        self.assertEqual(action, caption if docked else caption + "   [Space]")

    def test_logic_run_keeps_a_cross_board_wire_in_hand_until_it_is_placed_or_canceled(self):
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_e)
        self.key(pg.K_RETURN)
        g = self.g.sandbox
        self.assertTrue(g.circuit.lit)
        self.use(board_pages.ADD.center)
        self.use(board_pages.PREVIOUS.center)
        source = g.pins["+"]
        target = hole(1, 25, source[3])
        grounded = hole(1, 25, g.pins["-"][3])
        self.use(board.point(g.pins["-"]))
        self.use(board_pages.NEXT.center)
        self.use(board.point(hole(1, 20, grounded[3])))
        self.use(board_pages.PREVIOUS.center)

        def hold_wire():
            self.use(board.point(source))
            self.use(board_pages.NEXT.center)
            self.assertEqual((g.start, g.page), (source, 1))

        hold_wire()
        initial = g.snapshot(), g.past.copy(), g.future.copy(), g.path.read_bytes()
        with patch.object(board_buttons, "draw", wraps=board_buttons.draw) as buttons:
            self.frame(.04)
        run, = [call for call in buttons.call_args_list if pg.Rect(call.args[1]) == ui.PRIMARY]
        self.click(ui.PRIMARY.center)
        self.assertEqual((g.mode, g.start), ("play", source))
        self.assertTrue(run.kwargs["muted"])
        self.assertEqual(run.kwargs["picture"], "pause")
        self.assertIn("Finish the wire or press Esc", g.input_message)
        self.assertEqual((g.snapshot(), g.past, g.future, g.path.read_bytes()), initial)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.start, g.page), ("play", None, 1))
        self.assertEqual((g.snapshot(), g.past, g.future, g.path.read_bytes()), initial)

        self.use(board_pages.PREVIOUS.center)
        hold_wire()
        self.key(pg.K_F2)
        self.move(self.ui.project(board.point(target)))
        with patch.object(g.c, "text", wraps=g.c.text) as labels:
            self.key(pg.K_RETURN, delay=.06)
        self.assertEqual((g.mode, g.start), ("play", source))
        self.assertIn("Finish the wire or press Esc", g.input_message)
        self.assertIn(g.input_message, " ".join(str(call.args[0]) for call in labels.call_args_list))
        self.assertEqual((g.snapshot(), g.past, g.future, g.path.read_bytes()), initial)

        self.move(self.ui.project(board.point(grounded)))
        with patch.object(g.c, "text", wraps=g.c.text) as labels:
            self.frame(.04)
        notice = " ".join(str(call.args[0]) for call in labels.call_args_list)
        self.assertIn("Short circuit! This would join + directly to −.", notice)
        self.assertNotIn("Run paused", notice)
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            self.key(pg.K_w)
        self.assertEqual(self.app.workspace.contacts.target, grounded)
        self.assertTrue(any("Short circuit!" in call.args[2] for call in labels.call_args_list))
        self.assertFalse(any("Run paused" in call.args[2] for call in labels.call_args_list))
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            self.key(pg.K_UP)
        self.assertEqual(self.app.workspace.contacts.target, target)
        lines = [call.args[2] for call in labels.call_args_list]
        self.assertIn("Click Top − 26   •   Short circuit! + to −", lines)
        self.assertIn("Enter Top + 26", lines)
        self.assertIn("Finish the wire or press Esc", g.input_message)
        self.move(self.ui.project(board.point(target)))
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            self.frame(.04)
        self.assertTrue(any(g.input_message == call.args[2] for call in labels.call_args_list))
        self.key(pg.K_RETURN)
        wire = normalized_wire(source, target)
        self.assertIn(wire, g.wires)
        self.assertEqual(len(g.past), len(initial[1]) + 1)
        before = g.snapshot()
        self.key(pg.K_w)
        self.key(pg.K_RETURN, delay=.06)
        self.assertEqual(g.mode, "flow")
        self.key(pg.K_SPACE)
        self.assertEqual((g.mode, g.snapshot()), ("play", before))

    def test_steady_wide_check_lists_split_lamps_below_the_board(self):
        g = self.g
        g.begin(4)
        self.frame()
        for i, spot in enumerate((1, 4, 2, 10)):
            if i == 2:
                self.use(board_pages.ADD.center)
            if self.ui.drawer != "parts":
                self.click(ui.PARTS.center)
            self.use(board.card(g, i).center)
            self.use(board.block(spot).center)
            self.assertIsNotNone(g.slots[i])
        for wire in build(g.pins, "+ A1 A2, K1 R2, K2 T2, - R1 T1", alternate=True):
            for h in wire:
                if g.page != h[1]:
                    self.use((board_pages.NEXT if g.page < h[1] else board_pages.PREVIOUS).center)
                self.use(board.point(h))
            self.assertIn(wire, g.wires)
        self.assertEqual(g.circuit.lit, {"A1", "A2"})
        self.assertEqual(g.rating, 3)
        if g.page:
            self.use(board_pages.PREVIOUS.center)
        before = g.snapshot(), g.hints, g.best.copy()
        expected = "Lit · Red LED A1 (Board 1) · Green LED A2 (Board 2)"
        for reduced, docked in ((True, False), (True, True), (False, False)):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = reduced
            if self.ui.panels != docked:
                self.key(pg.K_F2)
            self.key(pg.K_RETURN, delay=.06)
            self.assertEqual(g.mode, "flow")
            with patch.object(board_text, "show", wraps=board_text.show) as text:
                self.frame(.07)
            notes = [call for call in text.call_args_list if call.args[2] == expected]
            self.assertEqual(len(notes), int(reduced and not docked))
            if notes:
                rect = pg.Rect(notes[0].args[1])
                self.assertGreaterEqual(rect.top, ui.LARGE.bottom)
                self.assertLessEqual(rect.right, ui.PRIMARY.left)
                self.assertEqual(g.page, 0)
                self.frame(2.22)
                self.assertEqual(g.mode, "flow")
            self.key(pg.K_ESCAPE)
            self.assertEqual(g.mode, "play")
            self.assertEqual((g.snapshot(), g.hints, g.best), before)
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        self.key(pg.K_RETURN, delay=.06)
        self.assertEqual(g.mode, "flow")
        self.click(ui.PRIMARY.center, delay=.12)
        self.assertEqual(g.mode, "win")
        self.assertEqual(g.best[4], 3)

    def test_comet_trial_points_to_a_lit_remote_comet_only_for_the_current_observation(self):
        g = self.g
        g.begin(46)
        self.frame()
        button = next(i for i, part in enumerate(g.level.modules) if "A" in part.pins)
        self.click(ui.PARTS.center)
        self.use(board.card(g, button).center)
        self.use(board.block(next(board.suggested_positions(g.level.modules[button], 0))).center)
        self.use(board_pages.ADD.center)
        self.click(ui.QUICK.center)
        for wire in build(g.pins, "A D0 X2, Q0 X1, X L, K R2, - R1", alternate=True):
            for h in wire:
                if h[1] != g.page:
                    self.use((board_pages.NEXT if h[1] > g.page else board_pages.PREVIOUS).center)
                self.use(board.point(h))
        if g.page:
            self.use(board_pages.PREVIOUS.center)
        self.assertEqual(g.pins["L"][1], 1)
        self.assertFalse(g.circuit.error or g.is_lit("L"))
        self.assertNotIn("lit on B", g.trial[1])
        self.key(pg.K_1, delay=.016)
        self.assertTrue(g.is_lit("L"))
        self.assertEqual(g.trial[1], "Comet lit on B2. Use > [PgDn] to see it. Tick saves 1.")
        trial = g.trial[0]
        before = g.wires.copy(), g.bits.copy(), g.stage, g.past.copy(), g.hints
        self.use(board_pages.NEXT.center, delay=.016)
        self.assertEqual((g.page, g.trial[0]), (1, trial))
        self.assertIn("The comet is lit. Tick to save 1", g.trial[1])
        self.assertEqual((g.wires, g.bits, g.stage, g.past, g.hints), before)
        self.use(board_pages.PREVIOUS.center)

        data = next(wire for wire in g.wires if strip(g.pins["D0"]) in map(strip, wire))
        g.remove(data)
        self.assertTrue(g.circuit.error and g.is_lit("L"))
        self.assertNotIn("lit on B", g.trial[1])
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.bits["Q0"]), (1, 1))
        self.key(pg.K_1)
        self.assertTrue(g.is_lit("L"))
        self.assertNotIn("lit on B", g.trial[1])

    def test_tag_reader_trial_names_the_remote_reader_in_each_valid_phase(self):
        g = self.g
        g.begin(47)
        self.frame()
        button = next(i for i, part in enumerate(g.level.modules) if "A" in part.pins)
        self.click(ui.PARTS.center)
        self.use(board.card(g, button).center)
        slot = next(board.suggested_positions(g.level.modules[button], 0))
        self.use(board.block(slot).center)
        self.use(board_pages.ADD.center)
        self.click(ui.QUICK.center)
        self.use(board_pages.ADD.center)
        plan = "D0 P2 A, Q0 N1, N P1, L P, K R2, - R1"
        for a, b in build(g.pins, plan, alternate=True):
            for h in (a, b):
                while h[1] != g.page:
                    direction = board_pages.NEXT if h[1] > g.page else board_pages.PREVIOUS
                    self.use(direction.center)
                self.use(board.point(h))
        while g.page:
            self.use(board_pages.PREVIOUS.center)
        self.assertEqual(g.pins["L"][1], 1)
        self.assertFalse(g.circuit.error or g.is_lit("L"))
        self.assertIn("Turn A on", g.trial[1])
        self.key(pg.K_1, delay=.016)
        pulse = "Read signal on B2. Use > [PgDn] to see it. Tick saves 1."
        self.assertEqual(g.trial[1], pulse)
        self.use(board.point(g.pins["A"]))
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.bits["Q0"], g.start), (0, 0, g.pins["A"]))
        self.assertIn("Finish the wire", g.clock_instruction)
        self.assertNotEqual(g.trial[1], pulse)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.trial[1], pulse)
        self.use(board_pages.NEXT.center)
        self.assertIn("The pass is here.", g.trial[1])
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.bits["Q0"]), (1, 1))
        self.use(board_pages.NEXT.center)
        self.assertIn("Turn A off", g.trial[1])
        self.key(pg.K_1, delay=.016)
        self.assertFalse(g.is_lit("L"))
        idle = "Reader idle on B2. Use < [PgUp] to see it. Tick saves 0."
        self.assertEqual(g.trial[1], idle)

        lamp = next(wire for wire in g.wires if strip(g.pins["L"]) in map(strip, wire))
        g.remove(lamp)
        self.assertTrue(g.circuit.error)
        self.assertNotIn("Reader idle on B", g.trial[1])
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.stage, g.trial[1]), (1, idle))
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.bits["Q0"]), (2, 0))
        self.use(board_pages.PREVIOUS.center)
        self.use(board_pages.PREVIOUS.center)
        self.key(pg.K_1, delay=.016)
        self.assertTrue(g.is_lit("L"))
        self.assertEqual(g.trial[1], pulse)
        self.key(pg.K_t)
        self.assertTrue(g.ready)

    def test_duet_wide_header_names_only_lit_lamps_on_other_boards(self):
        g = self.g
        g.begin(43)
        self.frame()
        lamp = next(i for i, part in enumerate(g.level.modules) if part.pins[0] == "L0")
        self.click(ui.PARTS.center)
        self.use(board.card(g, lamp).center)
        spot = next(board.suggested_positions(g.level.modules[lamp], 0))
        self.use(board.block(spot).center)
        self.use(board_pages.ADD.center)
        self.click(ui.QUICK.center)
        self.assertEqual(tuple(g.pins[pin][1] for pin in ("L0", "L1")), (0, 1))
        for wire in build(g.pins, BUILDS[43]):
            for h in wire:
                if g.page != h[1]:
                    self.use((board_pages.NEXT if h[1] else board_pages.PREVIOUS).center)
                self.use(board.point(h))
            self.assertIn(wire, g.wires)

        def visible():
            self.move((8, 385))
            with patch.object(board_text, "show", wraps=board_text.show) as scaled, \
                    patch.object(g.c, "text", wraps=g.c.text) as ordinary:
                self.frame()
            return " ".join([str(call.args[2]) for call in scaled.call_args_list]
                            + [str(call.args[0]) for call in ordinary.call_args_list])

        self.key(pg.K_1)
        self.key(pg.K_t)
        if g.page:
            self.use(board_pages.PREVIOUS.center)
        self.assertTrue(g.is_lit("L0"))
        self.assertNotIn("lit on B", visible())
        self.use(board_pages.NEXT.center)
        self.assertIn("One note (L0) lit on B1", visible())
        self.key(pg.K_1)
        self.key(pg.K_2)
        self.key(pg.K_t)
        self.assertTrue(g.is_lit("L1"))
        self.assertNotIn("lit on B", visible())
        self.use(board_pages.PREVIOUS.center)
        self.assertIn("Two notes (L1) lit on B2", visible())
        g.remove(next(wire for wire in g.wires if g.pins["D1"] in wire))
        self.assertTrue(g.circuit.error and g.is_lit("L1"))
        self.assertNotIn("lit on B", visible())

    def test_wide_lamp_path_heading_matches_the_checked_cathode(self):
        self.begin(40)
        g = self.g
        cathode = g.pins["K"]
        _, page, column, row = cathode
        adjacent = hole(page, column - 1, row)
        old = normalized_wire(adjacent, g.pins["R1"])
        new = normalized_wire(cathode, g.pins["R1"])
        for wire in build(g.pins, BUILDS[40]):
            for h in (old if wire == new else wire):
                self.use(board.point(h))
        self.assertIn(old, g.wires)
        self.assertFalse(g.is_lit("L"))

        def visible():
            with patch.object(board_text, "show", wraps=board_text.show) as scaled, \
                    patch.object(g.c, "text", wraps=g.c.text) as ordinary:
                self.frame()
            return [call.args[2] for call in scaled.call_args_list] + [
                call.args[0] for call in ordinary.call_args_list
            ]

        self.assertIsNone(g.indication)
        self.assertIn("Check the lamp path at L.", visible())
        self.key(pg.K_RETURN)
        if g.mode == "flow":
            self.key(pg.K_SPACE)
        if self.ui.panels:
            self.key(pg.K_F2)
        self.assertEqual((g.mode, g.marked_hole, g.indication[0]), ("play", cathode, board.point(cathode)))
        self.assertIn("Check the lamp path at K.", visible())
        self.assertIn("Connect K through its own resistor to the top − rail.", visible())
        self.assertEqual((g.bits, g.stage), ({"A": 0, "Q0": 0}, 0))

        for h in old:
            self.use(board.point(h))
        self.assertEqual(g.selected, old)
        self.use(WIRE_ENDS[old.index(adjacent)].center)
        self.use(board.point(cathode))
        self.assertIn(new, g.wires)
        self.assertNotIn(old, g.wires)
        self.assertFalse(g.circuit.error)
        self.assertFalse(g.is_lit("L"))

    def test_wide_check_reports_the_actual_lamp_only_after_the_trace_finishes(self):
        area = pg.Rect(40, 737, 861, 38)
        g = self.g
        for reduced in (False, True):
            with self.subTest(reduced=reduced):
                self.app.settings["reduced_motion"] = g.c.reduced_motion = reduced
                if self.ui.panels:
                    self.key(pg.K_F2)
                self.begin(14, True)
                self.key(pg.K_1)
                for trial, status in enumerate(("ON", "OFF"), 1):
                    if trial == 2:
                        self.key(pg.K_3)
                    with patch.object(board_text, "show", wraps=board_text.show) as draw:
                        self.key(pg.K_RETURN, delay=.06)
                    self.assertEqual(g.mode, "flow")
                    early = [call.args[2] for call in draw.call_args_list if pg.Rect(call.args[1]) == area]
                    if reduced:
                        self.assertEqual(early, [f"Signpost L {status} (Board 1)"])
                    else:
                        self.assertEqual(early, [])
                        with patch.object(board_text, "show", wraps=board_text.show) as draw:
                            self.frame(g.flow_duration)
                        result = [call.args[2] for call in draw.call_args_list if pg.Rect(call.args[1]) == area]
                        self.assertEqual(result, [f"Signpost L {status} (Board 1)"])
                    self.key(pg.K_SPACE)
                    self.assertEqual((g.mode, g.stage), ("play", trial))
                for pin in ("O", "L"):
                    self.use(board.point(g.pins[pin]))
                self.key(pg.K_DELETE)
                self.assertTrue(g.circuit.error)
                with patch.object(board_text, "show", wraps=board_text.show) as draw:
                    self.key(pg.K_RETURN, delay=.05)
                    self.assertEqual(g.mode, "flow")
                    if not reduced:
                        self.frame(g.flow_duration)
                self.assertFalse(any(pg.Rect(call.args[1]) == area for call in draw.call_args_list))
                self.key(pg.K_SPACE)
                self.assertTrue(g.alert and g.indication)
                self.assertIn(g.circuit.error, g.message)

    def test_tide_sensor_guides_black_to_a_reachable_equivalent_supply(self):
        self.begin(22)
        g = self.g
        for pin, slot in (("R1", (1, 8, 1)), ("S1", (1, 16, 1)), ("M", (1, 25, 8))):
            part = next(i for i, m in enumerate(g.level.modules) if pin in m.pins)
            g.slots[part] = slot
        g.pages = 2
        g.update()
        g.wires = dict.fromkeys(build(g.pins, BUILDS[22]), "Auto")
        g.update()
        g.set_page(1)
        self.frame()
        self.assertFalse(g.circuit.error)
        self.key(pg.K_m)
        red = g.pins["M"]
        self.use(board.point(red))
        cue = g.meter_instruction()
        self.assertIn("Touch the black probe to +5 V at B2 /", cue.text)
        self.assertIsNone(cue.control)
        self.assertEqual(cue.contact[1], 1)
        self.assertEqual(g.circuit.net(cue.contact), g.circuit.nodes["+"])
        contact = cue.contact
        instruction = f"Place black at {board.address(contact)} (+5 V)."
        with patch.object(board_text, "show", wraps=board_text.show) as captions:
            self.frame(.05)
        header = pg.Rect(128, 29, 532, 35)
        visible = [call.args[2] for call in captions.call_args_list if pg.Rect(call.args[1]) == header]
        self.assertEqual(visible, [instruction])

        wrong = hole(1, 3, 6)
        self.use(board.point(wrong))
        self.assertEqual((g.tips, g.open_tips, g.measured), ([red, wrong], (1,), 0))
        self.assertIn("OPEN", g.meter_instruction().text)
        self.use(MOVE_TIP[1].center)
        self.assertEqual(g.moving_tip, 1)
        self.assertEqual(g.meter_instruction().contact, contact)
        with patch.object(board_text, "show", wraps=board_text.show) as captions:
            self.frame(.05)
        visible = [call.args[2] for call in captions.call_args_list if pg.Rect(call.args[1]) == header]
        self.assertEqual(visible, [f"Last reading   •   OPEN   •   Black to +5 V at {board.address(contact)}."])
        self.use(board.point(contact))
        self.assertEqual((g.tips, g.measured, g.hints, g.page), ([red, contact], 1, 0, 1))
        self.assertAlmostEqual(g.manual_reading[0], -4)

    def test_flag_match_wide_header_distinguishes_flag_inputs_from_the_output(self):
        self.begin(34, wired=True)
        g = self.g
        area = pg.Rect(474, 4, 300, 23)
        states = (
            ((0, 0, 1), "A/B down · C Watch · Flags on", True),
            ((1, 1, 0), "A/B up · C Away · Flags off", False),
            ((0, 1, 1), "A down B up · C Watch · Flags off", False),
        )
        for bits, expected, lit in states:
            for name, bit, key in zip("ABC", bits, (pg.K_1, pg.K_2, pg.K_3), strict=True):
                if g.bits[name] != bit:
                    self.key(key)
            with patch.object(board_text, "show", wraps=board_text.show) as draw:
                self.frame(.05)
            labels = [call.args[2] for call in draw.call_args_list if pg.Rect(call.args[1]) == area]
            self.assertEqual(labels, [expected])
            size, rows, _, _ = board_text.layout(expected, area.w, area.h, 20, 1)
            self.assertGreaterEqual(size, 18)
            self.assertEqual(rows, (expected,))
            self.assertEqual(g.is_lit("L"), lit)
        g.remove(next(wire for wire in g.wires if g.pins["L"] in wire))
        with patch.object(board_text, "show", wraps=board_text.show) as draw:
            self.frame(.05)
        self.assertFalse(any(pg.Rect(call.args[1]) == area for call in draw.call_args_list))
        self.assertEqual(g.live.actual, "?")

    def test_checklist_accepts_the_displayed_action_on_the_first_click(self):
        self.begin(7, True)
        toggle = self.ui.project((983, 532))
        self.click(ui.TASKS.center)
        self.click(toggle, delay=.04)
        self.assertIsNone(self.ui.drawer)
        self.assertEqual(self.g.bits["A"], 1)
        self.assertFalse(self.g.is_lit("L"))
        self.begin(44, True)
        tick = self.ui.project((1141, 532))
        self.click(ui.TASKS.center)
        self.click(toggle)
        self.click(ui.TASKS.center)
        self.click(tick)
        self.assertEqual((self.g.stage, self.g.bits["Q0"]), (1, 1))
        self.begin(1, True)
        self.click(ui.TASKS.center)
        self.click(ui.PRIMARY.center, delay=.04)
        self.assertEqual(self.g.mode, "flow")

    def test_hint_price_precedes_purchase_and_saved_pages_stay_in_tasks(self):
        self.begin(20)
        g = self.g
        self.click(ui.EXTRA.center, delay=.02)
        self.assertEqual(self.ui.drawer, "tasks")
        self.assertEqual(g.hints, 0)
        self.assertIsNone(g.hint_visit)
        # A click aimed at a contact while the drawer unfolds cannot spend a star.
        self.use(ui.HELP_BUTTON.center)
        self.assertEqual(g.hints, 0)
        self.assertIsNone(g.hint_visit)
        if self.ui.drawer:
            self.key(pg.K_ESCAPE)
        self.click(ui.TASKS.center)
        self.use(ui.HELP_BUTTON.center, delay=.85)
        self.assertTrue(g.hint_visit.wide)
        self.assertEqual(g.hint_visit.board_source, ui.LARGE)
        self.assertEqual(g.hint_visit.board_bounds.size, ui.LARGE.size)
        self.assertGreater(g.hint_visit.bubble.top - 6, g.hint_visit.board_bounds.bottom)
        self.assertEqual(g.drafts.boards[20]["hints"], 1)
        self.key(pg.K_ESCAPE, delay=.7)
        self.click(ui.EXTRA.center)
        self.use(ui.HELP_BUTTON.center, delay=.85)
        visit = g.hint_visit
        self.assertEqual((len(visit.lines), g.hints), (5, 2))
        self.key(pg.K_p)
        self.assertTrue(visit.paused)
        self.key(pg.K_RIGHT, delay=.06)
        self.assertEqual((visit.previous, visit.page), (0, 1))
        self.click(visit.controls[1].center)
        self.assertEqual(visit.page, 0)
        self.key(pg.K_ESCAPE, delay=.7)
        self.click(ui.TASKS.center)
        self.use(ui.REVIEW[1].center)
        self.assertEqual(g.hint_page, 1)
        self.key(pg.K_LEFT)
        self.assertEqual(g.hint_page, 0)
        for _ in range(4):
            self.key(pg.K_RIGHT, delay=.05)
        self.assertEqual(self.ui.drawer, "tasks")
        self.assertEqual(g.speech(), visit.lines[-1])
        saved = self.player.reopen_island()
        saved.begin(20)
        self.assertTrue(saved.drafts.restore(saved))
        self.assertEqual((saved.hints, saved.hint_page, saved.speech()), (2, 4, visit.lines[-1]))

    def test_input_during_hint_exit_resumes_the_aimed_night_watch_jumper(self):
        self.begin(7)
        g, w = self.g, self.ui
        for key in (pg.K_w, pg.K_TAB, pg.K_RETURN):
            self.key(key)
        start = g.pins["A"]
        self.assertEqual(g.start, start)
        self.click(ui.TASKS.center)
        self.use(ui.HELP_BUTTON.center, delay=.83)
        visit = g.hint_visit
        self.assertIsNotNone(visit)
        before = g.snapshot(), len(g.past)
        self.key(pg.K_ESCAPE, delay=.07)
        self.key(pg.K_TAB, repeat=True, delay=.01)
        self.move((900, 364))
        self.frame(.01)
        self.assertIs(g.hint_visit, visit)
        self.key(pg.K_TAB, delay=.01)
        self.assertIsNone(g.hint_visit)
        self.assertEqual((g.start, w.contacts.target, g.hints), (start, g.pins["N1"], 1))
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.key(pg.K_RETURN, delay=.01)
        self.assertIn(normalized_wire(start, g.pins["N1"]), g.wires)
        self.assertEqual((g.hints, len(g.past)), (1, before[1] + 1))

    def test_next_task_keeps_escape_until_the_lifted_wire_is_drawn_again(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.check_next_task_escape(steady)

    def check_next_task_escape(self, steady):
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        self.begin(42, True)
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.bits["Q0"]), (1, 1))
        lead = normalized_wire(g.pins["B"], g.pins["J"])
        for end in lead:
            self.use(board.point(end))
        self.assertEqual(g.selected, lead)
        self.use(WIRE_ENDS[lead.index(g.pins["B"])].center)
        self.assertEqual((g.start, g.moving_wire), (g.pins["J"], lead))
        self.click(ui.TASKS.center)
        self.use(ui.HELP_BUTTON.center, delay=.83)
        self.assertEqual(g.hint_visit.title, "Next task")
        before = g.snapshot(), g.stage, g.bits.copy(), g.past.copy(), g.future.copy(), g.drafts.path.read_bytes()

        self.player.click(g.hint_visit.controls[2].center)
        self.player.meter_key(pg.K_ESCAPE)
        self.assertIsNone(g.hint_visit)
        self.player.meter_key(pg.K_ESCAPE)
        self.assertEqual((g.start, g.moving_wire), (g.pins["J"], lead))
        self.frame(0)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.start, g.moving_wire, g.hints), (None, None, 0))
        self.assertIn(lead, g.wires)
        self.assertEqual(before, (g.snapshot(), g.stage, g.bits, g.past, g.future, g.drafts.path.read_bytes()))

    def test_free_visit_keeps_the_current_task_and_absorbs_a_double_click_on_got_it(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.check_free_visit(steady)

    def check_free_visit(self, steady):
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        self.begin(44, True)
        self.use((985, 532))
        self.move(self.ui.project(board.point(g.pins["Q0"])))
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=3))
        self.frame()
        before = g.snapshot(), g.view.crop.copy(), g.bits.copy(), g.stage, g.message, g.drafts.path.read_bytes()
        self.click(ui.EXTRA.center, delay=.83)
        self.assertEqual(g.hint_visit.paused, steady)
        self.assertEqual(g.hint_visit.title, "Next task")
        self.key(pg.K_t)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        close = g.hint_visit.controls[2].center
        self.assertTrue(ui.PRIMARY.collidepoint(close))
        self.click(close, delay=.01)
        self.assertEqual(g.hint_visit is None, steady)
        for _ in range(2):
            self.click(close, delay=.01)
        self.assertIsNone(g.hint_visit)
        self.assertIsNone(g.c.press_point)
        self.assertEqual(before, (g.snapshot(), g.view.crop, g.bits, g.stage, g.message, g.drafts.path.read_bytes()))
        self.assertEqual(g.hints, 0)
        self.assertFalse(self.ui.panels)
        self.use((1141, 532), delay=.01)
        self.assertEqual(g.bits["Q0"], 1)

    def test_advice_preserves_the_marked_pier_wire_and_its_saved_diagnosis(self):
        g = self.g
        g.begin(22)
        g.start_repair()
        self.frame()
        self.key(pg.K_RETURN)
        self.frame(12)
        self.frame()
        self.assertIsNotNone(g.wire_marker)
        before = g.wire_marker, g.marked_end, g.view.crop.copy(), g.snapshot()
        self.click(ui.TASKS.center)
        self.use(ui.HELP_BUTTON.center, delay=.82)
        self.assertTrue(g.hint_visit.wide)
        self.key(pg.K_ESCAPE, delay=.72)
        self.click(ui.TASKS.center)
        self.use(ui.REVIEW[0].center)
        self.assertEqual((g.hints, g.shown_hint), (1, 0))
        self.assertEqual(before, (g.wire_marker, g.marked_end, g.view.crop, g.snapshot()))
        self.assertTrue(g.drafts.boards[22]["pier_check"])
        self.assertFalse(self.ui.panels)

    def test_swapping_crossed_lamps_previews_and_replaces_both_leads_at_full_width(self):
        self.begin(13, True)
        g = self.g
        for a, b in (("X", "L0"), ("P", "L1")):
            g.remove(normalized_wire(g.pins[a], g.pins[b]))
        self.frame()
        for pin in ("X", "L1", "P", "L0"):
            self.use(board.point(g.pins[pin]))
        self.key(pg.K_RETURN)
        self.frame(12)
        self.frame()
        self.assertFalse(self.ui.panels)
        self.use((640, 692))
        self.assertEqual(g.live.actual, "10")
        self.use(g.case_wire_button.center)
        self.use(WIRE_ENDS[g.selected.index(g.pins["L1"])].center)
        swap = self.ui.project(g.case_wire_button.center)
        self.assertTrue(ui.QUICK.collidepoint(swap))
        before = g.snapshot()
        self.move(swap)
        self.frame(.13)
        self.assertIsNotNone(g.preview_swap)
        self.assertEqual(before, g.snapshot())
        self.click(swap, delay=.04)
        self.assertEqual((g.live.actual, len(g.motion.paths), len(g.motion.retracting)), ("01", 2, 2))
        self.key(pg.K_z, delay=.04, mod=pg.KMOD_CTRL)
        self.assertEqual(before, g.snapshot())
        self.key(pg.K_y, delay=.04, mod=pg.KMOD_CTRL)
        self.assertEqual(g.live.actual, "01")
        self.assertFalse(self.ui.panels)

    def test_failed_draft_keeps_the_drawer_and_retries_without_dropping_a_wire(self):
        self.begin(1)
        g, app = self.g, self.app
        original = g.drafts.path.read_bytes()
        with patch("battery_quest.island.island_drafts.write_progress", return_value=False):
            for pin in ("A", "R1", "K"):
                self.use(board.point(g.pins[pin]))
            self.assertTrue(g.drafts.error)
            self.assertEqual(g.start, g.pins["K"])
            self.assertIsNotNone(self.ui.save_status.rect)
            self.click(ui.TASKS.center)
            before = g.snapshot(), g.view.crop.copy(), g.start, len(g.past)
            scene = pg.image.tobytes(g.c.screen, "RGB")
            app.event(pg.event.Event(pg.QUIT))
            self.frame()
            self.assertTrue(app.quit_open)
            self.assertEqual(scene, pg.image.tobytes(app.quit_prompt.scene, "RGB"))
            self.assertEqual(self.ui.drawer, "tasks")
            self.key(pg.K_END)
            self.key(pg.K_SPACE)
            self.assertEqual(app.quit_prompt.failed, ("Campaign",))
            self.assertEqual(g.drafts.path.read_bytes(), original)
            self.click((450, 434), delay=.02)
            self.click((450, 434), delay=.03)
            self.assertFalse(app.quit_open)
            self.assertEqual(self.ui.drawer, "tasks")
            self.key(pg.K_ESCAPE)
            self.assertIsNone(self.ui.drawer)
            self.assertEqual(before, (g.snapshot(), g.view.crop, g.start, len(g.past)))
        self.key(pg.K_s, mod=pg.KMOD_CTRL, delay=.03)
        self.assertFalse(g.drafts.error or app.pending_quit_saves())
        self.assertNotEqual(original, g.drafts.path.read_bytes())
        self.assertEqual(before, (g.snapshot(), g.view.crop, g.start, len(g.past)))
        restored = self.player.reopen_island()
        restored.begin(1)
        self.assertTrue(restored.drafts.restore(restored))
        self.assertEqual(restored.wires, g.wires)

    def test_quit_during_a_physical_drag_cannot_drop_a_part_on_return(self):
        g = self.g
        g.begin(1)
        self.frame()
        with patch("battery_quest.island.island_drafts.write_progress", return_value=False):
            self.click(ui.PARTS.center)
            self.use(board.card(g, 0).center)
            self.use(board.block(1).center)
            self.assertTrue(g.drafts.error)
            dest = self.ui.project(board.block(11).center)
            before = g.snapshot()
            self.click(ui.PARTS.center)
            self.press(self.ui.project(board.card(g, 1).center))
            self.move(dest, (1, 0, 0))
            self.frame(.04)
            self.assertIsNotNone(g.drag)
            self.app.event(pg.event.Event(pg.QUIT))
            self.frame()
            self.assertTrue(self.app.quit_open)
            self.key(pg.K_ESCAPE)
            self.release(dest)
            self.frame()
            self.assertIsNone(g.drag)
            self.assertIsNone(g.moving)
            self.assertEqual(g.snapshot(), before)
            self.assertEqual(g.slots, [1, None])
        self.click(self.ui.save_status.rect.center)
        self.assertFalse(g.drafts.error)

    def test_ctrl_s_and_retry_use_the_live_logic_board_without_changing_a_probe(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        with patch("battery_quest.sandbox.sandbox_save.save", side_effect=PermissionError):
            self.click(ui.QUICK.center)
            self.assertTrue(g.unsaved_edits)
            self.assertEqual(g.manual_reading, "5.00 V")
            before = g.snapshot(), g.tips.copy(), g.manual_reading
            self.key(pg.K_s, mod=pg.KMOD_CTRL)
            self.assertTrue(g.unsaved_edits)
            self.key(pg.K_F2)
            self.assertTrue(self.ui.panels)
        self.click(self.ui.save_status.rect.center)
        self.assertTrue(g.path.exists())
        self.assertFalse(g.unsaved_edits)
        self.assertEqual(before, (g.snapshot(), g.tips, g.manual_reading))
        self.assertTrue(self.ui.panels)

    def test_settings_pause_keeps_a_loose_wire_zoom_and_the_same_drawer(self):
        self.begin(1)
        g, app = self.g, self.app
        self.move(self.ui.project(board.point(g.pins["A"])))
        app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=1))
        self.frame()
        self.use(g.view.screen(board.point(g.pins["A"])))
        self.click(ui.TOOLS.center)
        before = g.snapshot(), g.start, g.view.crop.copy(), g.drafts.path.read_bytes()
        self.click(ui.OPTIONS.center)
        self.assertTrue(app.settings_open)
        self.assertIsNotNone(app.settings_scene)
        age = g.time
        self.key(pg.K_SPACE)
        self.assertTrue(g.c.reduced_motion)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.time, age)
        self.key(pg.K_F10)
        self.assertFalse(app.settings_open)
        self.assertEqual(self.ui.drawer, "tools")
        self.key(pg.K_ESCAPE)
        self.key(pg.K_F10)
        self.assertTrue(app.settings_open)
        self.key(pg.K_SPACE)
        self.key(pg.K_ESCAPE)
        self.assertFalse(g.c.reduced_motion)
        self.assertFalse(self.ui.panels)
        self.assertEqual(before, (g.snapshot(), g.start, g.view.crop, g.drafts.path.read_bytes()))

    def test_closed_settings_cover_keeps_aim_and_the_held_wire_until_redraw(self):
        self.begin(3)
        g, app, w = self.g, self.app, self.ui
        start, aimed = hole(0, 18, 2), hole(0, 25, 3)
        covered = tuple(w.project(board.point(h)) for h in (aimed, hole(0, 27, 4)))
        exposed = hole(0, 20, 8)
        for dismiss_with_mouse in (True, False):
            with self.subTest(dismiss_with_mouse=dismiss_with_mouse):
                target = aimed if dismiss_with_mouse else exposed
                self.use(board.point(start))
                self.move(w.project(board.point(target)))
                self.key(pg.K_w)
                self.assertEqual((g.start, w.contacts.target), (start, target))
                before = g.snapshot(), len(g.past), g.view.crop.copy(), g.drafts.path.read_bytes()
                self.key(pg.K_F10)
                self.key(pg.K_SPACE)
                self.assertEqual(g.c.reduced_motion, dismiss_with_mouse)
                if dismiss_with_mouse:
                    self.press((1187, 140))
                    self.release((1187, 140))
                else:
                    self.player.meter_key(pg.K_ESCAPE)
                self.assertFalse(app.settings_open)
                for pos in covered:
                    self.press(pos)
                    self.release(pos)
                if dismiss_with_mouse:
                    self.player.meter_key(pg.K_KP_ENTER)
                self.assertEqual((g.start, w.contacts.target), (start, target))
                self.assertEqual((g.snapshot(), len(g.past), g.view.crop, g.drafts.path.read_bytes()), before)

                if dismiss_with_mouse:
                    self.frame(.018)
                self.player.meter_key(pg.K_RETURN)
                self.assertIn(normalized_wire(start, target), g.wires)
                self.assertEqual((g.start, len(g.past)), (None, before[1] + 1))
                self.key(pg.K_z, mod=pg.KMOD_CTRL)

    def test_settings_return_keeps_the_old_board_inert_after_a_queued_page_turn(self):
        self.begin(3)
        g, app, w = self.g, self.app, self.ui
        self.use(board_pages.ADD.center)
        self.use(board_pages.PREVIOUS.center)
        source, visible, destination = hole(0, 18, 2), hole(0, 12, 8), hole(1, 12, 8)
        self.use(board.point(source))
        self.assertEqual((g.page, g.start), (0, source))
        wires, depth = g.wires.copy(), len(g.past)
        point, turn = w.project(board.point(visible)), w.project(board_pages.NEXT.center)
        self.press(turn)
        self.release(turn)
        self.player.meter_key(pg.K_F10)
        self.frame(.25)
        self.assertTrue(app.settings_open)
        self.assertEqual(g.page, 1)
        self.player.meter_key(pg.K_ESCAPE)
        self.press(point)
        self.release(point)
        self.assertEqual((g.wires, g.start, len(g.past)), (wires, source, depth))

        self.frame(.018)
        self.press(point)
        self.release(point)
        self.assertIn(normalized_wire(source, destination), g.wires)
        self.assertEqual(len(g.past), depth + 1)

    def test_cancel_new_build_cannot_connect_a_wire_under_the_button(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.click(ui.QUICK.center)
        self.key(pg.K_m)
        self.use(board.point(hole(0, 8, 8)))
        before = g.snapshot(), g.start, g.path.read_bytes()
        exposed = self.ui.project(board.point(hole(0, 15, 7)))
        for reduced in (False, True):
            g.c.reduced_motion = reduced
            self.click(ui.TOOLS.center)
            self.use((841, 35))
            self.assertEqual(g.mode, "reset")
            self.click(exposed, delay=.02)
            self.click(exposed, delay=.02)
            self.assertEqual(g.mode, "play")
            self.assertEqual(before, (g.snapshot(), g.start, g.path.read_bytes()))
        # A different destination is usable immediately, even in steady mode.
        self.use(board.point(hole(0, 16, 7)), delay=.02)
        self.assertIsNone(g.start)
        self.assertEqual(len(g.wires), len(before[0]["wires"]) + 1)

    def test_rapid_restart_toggles_never_discard_the_saved_build(self):
        self.begin(1, True)
        g = self.g
        g.best[0] = 0
        g.show_map()
        self.frame()
        draft = g.drafts.path.read_bytes()
        self.click((1110, 714))
        self.assertTrue(g.confirm_restart)
        self.click((1110, 714), delay=.025)
        self.assertFalse(g.confirm_restart)
        self.click((1110, 714), delay=.025)
        self.assertTrue(g.confirm_restart)
        self.assertEqual(g.drafts.path.read_bytes(), draft)
        self.click((1110, 714), delay=.025)
        self.assertFalse(g.confirm_restart)
        self.click((1110, 642))
        self.assertEqual(g.entry.verb, "Resume")
        self.assertEqual(g.drafts.path.read_bytes(), draft)

    def test_empty_redo_keeps_the_selected_wire_and_shows_why_nothing_changed(self):
        g = self.g
        g.begin(3)
        self.frame()
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.input_message, "Nothing to undo.")
        self.assertFalse(g.past or g.future)

        self.begin(3, wired=True)
        wire = normalized_wire(g.pins["S2"], g.pins["A"])
        for end in wire:
            self.use(board.point(end))
        self.click(ui.COLOR.center)
        self.key(pg.K_6)
        self.assertEqual(g.wires[wire], "Violet")
        before = g.snapshot(), g.past.copy(), g.selected
        self.assertEqual(g.selected, wire)

        for docked in (False, True):
            with self.subTest(docked=docked):
                if docked:
                    self.key(pg.K_F2)
                    self.use((139, 642))
                else:
                    self.key(pg.K_y, mod=pg.KMOD_CTRL)
                with patch.object(board_text, "show", wraps=board_text.show) as labels:
                    self.frame(0)
                self.assertTrue(any(call.args[2] == "Nothing to redo." for call in labels.call_args_list))
                self.assertEqual((g.snapshot(), g.past, g.selected), before)
                self.assertFalse(g.future)

        self.use((56, 642))
        self.assertIsNone(g.input_message)
        self.assertEqual(g.wires[wire], "Auto")

    def test_cross_board_undo_redo_and_color_change_with_a_selected_wire(self):
        self.begin(7)
        g = self.g
        a, b = hole(0, 0, 1), hole(1, 29, 9)
        lead = normalized_wire(a, b)
        self.use(board.point(a))
        self.use((902, 642))
        self.assertEqual((g.page, g.start), (1, a))
        self.use(board.point(b))
        self.assertIn(lead, g.wires)
        self.use(board.point(b))
        self.use((752, 642))
        self.use(board.point(a))
        self.assertEqual(g.selected, lead)
        self.click(ui.COLOR.center)
        self.use((463, 642))
        self.assertEqual(g.wires[lead], "Red")
        self.use((52, 642))
        self.assertEqual(g.wires[lead], "Auto")
        self.use((132, 642))
        self.assertEqual(g.wires[lead], "Red")

    def test_clock_pauses_during_a_repair_and_both_chips_keep_their_bits(self):
        self.begin(44, True)
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.assertEqual((g.memory_value(g.bits), g.memory_value(g.next_memory)), (1, 3))
        g.remove(next(w for w in g.wires if g.pins["D1"] in w))
        self.frame()
        before = dict(g.bits), len(g.past), g.stage
        tick = self.ui.project((1141, 532))
        self.click(ui.TASKS.center)
        self.click(tick, delay=.04)
        self.assertFalse(self.ui.drawer or self.ui.panels)
        self.assertIsNone(g.tick_at)
        self.assertEqual(g.repair_socket, g.pins["D1"])
        stopped = g.blocked_tick_at
        self.key(pg.K_t, repeat=True)
        self.key(pg.K_t, mod=pg.KMOD_CTRL)
        self.assertEqual(g.blocked_tick_at, stopped)
        self.key(pg.K_t)
        self.assertGreater(g.blocked_tick_at, stopped)
        self.use(g.case_wire_button.center, delay=.02)
        self.assertEqual(g.start, g.pins["D1"])
        self.click(tick)
        self.key(pg.K_t)
        self.assertEqual(g.start, g.pins["D1"])
        self.assertEqual((g.bits, len(g.past), g.stage), before)
        self.use(board.point(g.pins["Q0"]))
        self.assertFalse(g.circuit.error or self.ui.panels)
        self.assertIsNone(g.blocked_tick_at)
        self.key(pg.K_t, delay=.02)
        self.assertEqual((g.tick_from, g.memory_value(g.bits)), (1, 3))
        self.key(pg.K_t, delay=.02)
        self.assertEqual((g.tick_from, g.memory_value(g.bits)), (3, 3))

    def test_orbit_forecast_finds_the_lamp_the_player_saw_before_a_queued_tick(self):
        self.begin(49, True)
        g = self.g
        before = g.wires.copy(), len(g.past), g.hints
        with patch.object(ui.board_text, "show", wraps=ui.board_text.show) as render:
            self.frame()
        messages = [call.args[2] for call in render.call_args_list]
        self.assertIn("Tick [T] lights the orbiter. Next pair 01.", messages)
        self.assertTrue(ui.FORECAST.collidepoint(self.ui.project(FLIGHT.center)))
        self.assertFalse(g.is_lit("L0"))

        self.player.meter_key(pg.K_t)
        self.assertEqual((g.live.actual[:2], g.stage), ("01", 1))
        self.press(ui.FORECAST.center)
        self.release(ui.FORECAST.center)
        self.frame()
        self.assertEqual(g.level.modules[g.view.framed].pins[0], "L0")
        self.assertTrue(g.is_lit("L0"))
        self.assertFalse(g.is_lit("L1"))

        self.use((829, 694))
        self.move(ui.FORECAST.center)
        self.frame()
        self.key(pg.K_f)
        part = g.level.modules[g.view.framed]
        self.assertEqual(part.pins[0], "L1")
        for pin in part.pins:
            self.assertTrue(g.view.crop.collidepoint(board.point(g.pins[pin])))
        self.assertEqual((g.live.actual[:2], g.stage), ("01", 1))
        self.assertFalse(self.ui.panels)
        for pair in ("11", "10", "00"):
            self.key(pg.K_t)
            self.assertEqual(g.live.actual[:2], pair)
        self.assertTrue(g.ready)
        self.assertEqual((g.wires, len(g.past), g.hints, g.rating), (*before, 3))

    def test_active_aim_follows_the_painted_forecast_after_a_queued_tick(self):
        for panels in (False, True):
            with self.subTest(panels=panels):
                self.begin(49, True)
                g, w = self.g, self.ui
                if panels:
                    self.key(pg.K_F2)
                start = hole(0, 0, 0)
                self.move(w.project(board.point(start)))
                self.key(pg.K_w)
                forecast = w.project(FLIGHT.center)
                self.assertEqual(w.contacts.target, start)
                before = g.snapshot(), g.hints, len(g.past)
                self.player.meter_key(pg.K_t)
                self.assertEqual((g.memory_value(g.bits), g.stage), (1, 1))
                self.press(forecast)
                self.release(forecast)
                self.frame(.04)
                target = g.pins["L0"]
                self.assertEqual(w.contacts.target, target)
                self.assertTrue(g.view.crop.collidepoint(board.point(target)))
                self.assertEqual((g.snapshot(), g.hints, len(g.past)), before)
                self.assertEqual((g.memory_value(g.bits), g.stage), (1, 1))

    def test_orbit_forecast_moves_keyboard_aim_and_keeps_a_loose_jumper(self):
        for panels in (False, True):
            with self.subTest(panels=panels):
                self.begin(49, True)
                g, w = self.g, self.ui
                if panels:
                    self.key(pg.K_F2)
                start = hole(0, 0, 0)
                self.move(w.project(board.point(start)))
                self.key(pg.K_w)
                self.key(pg.K_RETURN)
                self.assertEqual((g.start, w.contacts.target), (start, start))
                original = g.snapshot(), g.bits.copy(), g.stage, g.hints, len(g.past)

                self.use(FLIGHT.center)
                target = g.pins["L0"]
                self.assertEqual((g.start, w.contacts.target), (start, target))
                self.assertTrue(g.view.crop.collidepoint(board.point(target)))
                self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints, len(g.past)), original)
                self.key(pg.K_RETURN)
                self.assertIn(normalized_wire(start, target), g.wires)
                self.assertIsNone(g.start)
                self.assertEqual((g.bits, g.stage, g.hints, len(g.past)), (*original[1:-1], original[-1] + 1))

    def test_launch_forecast_traces_e_and_explains_the_reset_on_the_big_board(self):
        self.begin(50, True)
        g = self.g
        for key in (pg.K_1, pg.K_2, pg.K_t, pg.K_2, pg.K_t):
            self.key(key)
        self.assertEqual((g.stage, g.live.actual[:2]), (2, "01"))
        before = g.wires.copy(), len(g.past), g.hints
        self.key(pg.K_2, delay=.05)
        self.assertEqual((g.live.levels["E"], g.is_lit("L0"), g.next_memory["Q0"]), (0, True, 0))
        inverter = next(i for i, module in enumerate(g.level.modules) if module.enable)
        self.move(self.ui.project(board.body(g, inverter).center))
        self.frame(.05)
        with patch.object(ui.board_text, "show", wraps=ui.board_text.show) as render:
            self.frame(.48)
        self.assertEqual(g.inspected_gate, inverter)
        self.assertTrue(ui.FORECAST.collidepoint(self.ui.project(FLIGHT.center)))
        messages = [call.args[2] for call in render.call_args_list]
        self.assertIn("Turn B off [2] to resume. Tick now resets to 00.", messages)

        self.press(ui.FORECAST.center)
        self.release(ui.FORECAST.center)
        self.frame()
        self.assertEqual(board.signal_at(g, FLIGHT.center), (g.view.framed, "E"))
        self.assertFalse(self.ui.panels)
        self.assertEqual((g.live.actual[:2], g.stage), ("01", 2))
        self.use((829, 694))
        self.key(pg.K_t)
        self.assertEqual((g.live.actual[:2], g.stage), ("00", 2))
        self.key(pg.K_2)
        self.assertIn("twice", g.trial[1])
        for pair in ("01", "11", "10"):
            self.key(pg.K_t)
            self.assertEqual(g.live.actual[:2], pair)
        self.assertTrue(g.ready)
        self.assertEqual((g.wires, len(g.past), g.hints, g.rating), (*before, 3))

    def test_launch_wide_header_keeps_the_next_task_with_lit_remote_fixtures(self):
        self.begin(50)
        g = self.g
        lamps = [next(i for i, part in enumerate(g.level.modules) if pin in part.pins) for pin in ("L0", "L1")]
        for lamp in lamps:
            self.use(board.body(g, lamp).center, button=3)
        for lamp in lamps:
            self.use(board_pages.ADD.center)
            self.click(ui.PARTS.center)
            self.use(board.card(g, lamp).center)
            slot = next(board.suggested_positions(g.level.modules[lamp], g.page))
            self.use(board.block(slot).center)
        self.assertEqual(tuple(g.pins[pin][1] for pin in ("L0", "L1")), (1, 2))

        def page_to(target):
            while target != g.page:
                arrow = board_pages.PREVIOUS if target < g.page else board_pages.NEXT
                self.use(arrow.center)

        def header():
            with patch.object(board_text, "show", wraps=board_text.show) as render:
                self.frame(.02)
            return " ".join(str(call.args[2]) for call in render.call_args_list if pg.Rect(call.args[1]).y == 29)

        for a, b in build(g.pins, BUILDS[50], alternate=True):
            for h in (a, b):
                page_to(h[1])
                self.use(board.point(h))
        self.assertFalse(g.circuit.error)
        page_to(0)
        self.assertNotIn("Lit now", header())
        for key in (pg.K_1, pg.K_2, pg.K_t, pg.K_2, pg.K_t):
            self.key(key)
        self.assertEqual((g.stage, g.live.actual[:2]), (2, "01"))
        single = header()
        self.assertIn("Rocket B2", single)
        self.assertNotIn("Shuttle B3", single)
        self.assertIn("Tick again to light both beacons", single)

        self.key(pg.K_t)
        self.assertEqual((g.stage, g.live.actual[:2]), (3, "11"))
        both = header()
        self.assertIn("Rocket B2", both)
        self.assertIn("Shuttle B3", both)
        self.assertIn("Only L1 should stay lit", both)
        page_to(1)
        local = header()
        self.assertNotIn("Rocket B2", local)
        self.assertIn("Shuttle B3", local)

        page_to(0)
        self.key(pg.K_2)
        storm = header()
        self.assertIn("Rocket B2", storm)
        self.assertIn("Shuttle B3", storm)
        self.assertIn("Tick now resets to 00", storm)
        self.use(board.point(g.pins["A"]))
        self.key(pg.K_t)
        paused = header()
        self.assertIn("Clock paused", paused)
        self.assertNotIn("Lit now", paused)
        self.assertEqual((g.stage, g.live.actual[:2]), (3, "11"))
        self.key(pg.K_ESCAPE)
        interlock = next(wire for wire in g.wires if strip(g.pins["E"]) in map(strip, wire))
        g.remove(interlock)
        self.assertTrue(g.circuit.error and g.is_lit("L0") and g.is_lit("L1"))
        self.assertNotIn("Lit now", header())
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(header(), storm)
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.live.actual[:2]), (3, "00"))
        self.assertNotIn("Lit now", header())

    def test_a_storm_sample_survives_a_passing_live_row_and_a_canceled_repair(self):
        self.begin(50, True)
        g = self.g
        self.use((984, 532))
        self.use((1141, 532))
        self.assertEqual(g.memory_value(g.bits), 1)
        for pin in ("E", "T1"):
            self.use(board.point(g.pins[pin]))
        self.use((820, 694))
        for pin in ("A", "T1"):
            self.use(board.point(g.pins[pin]))
        self.use((1059, 532))
        self.key(pg.K_t)
        self.assertTrue(g.live.passed)
        self.assertEqual((g.missed_tick.inputs, g.live.inputs), ("1101", "1110"))
        before = g.snapshot(), dict(g.bits), g.hints, len(g.past)
        self.use(g.trace_tick_button.center)
        self.assertEqual((g.marked_case.pin, g.marked_case.inputs), ("T1", "1101"))
        self.assertFalse(self.ui.panels)
        self.use(g.case_wire_button.center)
        self.use(WIRE_ENDS[g.selected.index(g.pins["A"])].center)
        self.assertEqual(g.start, g.pins["T1"])
        self.key(pg.K_ESCAPE)
        self.assertFalse(self.ui.panels)
        self.assertEqual((g.marked_case.pin, g.marked_case.inputs), ("T1", "1101"))
        self.assertEqual((g.snapshot(), g.bits, g.hints, len(g.past)), before)
        self.assertEqual(g.drafts.boards[50]["tested_inputs"], "1101")

    def test_launch_trace_keeps_a_findable_interlock_target_during_the_wire_move(self):
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        g.begin(50)
        self.frame()
        nano = next(i for i, m in enumerate(g.level.modules) if m.is_controller)
        self.click(ui.PARTS.center)
        self.use(board.card(g, nano).center)
        self.use(board.block(next(board.suggested_positions(g.level.modules[nano], 0))).center)
        self.use(board_pages.ADD.center)
        self.click(ui.QUICK.center)
        self.assertFalse(g.installing)
        plan = "+ V, - G, A I, B J, P2 T2 E, L1 N1 Q1, N T1, T D0, L0 P1 Q0, P D1, K0 R2, R1 -, K1 U2, U1 -"
        for wire in build(g.pins, plan, alternate=True):
            for h in wire:
                if g.page != h[1]:
                    self.use((board_pages.NEXT if g.page < h[1] else board_pages.PREVIOUS).center)
                self.use(board.point(h))
            self.assertIn(wire, g.wires)
        self.assertFalse(g.circuit.error)
        for key in (pg.K_1, pg.K_2, pg.K_t, pg.K_2, pg.K_t):
            self.key(key)
        self.assertEqual((g.stage, g.live.actual[:2]), (2, "01"))

        target = g.pins["E"]
        correct = next(w for w in g.wires if set(map(strip, w)) == {strip(target), strip(g.pins["P2"])})
        g.remove(correct)
        held = next(h for h in correct if strip(h) == strip(g.pins["P2"]))
        _, page, column, _ = g.pins["A"]
        end = hole(page, column, 0)
        if g.page != page:
            self.use(board_pages.NEXT.center)
        for h in (end, held):
            self.use(board.point(h))
        faulty = normalized_wire(end, held)
        self.assertIn(faulty, g.wires)
        self.key(pg.K_2)
        self.key(pg.K_t)
        self.assertTrue(g.live.passed)
        self.use(g.trace_tick_button.center)
        self.assertEqual(g.marked_case.pin, "P2")
        saved = g.wires.copy(), g.bits.copy(), g.stage, g.hints, len(g.past)
        for cancel in (True, False):
            self.use(g.case_wire_button.center)
            self.use(WIRE_ENDS[faulty.index(end)].center)
            self.assertEqual((g.start, g.moving_wire, g.move_destination), (held, faulty, target))
            self.use(wire_controls.FIND_MOVE.center)
            self.assertEqual((g.page, self.ui.contacts.target, g.start), (0, target, held))
            self.assertEqual((g.wires, g.bits, g.stage, g.hints, len(g.past)), saved)
            self.key(pg.K_ESCAPE if cancel else pg.K_RETURN)
            if cancel:
                self.assertEqual((g.page, g.marked_case.pin), (1, "P2"))
                self.assertEqual((g.wires, g.bits, g.stage, g.hints, len(g.past)), saved)
        self.assertNotIn(faulty, g.wires)
        self.assertIn(normalized_wire(held, target), g.wires)
        self.assertEqual((g.stage, g.bits, g.hints, len(g.past)), (2, saved[1], 0, saved[-1] + 1))

    def test_quiet_water_names_the_destination_only_when_the_verified_end_is_held(self):
        self.begin(30)
        g = self.g
        plan = "A O2, B O1, O P2, B P1, P R2, R1 L, K -"
        for wire in build(g.pins, plan, alternate=True):
            for end in wire:
                self.use(board.point(end))
        self.key(pg.K_3)
        self.key(pg.K_RETURN, delay=.08)
        if g.mode == "flow":
            self.key(pg.K_SPACE)
        lead = g.circuit.case_wire(g.marked_case)
        self.assertEqual(lead.pin, "P1")
        initial = g.wires.copy(), len(g.past), g.hints
        destination = f"Click C at {board.address(g.pins['C'])}. P1 stays wired. Esc cancels."
        for end in (lead.hole, lead.fixed):
            self.use(g.case_wire_button.center)
            with patch.object(g.c, "text", wraps=g.c.text) as drawn, \
                    patch.object(board_text, "show", wraps=board_text.show) as fitted:
                self.use(WIRE_ENDS[lead.wire.index(end)].center)
            captions = [c.args[0] for c in drawn.call_args_list]
            captions += [c.args[2] for c in fitted.call_args_list]
            self.assertEqual(destination in captions, end == lead.fixed)
            self.assertEqual((g.wires, len(g.past), g.hints), initial)
            self.key(pg.K_ESCAPE)
            self.assertEqual((g.wires, len(g.past), g.hints), initial)
        self.assertEqual(g.marked_case.input_move.target, "C")

    def test_sos_trial_names_the_remote_saved_call_without_hiding_recovery(self):
        g = self.g
        self.begin(48)
        lamp = next(i for i, part in enumerate(g.level.modules) if "L" in part.pins)
        self.use(board.body(g, lamp).center, button=3)
        self.use(board_pages.ADD.center)
        self.click(self.ui.controls["parts"].center)
        self.use(board.card(g, lamp).center)
        self.use(board.block((1, 17, 2)).center)
        for wire in build(g.pins, "+ V, - G, A O2, Q0 L O1, O I, B J, E D0, K R2, R1 -", alternate=True):
            for h in wire:
                if h[1] != g.page:
                    self.use((board_pages.NEXT if h[1] > g.page else board_pages.PREVIOUS).center)
                self.use(board.point(h))
        self.assertEqual((g.page, g.pins["L"][1]), (0, 1))
        self.assertFalse(g.circuit.error or g.is_lit("L"))
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.bits["Q0"]), (1, 1))
        self.assertIn("SOS lit on B2. Use > [PgDn]", g.trial[1])
        self.assertIn("Turn both off, then Tick to hold", g.trial[1])
        before = g.wires.copy(), g.bits.copy(), g.stage, g.past.copy(), g.hints
        self.use(board_pages.NEXT.center, delay=.016)
        self.assertTrue(g.is_lit("L"))
        self.assertNotIn("lit on B", g.trial[1])
        self.assertEqual((g.wires, g.bits, g.stage, g.past, g.hints), before)
        self.use(board_pages.PREVIOUS.center)

        self.key(pg.K_2)
        self.assertTrue(g.is_lit("L"))
        self.assertNotIn("lit on B", g.trial[1])
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.bits["Q0"]), (1, 0))
        self.assertIn("Restore the call first", g.trial[1])
        self.assertNotIn("lit on B", g.trial[1])
        self.key(pg.K_2)
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.bits["Q0"]), (1, 1))
        data = next(wire for wire in g.wires if strip(g.pins["D0"]) in map(strip, wire))
        g.remove(data)
        self.assertTrue(g.circuit.error and g.is_lit("L"))
        self.assertNotIn("lit on B", g.trial[1])
        self.key(pg.K_z, mod=pg.KMOD_CTRL)

        self.key(pg.K_1)
        self.assertIn("Tick to keep the SOS lit", g.trial[1])
        self.key(pg.K_t)
        self.assertIn("Turn both on, then Tick to clear", g.trial[1])
        self.key(pg.K_1)
        self.key(pg.K_2)
        self.assertIn("B wins. Tick to turn it off", g.trial[1])
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.bits["Q0"], g.is_lit("L")), (3, 0, False))

    def test_rejected_clock_marks_missing_power_and_stays_still_with_reduced_motion(self):
        self.begin(42, True)
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_t)
        g.c.reduced_motion = True
        g.remove(next(w for w in g.wires if g.pins["V"] in w))
        self.frame()
        self.key(pg.K_t, delay=.04)
        self.assertIsNone(g.tick_at)
        self.assertEqual((g.bits["Q0"], g.repair_socket), (1, g.pins["V"]))
        self.assertFalse(self.ui.panels)
        area = pg.Rect(1196, 690, 52, 37)
        pause = pg.image.tobytes(g.c.screen.subsurface(area), "RGB")
        self.frame(.22)
        self.assertEqual(pg.image.tobytes(g.c.screen.subsurface(area), "RGB"), pause)
        self.use(g.case_wire_button.center)
        self.use(board.point(g.pins["+"]))
        self.assertEqual(g.next_memory, {"Q0": 0})
        self.key(pg.K_t)
        self.assertEqual((g.tick_from, g.bits["Q0"]), (1, 0))
        self.assertIsNone(g.blocked_tick_at)

    def test_radio_distinguishes_west_from_an_open_driver_and_reads_the_real_forecast(self):
        from battery_quest.island.island_check import task_list

        self.begin(radio_scanner.STOP, True)
        g = self.g
        labels, done = task_list(g)
        self.assertEqual(len(labels), len(g.trials) + 1)
        self.assertEqual(labels[done], "Scan · First change")
        self.assertEqual(radio_scanner.readings(g), (0, 0))
        self.key(pg.K_1)
        self.assertEqual(radio_scanner.readings(g), (0, 1))
        self.key(pg.K_t)
        self.assertEqual(radio_scanner.readings(g), (1, 0))
        self.assertEqual(task_list(g)[1], labels.index("Listen · Hold"))
        self.key(pg.K_2)
        self.assertEqual(radio_scanner.readings(g), (1, 1))
        self.key(pg.K_t)
        self.assertEqual(radio_scanner.readings(g), (1, 1))
        self.assertEqual(task_list(g)[1], labels.index("Scan · Resume"))
        self.key(pg.K_2)
        self.assertEqual(radio_scanner.readings(g), (1, 0))
        for end in (g.pins["Q0"], g.pins["L"]):
            self.use(board.point(end))
        self.key(pg.K_DELETE)
        self.assertEqual(g.next_memory, {"Q0": 0})
        self.assertEqual(radio_scanner.readings(g), (None, None))
        # A wrong but electrically sound path should still preview its real output.
        for end in (g.pins["A"], g.pins["L"]):
            self.use(board.point(end))
        self.assertEqual(radio_scanner.readings(g), (1, 1))
        self.key(pg.K_t)
        self.assertEqual(g.bits["Q0"], 0)
        self.assertEqual(radio_scanner.readings(g), (1, 1))
        self.assertNotEqual(g.live.actual, g.live.target)

    def test_find_follows_hidden_end_and_cancel_restores_the_saved_board(self):
        self.g.open_logic_board()
        self.frame()
        s = self.g.sandbox
        a, b = hole(0, 1, 0), hole(1, 27, 8)
        self.use(board.point(a))
        self.use((902, 643))
        self.use(board.point(b))
        lead = normalized_wire(a, b)
        self.use(board.paths(s)[lead][-1])
        self.assertEqual((s.page, s.selected), (0, lead))
        self.assertIn(tuple(board.paths(s)[lead]), s.motion.paths)
        self.move(self.ui.project(board.point(a)))
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=5))
        self.frame()
        zoom = s.view.zoom
        self.assertGreater(zoom, 2)
        before = s.snapshot(), len(s.past), s.path.read_bytes()
        self.use(FIND_END.center)
        self.assertEqual((s.page, s.located_end, s.selected, s.moving_wire), (1, b, lead, None))
        self.assertTrue(s.view.crop.collidepoint(board.point(b)))
        self.key(pg.K_TAB, repeat=True)
        self.key(pg.K_TAB, mod=pg.KMOD_CTRL)
        self.assertEqual(s.located_end, b)
        self.key(pg.K_TAB)
        self.assertEqual((s.located_end, s.page, s.view.zoom), (a, 0, zoom))
        view = s.view.crop.copy()
        self.use(WIRE_ENDS[lead.index(b)].center)
        self.assertEqual((s.page, s.start, s.moving_end), (1, a, b))
        self.key(pg.K_ESCAPE)
        self.assertEqual((s.page, s.view.zoom, s.view.crop), (0, zoom, view))
        self.assertEqual((s.snapshot(), len(s.past), s.path.read_bytes()), before)
        self.key(pg.K_m)
        for h in (a, hole(0, 2, 1)):
            self.use(s.view.screen(board.point(h)))
        self.key(pg.K_TAB)
        self.assertIsNotNone(s.moving_tip)
        self.assertEqual(s.tips[0], a)

    def test_tools_zoom_keeps_the_selected_jumper_and_found_end(self):
        self.g.open_logic_board()
        self.frame()
        s = self.g.sandbox
        a, b = hole(0, 1, 0), hole(1, 27, 8)
        self.use(board.point(a))
        self.use(board_pages.ADD.center)
        self.use(board.point(b))
        lead = normalized_wire(a, b)
        self.use(board.paths(s)[lead][-1])
        self.use(FIND_END.center)
        self.assertEqual((s.page, s.located_end, s.selected), (1, b, lead))
        before = s.snapshot(), s.past.copy(), s.future.copy(), s.path.read_bytes()

        self.key(pg.K_F2)
        self.assertTrue(self.ui.panels)
        self.assertIn("Zoom via Big board [F2].", s.selected_tip())
        self.key(pg.K_F2)
        self.assertFalse(self.ui.panels)
        self.assertNotIn("Zoom via Big board [F2].", s.selected_tip())
        self.assertEqual((s.page, s.located_end, s.selected), (1, b, lead))
        self.click(ui.TOOLS.center)
        self.frame(.5)
        self.click(self.ui.zoom_buttons(s)[0].center)
        self.frame(.5)
        self.assertEqual(s.view.zoom, 1.25)
        self.assertTrue(s.view.crop.collidepoint(board.point(b)))
        for key in (pg.K_F5, pg.K_HOME, pg.K_RETURN):
            self.player.meter_key(key)
        self.assertEqual(s.view.zoom, 1.25)
        self.frame(.5)
        self.key(pg.K_HOME)
        self.key(pg.K_RETURN)
        self.assertEqual(s.view.zoom, 1.25**2)

        self.click(ui.TOOLS.center)
        self.frame(.5)
        self.click(self.ui.zoom_buttons(s)[2].center)
        self.assertEqual((s.view.crop, s.page, s.located_end, s.selected), (board.BOARD, 1, b, lead))
        self.assertEqual((s.snapshot(), s.past, s.future, s.path.read_bytes()), before)

    def test_twin_buoys_preview_and_both_repair_steps_fit_the_big_board(self):
        self.begin(4)
        g = self.g
        for wire in build(g.pins, "+ R1, R2 A1, K1 T1, T2 A2, K2 -"):
            for h in wire:
                self.use(board.point(h))
        self.key(pg.K_RETURN)
        self.frame(12)
        self.frame()
        self.assertTrue(g.wire_marker)
        self.assertFalse(self.ui.panels)
        self.use(EXPLORE.center)
        self.assertEqual(g.mode, "paths")
        self.key(pg.K_ESCAPE)
        self.use(MOVE_MARKED[g.wire_marker.index(g.pins["T1"])].center)
        self.assertEqual(g.guided_gap, ("K1", "-"))
        self.assertIsNotNone(self.ui.project(GAP_BUTTONS[1].center))

        def gap_labels():
            with patch.object(g.c, "button", wraps=g.c.button) as drawn:
                self.frame()
            return tuple(call.args[1] for call in drawn.call_args_list if call.args[0] in GAP_BUTTONS)

        before = g.snapshot(), len(g.past), g.drafts.path.read_bytes()
        self.assertEqual((g.moving_end, g.start), (g.pins["T1"], g.pins["K1"]))
        self.assertEqual(gap_labels(), ("Stays K1", "Find blue −"))
        self.key(pg.K_x)
        self.assertEqual((g.moving_end, g.start), (g.pins["K1"], g.pins["T1"]))
        self.assertEqual(gap_labels(), ("Stays T1", "Find red +"))
        self.key(pg.K_x)
        self.assertEqual(gap_labels(), ("Stays K1", "Find blue −"))
        self.assertEqual((g.snapshot(), len(g.past), g.drafts.path.read_bytes()), before)

        self.use(board.point(g.pins["-"]))
        self.assertTrue(g.is_lit("A1") and not g.is_lit("A2"))
        self.use(board.point(g.pins["T1"]))
        self.assertIsNone(g.moving_wire)
        self.assertEqual(gap_labels(), ("Holding T1", "Find red +"))
        self.use(GAP_BUTTONS[1].center)
        self.assertGreater(g.view.zoom, 1)
        self.assertEqual(g.start, g.pins["T1"])
        self.use(g.view.screen(board.point(g.pins["+"])))
        self.assertFalse(self.ui.panels or g.circuit.error or g.hints)
        self.assertTrue(g.is_lit("A1") and g.is_lit("A2"))

    def test_marked_jumper_keeps_find_focus_after_any_cancellation(self):
        g = self.g
        g.begin(22)
        g.start_repair()
        self.frame()
        self.key(pg.K_RETURN)
        self.frame(12)
        self.frame()
        wire = g.wire_marker
        loose = next(i for i, h in enumerate(wire) if strip(h) == strip(g.pins["S2"]))
        self.use(WIRE_ENDS[1 - loose].center)
        self.assertFalse(self.ui.panels)
        before = g.snapshot(), len(g.past), g.drafts.path.read_bytes()
        for cancel in ("click", "right", "esc", "undo", "button"):
            self.use(MOVE_MARKED[loose].center, delay=.02)
            self.assertEqual((g.moving_end, g.start), (wire[loose], wire[1 - loose]))
            self.assertEqual([r.center for r, _, lift in g.motion.frames if lift], [board.point(wire[loose])])
            self.assertAlmostEqual(g.reading[0], 5 / 3)
            if cancel == "esc":
                self.key(pg.K_ESCAPE)
            elif cancel == "undo":
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
            elif cancel == "button":
                self.use((53, 640))
            else:
                self.use(board.point(wire[loose]), button=3 if cancel == "right" else 1)
            self.assertEqual((g.wire_marker, g.marked_end), (wire, wire[1 - loose]), cancel)
            self.assertEqual((g.snapshot(), len(g.past), g.drafts.path.read_bytes()), before, cancel)
            self.assertFalse(self.ui.panels)
        self.key(pg.K_TAB)
        self.assertEqual(g.marked_end, wire[loose])
        self.use(MOVE_MARKED[loose].center)
        self.use(board.point(g.pins["M"]))
        self.assertAlmostEqual(g.reading[0], 1)
        self.assertIsNone(g.wire_marker)
        self.assertEqual(len(g.past), before[1] + 1)

    def test_clear_retracts_along_previous_bends_without_stale_hit_areas(self):
        self.g.open_logic_board()
        self.frame()
        s = self.g.sandbox
        for col, row in ((1, 0), (27, 8), (25, 0), (3, 8)):
            self.use(board.point(hole(0, col, row)))
        before = s.snapshot()
        paths = board.paths(s)
        self.use(CLEAR_WIRES.center, delay=.01)
        self.assertFalse(s.wires)
        self.assertEqual(set(s.motion.retracting), set(paths.values()))
        for path in paths.values():
            self.assertIsNone(board.wire_at(s, path[1]))
        self.key(pg.K_z, delay=.02, mod=pg.KMOD_CTRL)
        self.assertEqual(s.snapshot(), before)
        self.assertFalse(s.motion.retracting)
        self.assertEqual(set(s.motion.paths), set(paths.values()))
        s.c.reduced_motion = True
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertFalse(s.wires or s.motion.retracting or s.motion.paths or s.motion.frames)

    def test_bad_drop_does_not_open_guide_or_consume_the_next_undo(self):
        self.begin(4, wired=True)
        g = self.g
        before = g.snapshot(), len(g.past)
        for pin in ("+", "R1"):
            self.use(board.point(g.pins[pin]))
        index = g.selected.index(g.pins["R1"])
        self.use(WIRE_ENDS[index].center)
        self.use(board.point(g.pins["T1"]))
        self.assertIn("already exists", g.message)
        self.assertTrue(g.moving_wire)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.use(board.point(g.pins["+"]))
        self.use(board.body(g, 0).center)
        self.assertTrue(g.alert and g.indication)
        self.assertEqual(g.start, g.pins["+"])
        self.assertFalse(self.ui.panels)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), len(g.past)), before)

    def test_cross_board_feed_preview_preserves_two_working_landings_and_undo(self):
        self.begin(26)
        g = self.g
        g.pages = 2
        remote = hole(1, 2, TOP_MINUS)
        source = hole(0, 20, TOP_MINUS)
        free = hole(0, 20, LOWER_MINUS)
        feeder = normalized_wire(remote, source)
        links = [(g.pins[a], g.pins[b]) for a, b in (("PWR", "+"), ("A", "L"), ("K", "R1"))]
        g.wires = {normalized_wire(a, b): g.ink for a, b in (*links, (g.pins["R2"], remote), feeder)}
        g.update()
        self.key(pg.K_1)
        self.assertEqual(g.live.actual, "1")
        original, history = g.snapshot(), len(g.past)

        def lift():
            g.selected = feeder
            self.use(WIRE_ENDS[feeder.index(source)].center)
            self.assertEqual(g.moving_end, source)

        lift()
        self.move(self.ui.project(board.point(free)))
        with patch.object(g.c, "text", wraps=g.c.text) as labels:
            self.frame()
        painted = " ".join(call.args[0] for call in labels.call_args_list)
        self.assertIn("B2 top − would lose its 0 V feed.", painted)
        self.assertEqual((g.snapshot(), len(g.past), g.live.actual), (original, history, "1"))
        self.key(pg.K_w)
        self.assertEqual(g.c.keyboard_contact, free)
        # A safe physical click and an unsafe aimed drop can coexist.
        safe = hole(0, 15, TOP_MINUS)
        self.move(self.ui.project(board.point(safe)))
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            self.frame()
        lines = [call.args[2] for call in labels.call_args_list]
        self.assertIn("Click Top − 16", lines)
        self.assertIn("Enter Bottom − 21   •   Cuts 0 V to B2 top −", lines)
        self.key(pg.K_RETURN)
        self.assertEqual((g.live.actual, len(g.past)), ("?", history + 1))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), g.live.actual), (original, "1"))

        g.selected = feeder
        g.move_end(feeder, remote)
        g.set_page(0)
        self.move(self.ui.project(board.point(free)))
        self.frame()
        self.key(pg.K_w)
        short = hole(0, 20, TOP_PLUS)
        self.move(self.ui.project(board.point(short)))
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            self.frame()
        lines = [call.args[2] for call in labels.call_args_list]
        self.assertIn("Click Top + 21   •   Short circuit! + to −", lines)
        self.assertIn("Enter Bottom − 21   •   Cuts 0 V to B2 top −", lines)
        # Reverse the targets. The actual click warning must survive a short on Aim.
        self.key(pg.K_ESCAPE)
        g.selected = feeder
        g.move_end(feeder, remote)
        g.set_page(0)
        self.move(self.ui.project(board.point(short)))
        self.frame()
        self.key(pg.K_w)
        self.move(self.ui.project(board.point(free)))
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            self.frame()
        lines = [call.args[2] for call in labels.call_args_list]
        self.assertIn("Click Bottom − 21   •   Cuts 0 V to B2 top −", lines)
        self.assertIn("Enter Top + 21   •   Short circuit! + to −", lines)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), len(g.past), g.live.actual), (original, history, "1"))

        for column in (15, 24):
            with self.subTest(column=column):
                safe = hole(0, column, TOP_MINUS)
                lift()
                self.assertIsNone(jumper_advice(g, safe)[0])
                self.use(board.point(safe))
                self.assertIn(normalized_wire(remote, safe), g.wires)
                self.assertEqual(g.live.actual, "1")
                self.key(pg.K_z, mod=pg.KMOD_CTRL)

    def test_feed_preview_follows_a_terminal_strip_to_a_loaded_remote_rail(self):
        for junction_page in (0, 1):
            with self.subTest(junction_page=junction_page):
                self.begin(26)
                g = self.g
                g.pages = junction_page + 2
                source = hole(0, 20, TOP_MINUS)
                spare_supply = hole(0, 15, TOP_MINUS)
                free = hole(0, 20, LOWER_MINUS)
                junction = hole(junction_page, 23, 9)
                alternate_junction = hole(junction_page, 23, 7)
                remote = hole(junction_page + 1, 6, TOP_MINUS)
                feeder = normalized_wire(source, junction)
                links = [(g.pins[a], g.pins[b]) for a, b in (("PWR", "+"), ("A", "L"), ("K", "R1"))]
                g.wires = {normalized_wire(a, b): g.ink for a, b in (
                    *links, (g.pins["R2"], remote), (remote, hole(junction_page, 23, 8)), feeder,
                )}
                g.update()
                self.key(pg.K_1)
                self.assertEqual(g.live.actual, "1")
                before = g.snapshot(), len(g.past)
                loss = f"B{junction_page + 2} top − would lose its 0 V feed."

                g.selected = feeder
                self.use(WIRE_ENDS[feeder.index(source)].center)
                self.assertIsNone(jumper_advice(g, spare_supply)[0])
                self.move(self.ui.project(board.point(free)))
                with patch.object(g.c, "text", wraps=g.c.text) as labels:
                    self.frame()
                self.assertIn(loss, " ".join(call.args[0] for call in labels.call_args_list))
                self.assertEqual((g.snapshot(), len(g.past), g.live.actual), (*before, "1"))
                self.use(board.point(free))
                self.assertEqual(g.live.actual, "?")
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual((g.snapshot(), len(g.past), g.live.actual), (*before, "1"))

                g.selected = feeder
                g.move_end(feeder, junction)
                self.frame()
                self.assertIn(loss, jumper_advice(g, free)[0])
                self.assertIn("Short circuit", jumper_advice(g, g.pins["+"])[0])
                self.assertIsNone(jumper_advice(g, alternate_junction)[0])
                self.use(board.point(alternate_junction))
                self.assertIn(normalized_wire(source, alternate_junction), g.wires)
                self.assertEqual(g.live.actual, "1")
                self.key(pg.K_z, mod=pg.KMOD_CTRL)

                g.wires[normalized_wire(spare_supply, remote)] = g.ink
                g.update()
                g.selected = feeder
                g.move_end(feeder, source)
                self.assertIsNone(g.rail_feed_loss(free))
                self.key(pg.K_ESCAPE)

    def test_same_strip_move_warns_when_the_original_signal_will_be_lost(self):
        self.begin(8, wired=True)
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_2)
        source, end = g.pins["A"], g.pins["P1"]
        same_strip = hole(source[1], source[2], 0)
        wire = normalized_wire(source, end)
        before = g.snapshot(), len(g.past)
        for h in wire:
            self.use(board.point(h))
        self.use(WIRE_ENDS[wire.index(end)].center)
        self.move(self.ui.project(board.point(same_strip)))
        with patch.object(g.c, "text", wraps=g.c.text) as labels:
            self.frame(.05)
        self.assertIn("breaks the link to P1", " ".join(call.args[0] for call in labels.call_args_list))
        self.assertTrue(g.is_lit("L"))
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.key(pg.K_w)
        self.assertEqual(g.c.keyboard_contact, same_strip)
        with patch.object(board_text, "show", wraps=board_text.show) as labels:
            self.key(pg.K_1)
        self.assertIn("A paused", g.input_message)
        self.assertTrue(any("breaks the link to P1" in call.args[2] for call in labels.call_args_list))
        self.assertEqual((g.bits["A"], g.start, g.moving_wire), (1, source, wire))
        with patch.object(g.c, "text", wraps=g.c.text) as labels, \
                patch.object(board_text, "show", wraps=board_text.show) as compact:
            self.key(pg.K_RETURN)
        visible = [call.args[0] for call in labels.call_args_list] + [call.args[2] for call in compact.call_args_list]
        self.assertIn("Link to P1 opened. Undo restores it.", visible)
        self.assertFalse(g.is_lit("L"))
        self.assertIn(normalized_wire(source, same_strip), g.wires)
        self.assertNotIn(wire, g.wires)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(g.is_lit("L"))
        self.assertEqual((g.snapshot(), len(g.past)), before)

    def test_camera_zoom_pan_and_every_visible_contact_survive_a_round_trip(self):
        self.begin(8)
        g = self.g
        for pos, col, row in board.dots():
            self.assertEqual(self.ui.locate(self.ui.project(pos)), pos, (col, row))
        pin = g.pins["P2"]
        spot = self.ui.project(board.point(pin))
        self.move(spot)
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=4))
        self.frame()
        self.assertGreater(g.view.zoom, 2.4)
        self.assertEqual(board.target_at(g, g.pointer)[0], pin)
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=spot, button=2))
        self.move((spot[0] - 48, spot[1] - 52), (0, 1, 0))
        self.key(pg.K_F2)
        self.assertFalse(self.ui.panels)
        self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=spot, button=2))
        crop = g.view.crop.copy()
        self.click(ui.GUIDE.center)
        self.assertTrue(self.ui.panels)
        self.key(pg.K_F2, repeat=True)
        self.assertTrue(self.ui.panels)
        self.key(pg.K_F2)
        self.assertEqual(crop, g.view.crop)
        self.use(g.view.screen(board.point(pin)))
        self.assertEqual(g.start, pin)
        self.key(pg.K_F2)
        self.key(pg.K_F2)
        self.assertEqual(g.start, pin)
        self.key(pg.K_ESCAPE)
        self.use((828, 694))
        self.assertEqual(g.view.crop, board.BOARD)

    def test_stationary_press_during_resize_cannot_move_a_part(self):
        self.begin(1)
        g = self.g
        before = g.snapshot(), len(g.past)
        for direction in (True, False):
            self.key(pg.K_F2, .01)
            extent = self.ui.extent
            self.assertTrue(0 < extent < 1)
            pos = self.ui.project(board.body(g, 1).center)
            self.move(pos)
            self.press(pos)
            self.frame(.35)
            self.assertIsNotNone(g.drag)
            self.assertEqual(self.ui.extent, extent)
            self.release(pos)
            self.frame(.35)
            self.assertEqual(g.moving, 1)
            self.assertEqual(self.ui.panels, direction)
            self.assertEqual(g.view.cursor, self.ui.locate(pos))
            self.assertEqual((g.snapshot(), len(g.past)), before)
            self.key(pg.K_ESCAPE)

    def test_mid_resize_pan_uses_current_frame_and_reversals_keep_the_same_contact(self):
        self.begin(1)
        g = self.g
        pos = (541, 414)
        self.move(pos)
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=4))
        for delay in (.023, .034, .061, .012):
            self.key(pg.K_F2, delay)
            self.assertEqual(g.view.cursor, self.ui.locate(pos))
            self.assertEqual(g.pointer, g.view.pointer())
        frame = self.ui.board_frame()
        before = g.view.crop.copy()
        self.press(pos, 2)
        self.move(pos, (0, 1, 0))
        self.frame(.28)
        self.assertEqual(self.ui.board_frame(), frame)
        self.assertEqual(g.view.crop, before)
        self.move((0, 0), (0, 1, 0))
        self.assertEqual(g.view.cursor, board.BOARD.topleft)
        self.release((0, 0), 2)
        self.frame()
        self.assertEqual(self.ui.board_frame(), ui.LARGE)
        self.assertIsNone(g.view.pan_button)
        self.assertFalse(g.start or g.wires)

    def test_rotation_is_interruptible_and_blocked_drops_leave_room_to_retry(self):
        self.begin(1)
        g = self.g
        before = g.snapshot(), len(g.past)
        self.press(self.ui.project(board.body(g, 1).center))
        self.frame(.02)
        self.assertTrue(any(lift and rect.contains(board.body(g, 1)) for rect, _, lift in g.motion.frames))
        self.move(self.ui.project(board.block(6).center), (1, 0, 0))
        self.key(pg.K_r, .035)
        self.assertTrue(-90 < g.motion.angle(g, True) < 0)
        self.key(pg.K_r, .02, repeat=True)
        self.key(pg.K_r, .02, mod=pg.KMOD_CTRL)
        self.key(pg.K_m, .02)
        self.assertTrue(g.vertical_placement)
        self.assertIsNone(g.tips)
        angle = g.motion.angle(g, True)
        self.key(pg.K_r, 0)
        self.assertFalse(g.vertical_placement)
        self.assertEqual(g.motion.angle(g, False), angle)
        blocked = self.ui.project(board.body(g, 0).center)
        self.release(blocked)
        self.frame(.03)
        self.assertTrue(g.alert and g.indication)
        self.assertFalse(self.ui.panels)
        self.assertTrue(any(lift and rect.contains(board.body(g, 0)) for rect, _, lift in g.motion.frames))
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.use(board.block(6).center)
        self.assertEqual(g.slots[1], 6)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), len(g.past)), before)

    def test_late_releases_never_commit_a_canceled_swap(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.key(pg.K_F2)
        self.click((800, 109))
        prior = g.snapshot(), g.path.read_bytes(), g.tips.copy(), len(g.past)
        end = board.block(2).center
        for cancel in ("leave", "right"):
            self.press(card("r680").center)
            self.move(end, (1, 0, 0))
            self.frame(.04)
            self.assertEqual(g.pending, "r680")
            if cancel == "leave":
                self.app.event(pg.event.Event(pg.WINDOWLEAVE))
                self.app.event(pg.event.Event(pg.WINDOWENTER))
            else:
                self.press(end, 3)
                self.release(end, 3)
            self.release(end)
            self.frame(.04)
            self.assertIsNone(g.moving)
            self.assertEqual((g.snapshot(), g.path.read_bytes(), g.tips, len(g.past)), prior)
            self.assertEqual(g.manual_reading, "2.50 V")

    def test_same_hole_replacements_and_history_mark_only_the_changed_resistor(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.key(pg.K_F2)
        self.click((800, 109))
        end = board.block(2).center
        tips = g.tips.copy()
        self.press(card("r680").center)
        self.move(end, (1, 0, 0))
        self.frame(.05)
        self.release(end)
        for key, reading in ((None, "1.63 V"), (pg.K_z, "2.50 V"), (pg.K_y, "1.63 V")):
            if key:
                self.player.meter_key(key, mod=pg.KMOD_CTRL)
            self.frame(.035)
            self.assertEqual(g.tips, tips)
            self.assertEqual(g.manual_reading, reading)
            self.assertEqual(g.motion.started, g.time)
            marked = [i for i in range(2) if any(rect.contains(board.body(g, i)) for rect, _, _ in g.motion.frames)]
            self.assertEqual(marked, [g.slots.index(2)])
        self.key(pg.K_F2)
        self.use(end, delay=.035)
        self.assertTrue(g.tip_warning)
        self.assertTrue(any(rect.contains(board.body(g, 0)) and lift for rect, _, lift in g.motion.frames))
        self.frame(.4)
        self.use(end, delay=.02)
        self.assertEqual(g.motion.started, g.time)
        self.assertEqual(g.tips, tips)

    def test_redo_preserves_probes_parked_by_an_unplaced_swap(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.key(pg.K_F2)
        self.click((800, 109))
        before = g.snapshot(), tuple(g.tips)
        self.click(card("r680").center)
        self.use(board.block(2).center)
        after = g.snapshot(), g.path.read_bytes()
        self.assertEqual(g.manual_reading, "1.63 V")
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), tuple(g.tips)), before)
        self.click(card("r1000").center)
        self.assertIsNone(g.tips)
        self.assertEqual((g.pending, tuple(g.parked_probes)), ("r1000", before[1]))
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), g.path.read_bytes()), after)
        self.assertIsNone(g.pending)
        self.assertIsNone(g.parked_probes)
        self.assertEqual((tuple(g.tips or ()), g.manual_reading), (before[1], "1.63 V"))

    def test_find_switch_is_available_while_the_drawbridge_switch_is_on_another_board(self):
        self.begin(3, wired=True)
        g = self.g
        self.key(pg.K_1)
        self.click(ui.PRIMARY.center, delay=.04)
        self.frame(8)
        self.assertEqual((g.switch_open, g.stage), (True, 1))
        self.use(board_pages.ADD.center)
        self.assertEqual(g.page, 1)
        self.assertIn("Choose Find switch", g.trial[1])
        before = g.wires.copy(), g.slots.copy(), g.hints, len(g.past)
        find = self.ui.project(switch_control.FIND_SWITCH.center)
        toggle = self.ui.project(switch_control.BRIDGE.center)
        self.assertIsNotNone(find)
        self.assertIsNotNone(toggle)
        self.assertNotEqual(find, toggle)

        self.click(toggle, delay=.04)
        self.assertEqual((g.page, g.switch_open, g.stage), (1, False, 1))
        self.click(toggle, delay=.04)
        self.assertEqual((g.page, g.switch_open, g.stage), (1, True, 1))
        self.click(find, delay=.04)
        self.assertEqual((g.page, g.switch_open, g.stage), (0, True, 1))
        self.assertTrue(g.switch_visible)
        self.assertIsNotNone(g.motion.destination)
        self.assertEqual((g.wires, g.slots, g.hints, len(g.past)), before)
        self.click(ui.QUICK.center)
        self.assertFalse(g.switch_open)
        self.assertTrue(g.is_lit("A"))

    def test_switch_cancels_on_right_press_and_reverses_without_a_jump(self):
        self.begin(3)
        g = self.g
        i = next(i for i, m in enumerate(g.level.modules) if m.label == "Closed switch")
        pos = self.ui.project(board.body(g, i).center)
        before = g.snapshot()
        self.press(pos)
        self.frame(.02)
        self.assertEqual(g.switch_press, i)
        self.press(pos, 3)
        self.release(pos, 3)
        self.release(pos)
        self.frame()
        self.assertEqual(g.snapshot(), before)
        self.assertFalse(g.switch_open)
        self.click(pos, delay=.02)
        self.frame(.042)
        self.assertTrue(g.switch_open)
        location = g.motion.position(g, None, g.switch_open)
        self.assertTrue(0 < location < 1)
        self.press(pos)
        self.release(pos)
        self.frame(0)
        self.assertFalse(g.switch_open)
        self.assertEqual(g.motion.position(g, None, g.switch_open), location)
        g.c.reduced_motion = True
        self.click(pos, delay=0)
        self.assertTrue(g.switch_open)
        self.assertEqual(g.motion.position(g, None, g.switch_open), 1)
        self.assertFalse(g.motion.frames or g.motion.strokes)

    def test_hovered_gate_does_not_lose_its_clock_when_using_the_live_inputs(self):
        self.begin(44, True)
        g = self.g
        i = next(i for i, m in enumerate(g.level.modules) if m.op == "XOR")
        point = self.ui.project(board.point(g.pins["X"]))
        self.move(point)
        self.frame(.05)
        self.frame(.48)
        self.assertEqual(g.inspected_gate, i)
        self.assertFalse(self.ui.diagram.collidepoint(point))
        self.use((983, 532))
        self.assertEqual(g.inspected_gate, i)
        self.assertIsNotNone(g.tick_key_target)
        self.key(pg.K_t)
        self.assertEqual((g.stage, g.bits["Q0"]), (1, 1))

    def test_probe_pair_can_be_swapped_and_edited_with_the_meter_in_view(self):
        self.begin(5, True)
        self.click(ui.EXTRA.center)
        for pin in ("M", "-"):
            self.use(board.point(self.g.pins[pin]))
        self.assertEqual(self.g.manual_reading[0], 2.5)
        self.use((342, 640))
        self.assertEqual(self.g.manual_reading[0], -2.5)
        self.click(ui.QUICK.center)
        self.assertIsNone(self.g.tips)
        self.assertEqual(self.g.reading[0], 2.5)

    def test_aurora_diagrams_reflow_around_all_the_neighboring_contacts(self):
        self.begin(50)
        g = self.g
        for i, part in enumerate(g.level.modules):
            if not (part.enable or part.op == "AND" or part.label == "D flip-flop"):
                continue
            self.move(self.ui.project(board.body(g, i).center))
            self.frame(.05)
            self.frame(.56)
            self.assertEqual(g.inspected_gate, i)
            diagram = self.ui.diagram
            self.assertIsNotNone(diagram)
            self.assertLessEqual(diagram.bottom, ui.LARGE.top)
            for pin, h in g.pins.items():
                pos = self.ui.project(board.point(h))
                self.assertFalse(diagram.inflate(46, 46).collidepoint(pos), (part, pin))
            for pad in board.RAIL_PADS.values():
                self.assertFalse(diagram.collidepoint(self.ui.project(pad.center)))

    def test_trace_uses_the_same_board_and_can_be_interrupted_or_skipped(self):
        self.begin(1, True)
        self.click(ui.PRIMARY.center, delay=.12)
        self.assertEqual(self.g.mode, "flow")
        self.assertFalse(self.ui.panels)
        self.click(ui.QUICK.center)
        self.assertEqual(self.g.mode, "play")
        self.click(ui.PRIMARY.center, delay=.1)
        self.click(ui.PRIMARY.center)
        self.assertEqual(self.g.mode, "win")
        self.assertEqual(self.g.best[1], 3)

    def test_logic_board_meter_controls_tools_and_full_library(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.assertIs(self.ui.active, g)
        self.click(ui.QUICK.center)
        self.assertEqual(g.manual_reading, "5.00 V")
        self.use(button_rect(0).center)
        self.assertEqual(g.manual_reading, "0.00 V")
        gate = next(m for m in g.level.modules if m.enable)
        self.assertEqual(len(gate.terminals), 4)
        self.assertTrue(icon_state(g, gate)[2])
        self.click((1163, 704))
        self.assertIsNone(g.tips)
        self.click(ui.GUIDE.center)
        self.assertTrue(self.ui.panels)
        self.click(self.ui.controls["guide"].center)
        self.click(ui.TOOLS.center)
        self.use((380, 35))
        self.assertEqual(g.mode, "recent")

    def test_motion_snaps_to_real_edits_and_reduced_motion_preserves_final_state(self):
        self.begin(1)
        g = self.g
        for pin in ("+", "R1"):
            self.use(board.point(g.pins[pin]), delay=.05)
        self.assertTrue(g.motion.paths and g.motion.frames)
        self.assertEqual(g.motion.paths[0], tuple(next(iter(board.wire_paths(g.level.modules, g.slots, 0, g.wires).values()))))
        self.frame(.4)
        expected = g.snapshot()
        self.use((44, 641))
        self.assertTrue(g.motion.frames)
        self.assertFalse(g.motion.paths)
        g.c.reduced_motion = True
        self.use((132, 641))
        self.assertEqual(g.snapshot(), expected)
        self.assertFalse(g.motion.frames or g.motion.paths)
        self.click(ui.TASKS.center, delay=0)
        self.assertEqual(self.ui.progress(g.c, self.ui.drawer_at), 1)
        self.key(pg.K_F2, delay=0)
        self.assertTrue(self.ui.panels)
        self.assertFalse(self.ui.drawer)
        self.assertEqual(self.ui.locate(board.BOARD.center), board.BOARD.center)
