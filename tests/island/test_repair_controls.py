"""Interactive wire repairs on the full and docked workbench."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, WHITE
from battery_quest.common.wiring import LOWER_MINUS, TOP_PLUS, WIRE_COLORS, hole, normalized_wire, strip
from battery_quest.island.island_editor import FIND_END, MOVE_MARKED, TRY_TESTED_INPUTS, WIRE_ENDS
from battery_quest.island.island_meter import tip_to_ground
from battery_quest.island.wire_controls import FIND_MOVE, OTHER_END, REMOVE_MARKED, SOCKETS
from battery_quest.sandbox.sandbox_library import RUN
from tests.island.test_board_workspace import BUILDS, BoardWindowFixture, board, build, pg, ui


class RepairControls(BoardWindowFixture):
    def check_wiring(self):
        self.key(pg.K_RETURN)
        self.frame(12)
        self.frame()

    def check_crossed_lamp_leads(self):
        self.begin(13, True)
        g = self.g
        for a, b in (("X", "L0"), ("P", "L1")):
            g.remove(normalized_wire(g.pins[a], g.pins[b]))
        self.frame()
        for pin in ("X", "L1", "P", "L0"):
            self.use(board.point(g.pins[pin]))
        self.check_wiring()

    def test_tutorial_shark_reacts_to_a_link_and_real_repair(self):
        self.begin(0)
        g = self.g
        g.dock.prepare_wiring()
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        self.frame()
        self.assertEqual(g.dock.expression(), ("idle", None))
        spare = hole(0, 16, 7)
        for h in (g.pins["+"], spare):
            self.use(board.point(h))
        self.assertEqual(g.dock.expression(), ("idle", None))
        for h in (spare, g.pins["R1"]):
            self.use(board.point(h))
        self.assertEqual(g.dock.expression(), ("linked", None))
        self.key(pg.K_F2)
        self.assertEqual(g.dock.expression(), ("linked", None))
        for pin in ("A", "K"):
            self.use(board.point(g.pins[pin]))
        self.assertEqual(g.dock.expression(), ("alert", None))
        self.check_wiring()
        self.key(pg.K_DELETE)
        self.assertEqual(g.dock.expression(), ("repaired", None))
        for pin in ("R2", "A", "K", "-"):
            self.use(board.point(g.pins[pin]))
        self.assertTrue(g.is_lit("A"))
        self.assertEqual(g.dock.expression(), ("lit", None))
        self.use(board.point(g.pins["+"]))
        self.move(self.ui.project(board.point(g.pins["-"])))
        self.frame()
        self.assertEqual(g.dock.expression(), ("alert", None))
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.dock.expression(), ("lit", None))

    def test_tutorial_part_removal_does_not_acknowledge_a_repair(self):
        self.begin(0)
        g = self.g
        g.dock.prepare_wiring()
        self.frame()
        for pin in ("R1", "R2"):
            self.use(board.point(g.pins[pin]))
        self.assertEqual(g.dock.expression()[0], "alert")
        self.use(board.body(g, 1).center, button=3)
        self.assertTrue(g.installing)
        self.assertEqual(g.dock.expression()[0], "curious")
        self.use(board.point(g.pins["+"]))
        self.move(self.ui.project(board.point(g.pins["R1"])))
        self.frame()
        self.assertEqual(g.dock.expression()[0], "curious")

    def test_tutorial_aim_short_needs_check_before_delete_can_remove_it(self):
        self.begin(0)
        g = self.g
        g.dock.prepare_wiring()
        self.frame()
        for key in (pg.K_j, pg.K_RETURN, pg.K_TAB, pg.K_RETURN):
            self.key(key)
        wire, = g.wires
        self.assertTrue(g.circuit.short)
        self.assertTrue(self.ui.contacts.target)
        self.assertIn("Esc, then Enter", g.dock.board_instruction(g.dock.next_step()))
        self.key(pg.K_DELETE)
        self.assertIn(wire, g.wires)
        self.key(pg.K_ESCAPE)
        self.player.meter_key(pg.K_RETURN)
        self.player.meter_key(pg.K_DELETE)
        self.assertIn(wire, g.wires)
        self.frame(12)
        self.assertEqual(g.wire_marker, wire)
        before = g.snapshot(), g.past.copy(), g.drafts.path.read_bytes()
        self.key(pg.K_F3)
        self.assertEqual(self.ui.drawer, "parts")
        self.key(pg.K_DELETE)
        self.assertEqual(self.ui.drawer, "parts")
        self.player.meter_key(pg.K_ESCAPE)
        self.player.meter_key(pg.K_DELETE)
        self.assertIn(wire, g.wires)
        self.frame()
        for kwargs in ({"repeat": True}, {"mod": pg.KMOD_CTRL}, {"mod": pg.KMOD_SHIFT}):
            self.key(pg.K_DELETE, **kwargs)
        self.assertEqual((g.snapshot(), g.past, g.drafts.path.read_bytes()), before)
        self.key(pg.K_DELETE)
        self.assertFalse(g.wires or g.circuit.short)
        self.assertEqual(g.slots, before[0][1])
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.snapshot(), before[0])
        self.assertTrue(g.circuit.short)
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertFalse(g.wires or g.circuit.short)

    def test_tutorial_delete_preserves_the_correct_jumper_and_only_removes_the_marked_wire(self):
        self.begin(0)
        g = self.g
        g.dock.prepare_wiring()
        self.frame()
        for name in ("+", "R2", "A", "K"):
            self.use(board.point(g.pins[name]))
        good = normalized_wire(g.pins["+"], g.pins["R2"])
        bad = normalized_wire(g.pins["A"], g.pins["K"])
        self.assertEqual(set(g.wires), {good, bad})
        self.check_wiring()
        self.assertEqual(g.wire_marker, bad)
        self.key(pg.K_DELETE)
        self.assertEqual(set(g.wires), {good})
        for name in ("R1", "A", "K", "-"):
            self.use(board.point(g.pins[name]))
        self.assertTrue(g.is_lit("A"))
        self.assertEqual(g.dock.progress(g.dock.next_step()), ("Links   3/3", 3, 3))

    def test_hover_lifts_only_the_matching_plug_and_reverses_without_an_edit(self):
        self.begin(1, True)
        g = self.g
        pins = {strip(g.pins[k]) for k in ("K", "R1")}
        wire = next(w for w in g.wires if set(map(strip, w)) == pins)
        original = g.snapshot(), len(g.past), g.hints
        for h in wire:
            self.use(board.point(h))
        self.assertEqual(g.selected, wire)

        def top(x, ink):
            return next(y for y in range(676, 714)
                        if g.c.screen.get_at(self.ui.project((x, y))) == pg.Color(ink))

        for steady in (False, True):
            g.c.reduced_motion = steady
            self.move((2, 2))
            self.frame()
            for i, button in enumerate(WIRE_ENDS):
                self.move(self.ui.project(button.center))
                self.frame(.016)
                self.assertEqual(g.preview_end, wire[i])
                self.assertIn(board.address(wire[i]), g.selected_tip())
                lifted, seated = (232, 272) if i == 0 else (272, 232)
                before = top(lifted, GOLD), top(seated, "#55c4ff")
                self.frame(.2)
                self.assertEqual(top(seated, "#55c4ff"), before[1])
                self.assertEqual(before[0] - top(lifted, GOLD), 0 if steady else 10)
            self.key(pg.K_F2)
        self.use(FIND_END.midtop)
        self.assertEqual(g.located_end, wire[0])
        self.key(pg.K_TAB)
        self.assertEqual(g.located_end, wire[1])
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.selected)
        self.assertEqual((g.snapshot(), len(g.past), g.hints), original)

    def test_find_on_a_bottom_rail_preserves_both_digits_and_the_return_link(self):
        self.begin(1)
        g = self.g
        for page in range(1, 12):
            g.set_page(page)
        wire = (hole(10, 0, TOP_PLUS), hole(11, 28, LOWER_MINUS))
        for h in wire * 2:
            g.connect(h)
        self.assertEqual(g.selected, wire)
        self.frame()
        self.key(pg.K_TAB)
        self.key(pg.K_TAB)
        self.assertEqual(g.located_end, wire[1])
        badge = board.paths(g)[wire][-1]
        face = board.wire_badge_face(11)
        shown = g.hint_board(crop=face.get_rect(center=badge))
        for x in range(face.get_width()):
            for y in range(face.get_height()):
                if face.get_at((x, y)).a:
                    self.assertEqual(shown.get_at((x, y)), face.get_at((x, y)))
        self.use(badge)
        self.assertEqual(g.page, 10)
        self.assertEqual(g.selected, wire)

    def test_marked_wire_keys_keep_the_label_sign_and_whole_click_area_in_both_views(self):
        self.begin(1, True)
        g = self.g
        good = g.snapshot()
        self.key(pg.K_c)
        self.key(pg.K_6)
        for name in ("+", "-"):
            self.use(board.point(g.pins[name]))
        self.check_wiring()
        wire = g.wire_marker
        self.assertEqual(board.wire_color(g, wire), WIRE_COLORS["Violet"])
        marked = g.snapshot()
        for panels in (False, True):
            if self.ui.panels != panels:
                self.key(pg.K_F2)
            self.assertEqual(self.ui.panels, panels)
            self.assertEqual(self.ui.board_frame().size, (board.BOARD if panels else ui.LARGE).size)
            with patch.object(board_text, "show", wraps=board_text.show) as draw:
                self.frame()
            keys = (*WIRE_ENDS, *MOVE_MARKED, REMOVE_MARKED)
            for rect in keys:
                self.assertGreaterEqual(rect.h, 37)
                self.assertEqual(sum(r == rect for r, _ in g.c.targets), 1)
                self.assertFalse(any(r != rect and r.colliderect(rect) for r in keys))
                for point in (rect.topleft, rect.center, (rect.right - 1, rect.bottom - 1)):
                    self.assertEqual(self.ui.locate(self.ui.project(point)), point)
                call, = [call for call in draw.call_args_list if rect.contains(pg.Rect(call.args[1]))]
                _, area, label, _, maximum = call.args
                self.assertGreaterEqual(board_text.layout(label, *area.size, maximum, 1)[0], 20)
            x, y = REMOVE_MARKED.x + 25, REMOVE_MARKED.centery - 8
            self.assertEqual(g.c.screen.get_at(self.ui.project((x, y))), pg.Color(WIRE_COLORS["Violet"]))
            for i, end in enumerate(wire):
                self.use(WIRE_ENDS[i].midtop)
                self.assertEqual(g.marked_end, end)
                for rect in (WIRE_ENDS[i], MOVE_MARKED[i]):
                    x, y = rect.right - 19, rect.centery - 2
                    sign = g.c.screen.get_at(self.ui.project((x, y - 5)))
                    self.assertEqual(sign, pg.Color(WHITE if end == g.pins["+"] else "#1665a3"))
                self.use(MOVE_MARKED[i].midtop)
                self.assertEqual(g.moving_end, end)
                self.key(pg.K_ESCAPE)
                self.assertEqual(g.snapshot(), marked)
        self.use(REMOVE_MARKED.midtop)
        self.assertEqual(g.snapshot(), good)
        self.assertTrue(g.is_lit("A"))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.snapshot(), marked)

    def echo(self):
        g = self.g
        g.begin(25)
        g.start_repair()
        self.frame()
        self.check_wiring()
        self.assertTrue(g.wire_marker)
        self.assertEqual(g.rail_move, (g.wire_marker[0], g.pins["Z"]))
        return g.wire_marker

    def fault(self, n=7, source="+"):
        self.begin(n, True)
        g = self.g
        pin = "N-" if n == 7 else "F-"
        g.remove(normalized_wire(g.pins[pin], g.pins["-"]))
        self.frame()
        for name in (pin, source):
            self.use(board.point(g.pins[name]))
        self.check_wiring()
        self.assertEqual(g.rail_move, (g.pins[source], g.pins["-"]))
        return g.wire_marker

    def test_echo_keyboard_keeps_the_original_amp_live_until_enter(self):
        ground, pin = self.echo()
        g = self.g
        before = g.snapshot(), len(g.past)
        self.key(pg.K_RIGHT)
        self.assertTrue(g.wrong_supply_end)
        self.assertIsNone(g.move_destination)
        self.key(pg.K_j)
        self.assertEqual(self.ui.contacts.target, pin)
        self.key(pg.K_x)
        self.assertEqual((g.start, self.ui.contacts.target), (pin, ground))
        self.assertFalse(g.wrong_supply_end)
        self.key(pg.K_j)
        self.assertEqual(self.ui.contacts.target, g.pins["Z"])
        self.assertEqual(g.amplifier.negative, "-")
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.key(pg.K_RETURN)
        self.assertEqual((g.amplifier.negative, g.mode), ("Z", "play"))
        self.assertEqual(len(g.past), before[1] + 1)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), len(g.past)), before)

    def test_switch_and_find_close_drawers_before_retargeting(self):
        wire = self.echo()
        g = self.g
        self.key(pg.K_RIGHT)
        self.key(pg.K_F4)
        self.key(pg.K_x, repeat=True)
        self.assertEqual(self.ui.drawer, "tasks")
        self.key(pg.K_x)
        self.assertIsNone(self.ui.drawer)
        self.assertEqual(self.ui.contacts.target, wire[0])
        self.key(pg.K_F5)
        self.key(pg.K_j)
        self.assertIsNone(self.ui.drawer)
        self.assertEqual(self.ui.contacts.target, g.pins["Z"])
        self.key(pg.K_RETURN)
        self.assertEqual(g.amplifier.negative, "Z")

    def test_working_rail_does_not_offer_a_repair_back_to_itself(self):
        self.begin(7, True)
        g = self.g
        for name in ("N-", "-"):
            self.use(board.point(g.pins[name]))
        self.use(WIRE_ENDS[g.selected.index(g.pins["-"])].center)
        self.assertIsNone(g.move_destination)
        self.assertFalse(any(rect == FIND_MOVE for rect, _ in g.c.targets))
        self.key(pg.K_j)
        self.assertIsNone(self.ui.contacts.target)

    def test_move_find_and_enter_across_both_layouts(self):
        wire = self.fault(31)
        g = self.g
        original = g.snapshot(), len(g.past)
        self.use(MOVE_MARKED[wire.index(g.pins["F-"])].center)
        self.key(pg.K_F2)
        self.use(OTHER_END.center)
        self.assertEqual(g.start, g.pins["F-"])
        g.view.change(5, board.point(g.start))
        self.frame()
        self.assertFalse(g.view.crop.collidepoint(board.point(g.pins["-"])))
        self.use(FIND_MOVE.center)
        self.assertEqual(self.ui.contacts.target, g.pins["-"])
        self.assertTrue(g.view.crop.collidepoint(board.point(g.pins["-"])))
        self.key(pg.K_F2)
        self.click(ui.TASKS.center)
        self.assertEqual(self.ui.drawer, "tasks")
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.moving_wire, wire)
        self.assertEqual(self.ui.contacts.target, g.pins["-"])
        self.assertEqual((g.snapshot(), len(g.past)), original)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(g.live.actual, "10")
        self.assertIsNone(self.ui.contacts.target)
        self.assertIsNone(g.c.keyboard_contact)
        self.assertFalse(g.circuit.error or g.hints or g.moving_wire)
        self.assertEqual(len(g.past), original[1] + 1)

    def test_undo_cancel_restores_exact_focus_after_orientation_changes(self):
        wire = self.echo()
        g = self.g
        self.use(WIRE_ENDS[0].center)
        before = g.snapshot(), g.marked_end, g.view.crop.copy(), len(g.past), g.drafts.path.read_bytes()
        self.key(pg.K_LEFT)
        self.key(pg.K_j)
        self.key(pg.K_x)
        self.assertEqual(g.start, wire[0])
        self.key(pg.K_F10)
        self.key(pg.K_F10)
        self.key(pg.K_x)
        self.key(pg.K_j)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertIsNone(g.moving_wire)
        self.assertIsNone(self.ui.contacts.target)
        self.assertEqual((g.snapshot(), g.marked_end, g.view.crop, len(g.past), g.drafts.path.read_bytes()), before)

    def test_queued_input_can_fix_a_supply_in_one_frame(self):
        self.fault()
        g = self.g
        before = len(g.past)
        for key in (pg.K_RIGHT, pg.K_x, pg.K_j, pg.K_RETURN):
            self.player.meter_key(key)
        self.frame(.03)
        self.assertEqual(g.mode, "play")
        self.assertTrue(g.is_lit("L"))
        self.assertFalse(g.circuit.error)
        self.assertEqual(len(g.past), before + 1)
        self.assertEqual(len(next(m for m in g.circuit.blocks if m.enable).terminals), 4)

    def test_held_and_modified_shortcuts_do_not_edit_or_retarget(self):
        wire = self.echo()
        g = self.g
        for key in (pg.K_LEFT, pg.K_RIGHT):
            self.key(key, repeat=True)
            self.key(key, mod=pg.KMOD_CTRL)
            self.assertEqual(g.wire_marker, wire)
        self.key(pg.K_LEFT)
        for key in (pg.K_x, pg.K_j):
            self.key(key, repeat=True)
            for mod in (pg.KMOD_CTRL, pg.KMOD_ALT, pg.KMOD_SHIFT, pg.KMOD_GUI):
                self.key(key, mod=mod)
            self.assertEqual((g.start, self.ui.contacts.target), (wire[1], wire[0]))
        self.key(pg.K_RIGHT)
        self.assertEqual(g.start, wire[1])
        self.assertNotEqual(self.ui.contacts.target, wire[0])

    def test_button_and_probe_input_keep_their_own_shortcuts(self):
        self.echo()
        self.key(pg.K_ESCAPE)
        self.key(pg.K_m)
        self.assertIsNotNone(self.g.tips)
        for key in (pg.K_RIGHT, pg.K_x, pg.K_j):
            self.key(key)
        self.assertIsNone(self.g.moving_wire)
        self.assertIsNotNone(self.g.tips)
        self.assertIsNone(self.ui.contacts.target)

    def test_a_held_signal_can_be_detached_from_enable_without_cutting_input(self):
        wire = self.fault(source="A")
        g = self.g
        self.use(MOVE_MARKED[wire.index(g.pins["N-"])].center)
        self.assertTrue(g.wrong_supply_end)
        self.use(OTHER_END.center)
        self.use(FIND_MOVE.center)
        self.key(pg.K_RETURN)
        self.assertIn(normalized_wire(g.pins["A"], g.pins["N1"]), g.wires)
        self.assertNotIn(wire, g.wires)
        self.assertFalse(g.circuit.error or g.hints)

    def test_switching_ends_does_not_swap_the_two_crossed_lamps(self):
        self.check_crossed_lamp_leads()
        g = self.g
        self.use((640, 692))
        self.use(g.case_wire_button.center)
        before = g.snapshot(), len(g.past)
        self.use(WIRE_ENDS[g.selected.index(g.pins["L1"])].center)
        stale = g.swap_offer
        self.assertTrue(stale)
        self.key(pg.K_x)
        self.assertIsNone(g.swap_offer)
        g.swap_leads(stale)
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.key(pg.K_x)
        self.assertIsNot(g.swap_offer, stale)
        self.assertIsNotNone(g.swap_offer)
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.use(g.case_wire_button.center)
        self.assertEqual(g.live.actual, "01")
        self.assertEqual(len(g.past), before[1] + 1)

    def test_a_checked_open_memory_lead_can_be_selected_and_moved_without_an_extra_wire(self):
        for select, row in (("button", 0), ("keyboard", 1)):
            with self.subTest(select=select):
                self.begin(49, True)
                g = self.g
                self.key(pg.K_t)
                self.assertEqual(g.live.inputs, "01")
                g.remove(normalized_wire(g.pins["D1"], g.pins["Q0"]))
                self.frame()
                empty = hole(0, 10, 9)
                for contact in (g.pins["D1"], empty):
                    self.use(board.point(contact))
                self.check_wiring()
                dangling = normalized_wire(g.pins["D1"], empty)
                self.assertEqual(g.open_repair_lead.wire, dangling)
                before = g.snapshot(), tuple(g.past), g.live.inputs, g.drafts.path.read_bytes()
                self.key(pg.K_s, repeat=True)
                self.assertIsNone(g.selected)
                if select == "button":
                    self.use(g.case_wire_button.center)
                else:
                    self.key(pg.K_s)
                self.assertEqual(g.selected, dangling)
                self.assertEqual((g.snapshot(), tuple(g.past), g.live.inputs, g.drafts.path.read_bytes()), before)
                self.key(pg.K_ESCAPE)
                self.assertEqual(g.open_repair_lead.wire, dangling)
                for lifted in dangling:
                    self.key(pg.K_s)
                    self.use(WIRE_ENDS[dangling.index(lifted)].center)
                    self.assertEqual(g.moving_end, lifted)
                    self.assertEqual((g.snapshot(), tuple(g.past), g.live.inputs, g.drafts.path.read_bytes()), before)
                    self.key(pg.K_ESCAPE)
                    self.assertEqual(g.open_repair_lead.wire, dangling)
                    self.assertEqual((g.snapshot(), tuple(g.past), g.live.inputs, g.drafts.path.read_bytes()), before)
                self.key(pg.K_s)
                self.use(WIRE_ENDS[dangling.index(empty)].center)
                self.assertEqual(g.start, g.pins["D1"])
                target = hole(0, 8, row)
                self.assertEqual(strip(target), strip(g.pins["Q0"]))
                self.use(board.point(target))
                self.assertEqual((len(g.wires), g.live.inputs, g.hints), (11, "01", 0))
                self.assertFalse(g.circuit.error)
                self.assertIsNone(g.open_repair_lead)

    def test_half_tide_selects_the_meter_wire_and_restores_the_check_on_cancel(self):
        cases = (
            ("+ R1, R2 T1, T2 -, M +", "+", "T1", 5),
            ("+ T1, T2 R1, R2 -, M -", "-", "R1", 0),
        )
        for plan, rail, midpoint, reading in cases:
            with self.subTest(rail=rail):
                self.begin(5)
                g = self.g
                self.app.settings["reduced_motion"] = g.c.reduced_motion = rail == "+"
                for wire in build(g.pins, plan):
                    for end in wire:
                        self.use(board.point(end))
                meter = g.pins["M"]
                existing = normalized_wire(meter, g.pins[rail])
                self.key(pg.K_s)
                self.assertIsNone(g.selected)
                self.check_wiring()
                self.assertEqual(g.checked_repair_lead.wire, existing)
                before = g.snapshot(), tuple(g.past), g.drafts.path.read_bytes()
                self.assertEqual(tip_to_ground(g.circuit, meter)[0], reading)
                if rail == "+":
                    self.key(pg.K_s)
                else:
                    self.use(g.case_wire_button.center)
                self.assertEqual(g.selected, existing)
                self.assertEqual((g.snapshot(), tuple(g.past), g.drafts.path.read_bytes()), before)
                self.key(pg.K_ESCAPE)
                self.assertEqual(g.checked_repair_lead.wire, existing)
                for end in existing:
                    self.key(pg.K_s)
                    self.use(WIRE_ENDS[existing.index(end)].center)
                    self.assertEqual(g.moving_end, end)
                    self.key(pg.K_ESCAPE)
                    self.assertEqual((g.snapshot(), tuple(g.past), g.drafts.path.read_bytes()), before)
                    self.assertEqual(g.checked_repair_lead.wire, existing)
                if rail == "+":
                    self.key(pg.K_s)
                    self.use(WIRE_ENDS[existing.index(g.pins[rail])].center)
                    _, page, col, row = g.pins[rail]
                    same_rail = hole(page, col + 2, row)
                    self.use(board.point(same_rail))
                    self.assertEqual(tip_to_ground(g.circuit, meter)[0], reading)
                    self.check_wiring()
                    self.assertNotIn(5, g.best)
                    existing = normalized_wire(meter, same_rail)
                self.key(pg.K_s)
                loose = next(end for end in existing if end != meter)
                self.use(WIRE_ENDS[existing.index(loose)].center)
                self.assertEqual(g.moving_end, loose)
                _, page, col, row = g.pins[midpoint]
                same_strip = hole(page, col, row // 5 * 5 + 2)
                self.use(board.point(same_strip))
                self.assertEqual(tip_to_ground(g.circuit, meter)[0], 2.5, (same_strip, g.message, g.moving_wire))
                self.assertEqual((len(g.wires), g.hints), (4, 0))
                self.check_wiring()
                self.assertEqual((g.mode, g.best[5]), ("win", 3))

    def test_half_tide_moves_an_existing_open_meter_lead_without_adding_a_wire(self):
        cases = (
            ("+ R1, R2 T1, T2 -", hole(0, 22, 7), "T1", False),
            ("+ T2, T1 R2, R1 -", hole(0, 19, 8), "R2", True),
        )
        for plan, open_end, junction, reduced in cases:
            with self.subTest(plan=plan, reduced=reduced):
                self.begin(5)
                g = self.g
                self.app.settings["reduced_motion"] = g.c.reduced_motion = reduced
                meter = g.pins["M"]
                dangling = normalized_wire(meter, open_end)
                for wire in (*build(g.pins, plan), dangling):
                    for end in wire:
                        self.use(board.point(end))
                self.assertIsNone(g.checked_repair_lead)
                self.assertIsNone(tip_to_ground(g.circuit, meter))

                self.check_wiring()
                self.assertEqual(g.checked_repair_lead.wire, dangling)
                self.assertEqual(g.message, "M's wire ends on an unused strip.")
                saved = g.snapshot(), tuple(g.past), g.drafts.path.read_bytes()
                if reduced:
                    self.key(pg.K_s)
                else:
                    self.use(g.case_wire_button.center)
                self.assertEqual(g.selected, dangling)
                self.assertEqual((g.snapshot(), tuple(g.past), g.drafts.path.read_bytes()), saved)
                self.use(WIRE_ENDS[dangling.index(open_end)].center)
                self.assertEqual((g.start, g.moving_end), (meter, open_end))
                self.key(pg.K_ESCAPE)
                self.assertEqual(g.checked_repair_lead.wire, dangling)
                self.assertEqual(g.message, "M's wire ends on an unused strip.")
                self.assertEqual((g.snapshot(), tuple(g.past), g.drafts.path.read_bytes()), saved)

                self.key(pg.K_s)
                self.use(WIRE_ENDS[dangling.index(open_end)].center)
                _, page, column, row = g.pins[junction]
                spare = hole(page, column, row // 5 * 5 + 2)
                self.use(board.point(spare))
                self.assertEqual(tip_to_ground(g.circuit, meter)[0], 2.5)
                self.assertEqual((len(g.wires), g.hints), (4, 0))
                self.check_wiring()
                self.assertEqual((g.mode, g.best[5]), ("win", 3))

    def test_half_tide_chooses_no_lead_when_the_rail_path_is_indirect_or_the_divider_is_broken(self):
        for plan in ("+ R1, R2 T1, T2 -, M R1", "+ R1, T2 -, M +", "+ R1, R2 T1, T2 -, M +, + -",
                     "+ R1, R2 T1, T2 -"):
            with self.subTest(plan=plan):
                self.begin(5)
                g = self.g
                for wire in build(g.pins, plan):
                    for end in wire:
                        self.use(board.point(end))
                self.check_wiring()
                self.assertTrue(g.circuit.error or g.circuit.short)
                self.assertIsNone(g.checked_repair_lead)
                self.key(pg.K_s)
                self.assertIsNone(g.selected)

    def test_half_tide_leaves_a_meter_branch_for_the_player_to_trace(self):
        self.begin(5)
        g = self.g
        spare = hole(0, 22, 7)
        extension = hole(0, 19, 8)
        for wire in (*build(g.pins, "+ R1, R2 T1, T2 -"), (g.pins["M"], spare), (spare, extension)):
            for end in wire:
                self.use(board.point(end))
        self.check_wiring()
        self.assertEqual(g.circuit.fault_hole, g.pins["M"])
        self.assertIsNone(g.checked_repair_lead)
        self.key(pg.K_s)
        self.assertIsNone(g.selected)

    def test_checked_wire_key_waits_for_the_visible_select_and_swap(self):
        for guide in (False, True):
            with self.subTest(guide=guide):
                self.check_crossed_lamp_leads()
                g = self.g
                if guide:
                    self.key(pg.K_F2)
                self.assertEqual(self.ui.panels, guide)
                self.assertNotEqual(g.live.inputs, g.marked_case.inputs)
                self.assertIsNotNone(self.ui.project(g.case_wire_button.center))
                tested = g.marked_case.inputs
                self.key(pg.K_i, repeat=True)
                self.key(pg.K_i, mod=pg.KMOD_SHIFT)
                self.assertNotEqual(g.live.inputs, tested)
                if guide:
                    self.key(pg.K_i)
                    self.assertEqual((g.live.inputs, g.marked_case.inputs), (tested, tested))
                case = g.marked_case
                before, history, draft = g.snapshot(), len(g.past), g.drafts.path.read_bytes()
                self.key(pg.K_s, repeat=True)
                self.key(pg.K_s, mod=pg.KMOD_CTRL)
                self.assertIsNone(g.selected)
                self.key(pg.K_w)
                self.assertIsNotNone(self.ui.contacts.target)
                self.key(pg.K_s)
                self.assertIs(g.marked_case, case)
                self.assertIsNotNone(g.selected)
                self.assertIsNone(self.ui.contacts.target)
                _, end, _ = g.circuit.case_wire(case)
                lift = (pg.K_LEFT, pg.K_RIGHT)[g.selected.index(end)]
                self.player.meter_key(lift)
                self.assertIsNotNone(g.swap_offer)
                self.player.meter_key(pg.K_s)
                self.assertEqual((g.snapshot(), len(g.past), g.drafts.path.read_bytes()), (before, history, draft))
                self.frame()
                aimed = self.ui.contacts.target
                self.assertIsNotNone(aimed)
                self.move(self.ui.project(g.case_wire_button.center))
                with patch.object(board, "draw_loose_wire", wraps=board.draw_loose_wire) as loose_wire:
                    self.frame()
                loose_wire.assert_not_called()
                self.assertIs(g.preview_swap, g.swap_offer)
                self.assertEqual(self.ui.contacts.target, aimed)
                self.assertEqual((g.snapshot(), len(g.past), g.drafts.path.read_bytes()), (before, history, draft))
                self.key(pg.K_s)
                self.assertIsNone(g.moving_wire)
                self.assertIsNone(self.ui.contacts.target)
                self.assertFalse(g.circuit.failed_cases)
                self.assertEqual(len(g.past), history + 1)
                self.assertNotEqual(g.drafts.path.read_bytes(), draft)
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual(g.snapshot(), before)
                self.key(pg.K_y, mod=pg.KMOD_CTRL)
                self.assertFalse(g.circuit.failed_cases)

    def test_replaying_checked_inputs_only_animates_the_controls_that_change(self):
        g = self.g
        for pattern, reduced, press in (("01", False, ("B",)), ("11", False, ("A", "B")), ("11", True, ())):
            with self.subTest(pattern=pattern, reduced=reduced):
                self.app.settings["reduced_motion"] = g.c.reduced_motion = reduced
                self.check_crossed_lamp_leads()
                if pattern == "11":
                    g.show_fault(g.circuit.rows[3])
                    self.frame()
                before = g.wires.copy(), list(g.past), g.stage, g.hints
                self.assertEqual((g.live.inputs, g.marked_case.inputs), ("00", pattern))
                if pattern == "01":
                    self.key(pg.K_i, .04)
                else:
                    self.use(TRY_TESTED_INPUTS.center, delay=.04)
                self.assertEqual((g.live.inputs, g.marked_case.inputs), (pattern, pattern))
                self.assertEqual(g.live.actual, "10" if pattern == "01" else "01")
                self.assertEqual((g.wires, g.past, g.stage, g.hints), before)
                self.assertEqual(tuple(pin for pin in g.bits if g.motion.input_age(g, pin) is not None), press)
                self.assertIsNone(g.c.press_point)
                self.frame(.24)
                self.assertTrue(all(g.motion.input_age(g, pin) is None for pin in g.bits))

    def test_remote_end_returns_to_correct_board_and_contact(self):
        self.begin(7)
        g = self.g
        self.use(board.point(g.pins["A"]))
        self.use((903, 640))
        remote = ("hole", 1, 8, 4)
        self.use(board.point(remote))
        self.use(board.point(remote))
        self.use((751, 640))
        self.use(board.point(g.pins["A"]))
        wire = g.selected
        self.assertTrue(wire)
        before = g.snapshot(), len(g.past)
        self.use(WIRE_ENDS[wire.index(remote)].center)
        self.assertEqual((g.page, g.moving_end), (1, remote))
        self.key(pg.K_x)
        self.assertEqual((g.page, self.ui.contacts.target), (0, g.pins["A"]))
        self.key(pg.K_x)
        self.assertEqual((g.page, self.ui.contacts.target), (1, remote))
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.assertEqual(g.page, 0)

    def test_distinct_lift_and_seat_frames_and_steady_roles(self):
        wire = self.echo()
        g = self.g
        self.key(pg.K_LEFT)
        for still in (False, True):
            g.c.reduced_motion = still
            self.frame()
            x, y = self.ui.project(SOCKETS[0].topleft)
            rect = pg.Rect(x, y, SOCKETS[1].right - SOCKETS[0].left, 40)
            def pixels():
                return pg.image.tobytes(g.c.screen.subsurface(rect), "RGB")

            def labels():
                strips = [pg.Rect(self.ui.project((r.x + 1, r.y + 21)), (r.w - 2, 17)) for r in SOCKETS]
                return tuple(pg.image.tobytes(g.c.screen.subsurface(area), "RGB") for area in strips)

            original = pixels()
            self.key(pg.K_x, delay=.01)
            self.assertNotEqual(original, pixels())
            names = labels()
            if not still:
                ends = {(r.center, up) for r, ink, up in g.motion.frames}
                self.assertIn((board.point(wire[0]), False), ends)
                self.assertIn((board.point(wire[1]), True), ends)
            frames = {pixels()}
            for _ in range(10):
                self.frame(.02)
                frames.add(pixels())
                self.assertEqual(labels(), names)
            if still:
                self.assertEqual(len(frames), 1)
            else:
                self.assertGreater(len(frames), 4)

    def test_stale_targets_cannot_flip_or_seek_after_cancel_or_reversal(self):
        wire = self.echo()
        g = self.g
        self.key(pg.K_LEFT)
        captured = {r.x: action for r, action in g.c.targets if r in (OTHER_END, FIND_MOVE)}
        self.assertEqual(len(captured), 2)
        self.key(pg.K_x)
        before = g.start, self.ui.contacts.target, g.view.crop.copy()
        for action in captured.values():
            action()
        self.assertEqual((g.start, self.ui.contacts.target, g.view.crop), before)
        self.key(pg.K_ESCAPE)
        for action in captured.values():
            action()
        self.assertEqual(g.wire_marker, wire)
        self.assertIsNone(g.start)

    def test_second_board_gate_pauses_the_launch_clock_and_recovers(self):
        self.begin(50)
        g = self.g
        i = next(i for i, part in enumerate(g.level.modules) if part.enable)
        gate = g.level.modules[i]
        self.use(board.body(g, i).center)
        self.use((905, 643))
        self.use(board.part_body(gate, board.placement(1, 21, 0)).center)
        self.assertEqual(g.pins[gate.enable][1], 1)
        for wire in build(g.pins, BUILDS[50]):
            if g.pins[gate.enable] in wire:
                wire = normalized_wire(g.pins[gate.enable], g.pins["+"])
            for end in wire:
                if g.page != end[1]:
                    self.use((860 if end[1] else 750, 642), delay=.03)
                self.use(board.point(end), delay=.02)
            self.assertIn(wire, g.wires)
        self.check_wiring()
        original = g.snapshot(), g.bits.copy(), len(g.past)
        self.use(MOVE_MARKED[g.wire_marker.index(g.pins[gate.enable])].center)
        self.key(pg.K_t)
        self.assertTrue(g.clock_instruction)
        self.key(pg.K_F4)
        self.key(pg.K_x)
        self.key(pg.K_j)
        self.key(pg.K_t)
        self.assertEqual((g.page, self.ui.contacts.target), (0, g.pins["-"]))
        # Aim changed only the displayed page, the fourth field in the saved layout.
        wires, slots, pages, page, *rest = original[0]
        self.assertEqual(page, 1)
        self.assertEqual(g.snapshot(), (wires, slots, pages, 0, *rest))
        self.assertEqual((g.bits, len(g.past)), original[1:])
        self.key(pg.K_RETURN)
        self.assertFalse(g.circuit.error or g.clock_instruction or self.ui.contacts.target)
        self.assertEqual(g.bits, original[1])
        self.assertEqual(len(g.past), original[2] + 1)
        self.use((860, 642))
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.assertEqual(g.memory_value(g.bits), 1)

    def test_logic_sandbox_shares_the_same_enable_repair_gesture(self):
        self.g.open_logic_board()
        s = self.g.sandbox
        s.replace_board("NOT with enable")
        pins = s.pins
        branch = next(w for w in s.wires if set(map(strip, w)) == {strip(pins["B"]), strip(pins["O1-"])})
        s.remove(branch)
        self.frame()
        for p in ("+", "O1-"):
            self.use(board.point(pins[p]))
        self.use(RUN.center)
        self.frame(12)
        self.frame()
        self.assertTrue(s.rail_move)
        self.key(pg.K_RIGHT)
        self.assertTrue(s.wrong_supply_end)
        self.key(pg.K_x)
        self.key(pg.K_j)
        self.assertEqual(self.ui.contacts.target, pins["-"])
        self.key(pg.K_RETURN)
        self.assertFalse(s.circuit.error)
        self.assertTrue(s.is_lit("A1"))
