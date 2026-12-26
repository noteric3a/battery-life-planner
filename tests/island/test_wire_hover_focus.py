"""Follow one crowded-board jumper without changing the wire tools."""

from itertools import pairwise
from unittest.mock import patch

from battery_quest.common.wiring import hole, normalized_wire, strip
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP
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
