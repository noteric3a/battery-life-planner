"""Round-trip manual jumper bends without changing the circuit or draft history."""

import json
import unittest

from battery_quest.common.wiring import TOP_PLUS, hole, normalized_wire
from battery_quest.island import wire_shape_store
from battery_quest.island.island_drafts import Drafts
from battery_quest.sandbox import sandbox_save
from battery_quest.sandbox.sandbox import Sandbox, new_build
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


POINTS = ((140, 242), (190, 253), (305, 384))
CROSS = normalized_wire(hole(0, 1, 0), hole(1, 2, 3))


class WireShapeRecords(unittest.TestCase):
    def test_ignores_invalid_optional_rows_without_losing_other_pages(self):
        edge = ((board.BOARD.left, board.BOARD.top), (board.BOARD.right - 1, board.BOARD.bottom - 1))
        shapes = {(CROSS, 0): POINTS, (CROSS, 1): edge}
        records = wire_shape_store.encode(shapes)
        self.assertEqual(wire_shape_store.decode(json.loads(json.dumps(records)), {CROSS: "Red"}, 3, board.BOARD), shapes)
        a, b = map(list, CROSS)
        invalid = [
            [a, b, 2, [[150, 220]]],  # An existing third board is not an endpoint of this wire.
            [a, b, True, [[150, 220]]],
            [a, b, 0, []],
            [a, b, 1, [[150, 220]] * 13],
            [a, b, 1, [[board.BOARD.right, 220]]],
            [a, b, 0, [[150, board.BOARD.bottom]]],
            [a, b, 0, [[150.0, 220]]],
            [a, b, 1, [[True, 220]]],
            [a, list(hole(1, 8, 2)), 1, [[150, 220]]],
            [a, b, 0, [[150]]],
            {"wire": [a, b]},
        ]
        self.assertEqual(wire_shape_store.decode(records + invalid, {CROSS: "Red"}, 3, board.BOARD), shapes)
        self.assertEqual(wire_shape_store.decode({"old": True}, {CROSS: "Red"}, 3, board.BOARD), {})


class WireShapeSaves(BoardWindowFixture):
    def test_campaign_saves_reopens_and_undoes_only_the_visual_edit(self):
        self.begin(26, wired=True)
        g = self.g
        g.set_page(1)
        for end in CROSS:
            g.connect(end)
        from_build = g.wires.copy()
        g.record()
        g.wire_shapes.update({(CROSS, 0): POINTS, (CROSS, 1): tuple(reversed(POINTS))})
        expected = g.wire_shapes.copy()
        g.save_wire_shapes()
        circuit = g.circuit
        self.frame()
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.wire_shapes, {})
        self.assertIs(g.circuit, circuit)
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertEqual(g.wire_shapes, expected)
        self.assertIs(g.circuit, circuit)
        self.assertEqual(g.wires, from_build)

        path = g.drafts.path
        self.begin(1)
        self.assertEqual(g.wire_shapes, {})
        g.drafts = Drafts(path)
        g.begin(26)
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual((g.wires, g.wire_shapes), (from_build, expected))

    def test_tidy_keeps_hand_placed_bends_and_undo_restores_a_deleted_wire(self):
        self.begin(1)
        g = self.g
        long_wire = normalized_wire(hole(0, 2, 0), hole(0, 25, TOP_PLUS))
        short_wire = normalized_wire(hole(0, 9, 0), hole(0, 10, 0))
        g.wires.update({long_wire: "Orange", short_wire: "Green"})
        g.update()
        g.wire_shapes.update({(long_wire, 0): POINTS, (short_wire, 0): POINTS[:1]})
        initial = g.wire_shapes.copy()
        self.assertFalse(g.tidy_wires())
        self.assertIn(long_wire, g.wires)
        self.assertEqual(g.wire_shapes, initial)

        g.remove(long_wire)
        self.assertNotIn((long_wire, 0), g.wire_shapes)
        g.history()
        self.assertEqual(g.wire_shapes, initial)
        g.history(redo=True)
        self.assertNotIn((long_wire, 0), g.wire_shapes)
        for end in long_wire:
            g.connect(end)
        self.assertIn(long_wire, g.wires)
        self.assertNotIn((long_wire, 0), g.wire_shapes)

    def test_sandbox_autosave_and_recent_build_tolerate_damaged_optional_shapes(self):
        c = self.g.c
        path = self.g.path.with_name("shape-sandbox.json")
        g = Sandbox(c, path, lambda: None)
        g.restore(new_build("Two-button AND", "Auto"))
        first, second, *_ = g.wires
        g.record()
        g.wire_shapes.update({(first, 0): POINTS, (second, 0): POINTS[:1]})
        expected = g.wire_shapes.copy()
        self.assertTrue(g.save_wire_shapes())
        g.toggle("A")
        g.history()
        self.assertEqual(g.bits["A"], 0)
        self.assertEqual(g.wire_shapes, expected)
        circuit = g.circuit
        g.history()
        self.assertIs(g.circuit, circuit)
        self.assertEqual(g.bits["A"], 0)
        self.assertEqual(g.wire_shapes, {})
        g.history(redo=True)
        self.assertIs(g.circuit, circuit)
        self.assertEqual(g.wire_shapes, expected)
        self.assertTrue(g.save_wire_shapes())
        g.remember()
        self.assertEqual(sandbox_save.recent(g.recent_path)[0].state["wire_shapes"], expected)

        data = json.loads(path.read_text(encoding="utf-8"))
        data["wire_shapes"][0][3][0][0] = board.BOARD.right
        path.write_text(json.dumps(data), encoding="utf-8")
        resumed = Sandbox(c, path, lambda: None)
        self.assertFalse(resumed.save_error)
        self.assertEqual(resumed.wires, g.wires)
        self.assertEqual(resumed.wire_shapes, {(second, 0): POINTS[:1]})
