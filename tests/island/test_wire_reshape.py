"""Reshape a real jumper without rewiring its circuit."""

from battery_quest.common.wiring import normalized_wire
from battery_quest.island import island_board as board, wire_reshape
from battery_quest.island.island_drafts import Drafts
from tests.island.test_board_workspace import BoardWindowFixture, pg


class WireReshapeTests(BoardWindowFixture):
    def free_bends(self, wire):
        original = board.paths(self.g)[wire]
        for x in range(board.BOARD.left + 30, board.BOARD.right - 30, 40):
            for y in range(board.BOARD.top + 24, board.BOARD.bottom - 25, 40):
                candidate = (x, y)
                if candidate not in original and board.reshape_wire(self.g, wire, self.g.page, (candidate,)):
                    yield candidate

    def test_tools_drag_apply_and_undo_leave_the_same_circuit(self):
        self.begin(1, wired=True)
        g = self.g
        circuit = g.circuit
        before = g.wires.copy()
        bits = g.bits.copy()
        wire = next(iter(g.wires))
        route = board.paths(g)[wire]
        g.selected = wire
        self.key(pg.K_F5)
        self.assertIsNotNone(self.ui.reshape_control)
        self.click(self.ui.reshape_control.center)
        self.assertIsNotNone(g.bend_tool)
        original, target = list(self.free_bends(wire))[:2]
        start = self.ui.project(original)
        end = self.ui.project(target)
        self.press(start)
        self.move(end, buttons=(1, 0, 0))
        self.release(end)
        self.frame()
        self.assertEqual(g.bend_tool.points, [target])
        self.key(pg.K_RETURN)
        self.assertIsNone(g.bend_tool)
        self.assertIs(g.circuit, circuit)
        self.assertEqual(g.wires, before)
        self.assertEqual(g.bits, bits)
        self.assertIn(target, board.paths(g)[wire])
        shaped = board.paths(g)[wire]
        self.assertEqual((shaped[0], shaped[-1]), (route[0], route[-1]))

        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(board.paths(g)[wire], route)
        self.assertIs(g.circuit, circuit)
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertIn(target, board.paths(g)[wire])
        self.assertIs(g.circuit, circuit)
        g.drafts = Drafts(g.drafts.path)
        g.begin(1)
        self.assertTrue(g.drafts.restore(g))
        self.assertIn(target, board.paths(g)[wire])

    def test_cancel_and_auto_route_use_the_same_wire(self):
        self.begin(1, wired=True)
        g = self.g
        wire = next(iter(g.wires))
        original = board.paths(g)[wire]
        target = next(self.free_bends(wire))
        g.selected = wire
        self.key(pg.K_q)
        self.use(target)
        self.assertEqual(g.bend_tool.points, [target])
        self.use(wire_reshape.CANCEL.center)
        self.assertEqual(g.wire_shapes, {})
        self.assertEqual(board.paths(g)[wire], original)
        self.key(pg.K_q)
        self.use(target)
        self.use(wire_reshape.APPLY.center)
        self.assertIn(target, board.paths(g)[wire])
        self.key(pg.K_q)
        self.key(pg.K_r)
        self.key(pg.K_RETURN)
        self.assertEqual(g.wire_shapes, {})
        self.assertEqual(board.paths(g)[wire], original)

    def test_edge_bend_uses_a_separate_lane_for_the_return(self):
        self.begin(20, wired=True)
        g = self.g
        a, b = g.pins["Q1"], g.pins["L1"]
        wire = normalized_wire(a, b)
        edge = (885, 375)
        route = board.reshape_wire(g, wire, g.page, (edge,))
        self.assertIsNotNone(route)
        self.assertIn(edge, route)
        self.assertEqual({route[0], route[-1]}, {board.point(a), board.point(b)})
        self.assertFalse(board.retraces_wire(route))
        traffic = board.ShapeTraffic()
        traffic.legs.add(((850, 375), edge))
        self.assertGreater(traffic.cost((853, 382), (879, 382)), traffic.cost((853, 393), (879, 393)))
        # Part of a fully collinear double-back looks like a dangling branch.
        self.assertTrue(board.retraces_wire(((850, 375), edge, (860, 375), (860, 400))))
        # Two distinct centerlines can still appear as one branch at board scale.
        self.assertTrue(board.retraces_wire(((851, 390), (865, 390), (865, 393), (749, 393)), clearance=14))
        for bend in (edge, (865, 390)):
            routed = board.reshape_wire(g, wire, g.page, (bend,))
            self.assertIsNotNone(routed)
            self.assertIn(bend, routed)
            self.assertFalse(board.retraces_wire(routed, clearance=14))
