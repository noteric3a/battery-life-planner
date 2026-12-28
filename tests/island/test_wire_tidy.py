"""Shorten jumpers without changing the student's electrical choices."""

from itertools import pairwise
from unittest.mock import patch

from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, normalized_wire, strip, valid_hole
from battery_quest.island import island_motion, wire_shape_store
from battery_quest.island.island_drafts import saved_wires
from battery_quest.island.wire_tidy import route_cost
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui
from tests.island.test_island import BUILDS, build
from tests.island.test_lagoon_levels import ALTERNATES


class TidyWires(BoardWindowFixture):
    def routes(self):
        g = self.g
        return board.wire_paths(g.level.modules, g.slots, g.page, g.wires)

    def assert_same_connections(self, old):
        g = self.g
        occupied = {h for wire in old for h in wire}
        moved = {h for wire in g.wires for h in wire} - occupied
        self.assertCountEqual(g.input_notice.moved_plugs, moved)
        reserved = set(g.pins.values()) | occupied
        layout = board.wire_layout(g.level.modules, g.slots, g.page)
        for first, after in zip(old, g.wires, strict=True):
            self.assertEqual(old[first], g.wires[after])
            self.assertEqual(sorted(map(strip, first)), sorted(map(strip, after)))
            for h in set(after) - set(first):
                self.assertTrue(valid_hole(h))
                self.assertNotIn(h, reserved)
                self.assertFalse(layout.covered(board.point(h)))
                reserved.add(h)

    def test_one_moved_plug_when_the_wire_order_flips(self):
        self.begin(1)
        g = self.g
        fixed = hole(0, 2, 0)
        far, near = hole(0, 25, TOP_PLUS), hole(0, 2, TOP_PLUS)
        # A selected, adjacent jumper should not flash as if it also moved.
        other = hole(0, 9, 0), hole(0, 10, 0)
        g.wires = {other: "Green", (fixed, far): "Orange"}
        g.update()
        g.selected = other
        self.frame()
        self.key(pg.K_l, delay=.03, mod=pg.KMOD_CTRL)
        self.assertEqual(g.wires, {other: "Green", (near, fixed): "Orange"})
        self.assertEqual(g.input_notice.moved_plugs, (near,))
        self.assertFalse(g.motion.paths or g.motion.retracting or g.motion.frames)
        self.assertIn("Gold", g.input_message)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.wires, {other: "Green", (fixed, far): "Orange"})
        self.assertIsNone(g.input_notice)

    def test_tidy_marks_expire_even_with_reduced_motion(self):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = True
        self.begin(1)
        g = self.g
        g.wires = {normalized_wire(hole(0, 2, TOP_PLUS), hole(0, 25, 2)): "Red"}
        g.update()
        self.frame()
        with patch.object(island_motion, "tidy_plug", wraps=island_motion.tidy_plug) as mark:
            self.key(pg.K_l, mod=pg.KMOD_CTRL)
            self.assertCountEqual([call.args[1] for call in mark.call_args_list], map(board.point, next(iter(g.wires))))
            self.assertTrue(all(call.args[3] for call in mark.call_args_list))
            mark.reset_mock()
            self.frame(2.4)
            self.assertIsNone(g.input_message)
            mark.assert_not_called()

    def test_tidy_preserves_visible_custom_bends_and_still_moves_other_plugs(self):
        for number, shapes in (
            (50, (("+", "PWR", (400, 575)), ("A", "I", (400, 540)))),
            (20, (("Q1", "L1", (885, 375)),)),
        ):
            with self.subTest(level=number):
                self.begin(number, wired=True)
                g = self.g
                for left, right, bend in shapes:
                    g.selected = normalized_wire(g.pins[left], g.pins[right])
                    self.key(pg.K_q)
                    self.use(bend)
                    self.assertEqual(g.bend_tool.points, [bend])
                    self.key(pg.K_RETURN)
                    self.key(pg.K_ESCAPE)
                original = g.snapshot()
                wires, shapes_before = g.wires.copy(), g.wire_shapes.copy()
                state = g.bits.copy(), g.stage, tuple(row.actual for row in g.circuit.rows)
                paths_before = board.paths(g)
                self.key(pg.K_l, mod=pg.KMOD_CTRL)
                self.assertEqual(g.wire_shapes, shapes_before)
                self.assertEqual(g.drafts.boards[number]["wire_shapes"], wire_shape_store.encode(shapes_before))
                self.assertEqual((g.bits, g.stage, tuple(row.actual for row in g.circuit.rows)), state)
                paths = board.paths(g)
                for (wire, _), bends in shapes_before.items():
                    self.assertEqual((paths[wire][0], paths[wire][-1]), (paths_before[wire][0], paths_before[wire][-1]))
                    self.assertTrue(all(bend in paths[wire] for bend in bends))
                if number == 20:
                    self.assertNotEqual(g.wires, wires)
                if g.wires != wires:
                    self.assert_same_connections(wires)
                    self.key(pg.K_z, mod=pg.KMOD_CTRL)
                    self.assertEqual(g.snapshot(), original)
                    self.assertEqual(board.paths(g), paths_before)

    def test_explain_keeps_the_new_wire_without_freezing_the_gold_marks(self):
        for docked in (False, True):
            with self.subTest(docked=docked):
                self.begin(1)
                g = self.g
                if docked:
                    self.key(pg.K_F2)
                g.wires = dict.fromkeys(build(g.pins, BUILDS[1], alternate=True), "Green")
                g.wires[normalized_wire(hole(0, 27, TOP_PLUS), hole(0, 2, TOP_MINUS))] = "Red"
                g.update()
                g.show_fault()
                self.frame()
                self.key(pg.K_l, mod=pg.KMOD_CTRL)
                wire, state = g.marked_wire, g.snapshot()
                plug = next(h for h in g.input_notice.moved_plugs if h not in wire)
                pos = self.ui.project(g.view.screen(board.point(plug)))
                area = pg.Rect(pos, (1, 1)).inflate(20, 20)

                def pixels(screen):
                    return pg.image.tobytes(screen.subsurface(area), "RGB")

                with patch.object(island_motion, "tidy_plug"):
                    self.frame(0)
                    clean = pixels(g.c.screen)
                self.frame(0)
                self.assertNotEqual(pixels(g.c.screen), clean)
                self.key(pg.K_h)
                self.assertEqual(pixels(g.hint_visit.board), clean)
                self.assertCountEqual(g.hint_visit.illustration.closeup.ends, wire)
                self.key(pg.K_ESCAPE, .7)
                self.assertEqual((g.snapshot(), g.marked_wire), (state, wire))

    def test_crew_vote_shortens_after_first_trial_and_undo_restores_every_end(self):
        self.begin(37)
        g = self.g
        for wire in build(g.pins, ALTERNATES[37], alternate=True):
            for h in wire:
                self.use(board.point(h), delay=.03)
            self.assertIn(wire, g.wires)
        self.key(pg.K_2)
        self.click(ui.PRIMARY.center)
        if g.mode == "flow":
            self.key(pg.K_SPACE)
        self.assertEqual((g.stage, g.live.inputs), (1, "010"))
        old, before, history = g.wires.copy(), route_cost(self.routes()), len(g.past)
        self.click(ui.TOOLS.center)
        self.click(self.ui.tidy_control.center)
        self.assertIsNone(self.ui.drawer)
        self.assertFalse(g.motion.paths or g.motion.retracting)
        self.assert_same_connections(old)
        self.assertEqual((g.stage, g.live.inputs, g.hints), (1, "010", 0))
        self.assertTrue(all(row.passed for row in g.circuit.rows))
        new = g.wires.copy()
        after = route_cost(self.routes())
        self.assertLess(after[0], .85 * before[0])
        self.assertLess(after[1], before[1])
        self.assertLess(after[2], .6 * before[2])
        # Crossing another plug looks like a connection, even for different colors.
        for wire, path in self.routes().items():
            for h in {end for jumper in g.wires for end in jumper} - set(wire):
                self.assertFalse(any(board.near_segment(board.point(h), a, b) for a, b in pairwise(path)))
        self.assertEqual(saved_wires(g.drafts.boards[37]), new)
        self.assertEqual(len(g.past), history + 1)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(list(g.wires.items()), list(old.items()))
        self.assertEqual(route_cost(self.routes()), before)
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertEqual(list(g.wires.items()), list(new.items()))
        self.key(pg.K_l, mod=pg.KMOD_CTRL)
        self.assertEqual(len(g.past), history + 1)
        self.assertIn("No shorter", g.input_message)

    def test_crowded_controller_builds_get_shorter_without_covering_other_plugs(self):
        # On Lighthouse, moving the earliest leads used to hide different plugs
        # even when the total count stayed the same. Also try the outer sockets.
        for number in (20, 50):
            self.begin(number)
            g = self.g
            for alternate in (False, True):
                with self.subTest(level=number, alternate=alternate):
                    old = dict.fromkeys(build(g.pins, BUILDS[number], alternate), "Green")
                    g.wires = old.copy()
                    g.update()
                    rows = g.circuit.rows
                    before = route_cost(self.routes())
                    self.assertTrue(g.tidy_wires())
                    self.assert_same_connections(old)
                    self.assertEqual(g.circuit.rows, rows)
                    routes = self.routes()
                    after = route_cost(routes)
                    self.assertLess(after[0], before[0])
                    self.assertLess(after[1], before[1])
                    self.assertLess(after[2], before[2])
                    self.assertLess(after[3], before[3])
                    plugs = {h for wire in routes for h in wire}
                    for wire, path in routes.items():
                        for h in plugs.difference(wire):
                            self.assertFalse(any(board.near_segment(board.point(h), a, b)
                                                 for a, b in pairwise(path)), (h, wire))

    def test_bad_vote_still_fails_the_same_rows_and_keeps_custom_colors(self):
        self.begin(37)
        g = self.g
        bad = ALTERNATES[37].replace("A T1", "C T1")
        wires = build(g.pins, bad, alternate=True)
        g.wires = {wire: ("Orange" if i % 2 else "Green") for i, wire in enumerate(wires)}
        g.update()
        self.assertTrue(g.circuit.error)
        g.show_fault()
        self.frame()
        pattern = g.marked_case.inputs
        old = g.wires.copy()
        rows = [(row.inputs, row.actual) for row in g.circuit.rows]
        self.key(pg.K_l, mod=pg.KMOD_CTRL)
        self.assertNotEqual(g.wires, old)
        self.assert_same_connections(old)
        self.assertTrue(g.circuit.error)
        self.assertTrue(g.alert and g.indication)
        self.assertEqual(g.marked_case.inputs, pattern)
        self.assertEqual(g.drafts.boards[37]["tested_inputs"], pattern)
        self.assertEqual([(row.inputs, row.actual) for row in g.circuit.rows], rows)
        self.assertEqual(saved_wires(g.drafts.boards[37]), g.wires)

        # A dismissed marker from another board should not pull us back to it.
        g.set_page(1)
        g.wires[normalized_wire(hole(1, 2, TOP_PLUS), hole(1, 25, 2))] = "Green"
        g.update()
        self.assertTrue(g.tidy_wires())
        self.assertEqual(g.page, 1)
        self.assertFalse(g.alert or g.indication)

    def test_only_current_page_changes_and_cross_board_jumpers_keep_their_sockets(self):
        self.begin(1)
        g = self.g
        g.pages = 2
        remote = normalized_wire(hole(1, 2, TOP_PLUS), hole(1, 25, 2))
        bridge = normalized_wire(hole(0, 25, TOP_PLUS), hole(1, 25, TOP_PLUS))
        local = normalized_wire(hole(0, 2, TOP_PLUS), hole(0, 25, 2))
        g.wires = {remote: "Green", bridge: "Orange", local: "Red"}
        g.update()
        old = g.wires.copy()
        self.assertTrue(g.tidy_wires())
        self.assert_same_connections(old)
        self.assertIn(bridge, g.wires)
        self.assertIn(remote, g.wires)
        self.assertNotIn(local, g.wires)
        g.set_page(1)
        self.assertIn("Tidied Board 1", g.input_message)
        g.set_page(0)
        self.assertIn("Gold", g.input_message)

    def test_leave_loose_ends_probes_and_already_short_jumpers_alone(self):
        self.begin(1)
        g = self.g
        self.assertFalse(g.can_tidy)
        g.wires = {normalized_wire(hole(0, 2, 0), hole(0, 3, 0)): "Red"}
        g.update()
        before = g.snapshot(), len(g.past)
        self.assertFalse(g.tidy_wires())
        g.tips = []
        self.assertFalse(g.can_tidy)
        g.tips = None
        g.start = hole(0, 3, 1)
        self.assertFalse(g.tidy_wires())
        self.assertEqual((g.snapshot(), len(g.past)), before)
