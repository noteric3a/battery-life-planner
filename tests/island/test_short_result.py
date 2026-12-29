"""The repair strip describes the actual change while keeping the editor interactive."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, normalized_wire
from battery_quest.island import short_result
from battery_quest.island.island_editor import MOVE_TIP
from battery_quest.island.wire_controls import REMOVE_MARKED
from battery_quest.sandbox.sandbox_library import RUN
from tests.island.test_board_workspace import BUILDS, BoardWindowFixture, board, build, pg


class ShortResult(BoardWindowFixture):
    def connect(self, a, b):
        for h in (a, b):
            self.use(board.point(h), delay=.06)
        self.assertIn(normalized_wire(a, b), self.g.wires)

    def bridge(self, col=14):
        self.connect(hole(0, col, TOP_PLUS), hole(0, col, TOP_MINUS))
        self.assertEqual(self.g.circuit.short_drivers, ("+", "-"))

    def remove_marked(self):
        self.key(pg.K_RETURN)
        self.assertTrue(self.g.wire_marker)
        count = len(self.g.past)
        pos = self.ui.project(REMOVE_MARKED.center)
        for _ in range(2):
            self.player.click(pos)
        self.frame(.03)
        self.assertEqual(len(self.g.past), count + 1)
        self.assertIsNone(self.g.wire_marker)

    def labels(self, delay=.05):
        with patch.object(board_text, "show", wraps=board_text.show) as draw:
            self.frame(delay)
        return [call.args[2] for call in draw.call_args_list if pg.Rect(call.args[1]).y == 678]

    def test_relight_and_reopen_with_real_history_and_reduced_motion(self):
        self.begin(1, wired=True)
        g = self.g
        good = g.snapshot()
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            self.bridge()
            shorted = g.snapshot()
            self.remove_marked()
            self.assertEqual(g.snapshot(), good)
            self.assertTrue(g.is_lit("A"))
            box = pg.Rect(self.ui.project((32, 678)), (566, 34))
            frames = set()
            for _ in range(7):
                self.assertEqual(self.labels(.07), ["Short cleared", "Lamp on"])
                frames.add(pg.image.tobytes(g.c.screen.subsurface(box), "RGB"))
            self.assertEqual(len(frames) == 1, steady)
            self.move(self.ui.project(board.point(g.pins["A"])))
            self.assertNotIn("Short cleared", self.labels())
            self.move((4, 420))
            self.key(pg.K_z, mod=pg.KMOD_CTRL)
            self.assertEqual(g.snapshot(), shorted)
            self.assertEqual(self.labels(), ["Short circuit", "Check again"])
            self.key(pg.K_y, mod=pg.KMOD_CTRL)
            self.assertEqual(self.labels(), ["Short cleared", "Lamp on"])
            self.assertEqual(g.snapshot(), good)
            self.assertNotIn("Short cleared", self.labels(short_result.DURATION))
            self.assertEqual(g.hints, 0)

    def test_an_open_path_or_bare_led_does_not_get_a_lit_badge(self):
        for plan, detail in (("+ A", "Check wiring"), ("+ A, K -", "LED needs a resistor")):
            self.begin(1)
            g = self.g
            for a, b in build(g.pins, plan, alternate=True):
                self.connect(a, b)
            self.bridge()
            self.remove_marked()
            self.assertFalse(g.is_lit("A"))
            self.assertEqual(self.labels(), ["Short cleared", detail])

    def test_short_cleared_before_first_connection_points_back_to_wiring(self):
        self.player.click_stop(0)
        self.frame()
        self.key(pg.K_ESCAPE, .8)
        g = self.g

        self.bridge()
        self.remove_marked()
        self.assertTrue(g.check_paused)
        self.assertEqual(self.labels(), ["Short cleared", "Start a wire"])

        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(self.labels(), ["Short circuit", "Check again"])
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertEqual(self.labels(), ["Short cleared", "Start a wire"])

        self.connect(hole(0, 12, TOP_PLUS), hole(0, g.pins["R1"][2], 2))
        self.assertFalse(g.check_paused)
        self.assertNotIn("Start a wire", self.labels())

    def test_two_independent_bridges_need_two_removals(self):
        self.begin(1, wired=True)
        self.bridge(2)
        self.bridge(26)
        self.remove_marked()
        self.assertTrue(self.g.circuit.short)
        self.assertEqual(self.labels(), ["Short remains", "Check again"])
        self.remove_marked()
        self.assertEqual(self.labels(), ["Short cleared", "Lamp on"])

    def test_changed_driver_pair_is_named_without_fake_rail_symbols(self):
        self.begin(8)
        g = self.g
        for a, b in build(g.pins, BUILDS[8], alternate=True):
            self.connect(a, b)
        self.bridge()
        self.connect(g.pins["A"], g.pins["B"])
        self.remove_marked()
        self.assertEqual(g.circuit.short_drivers, ("A", "B"))
        self.assertFalse(g.short_result.supply)
        self.assertEqual(self.labels(), ["Source conflict", "A and B joined"])
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(g.short_result.supply)
        self.assertEqual(self.labels(), ["Short circuit", "Check again"])
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.remove_marked()
        self.assertEqual(self.labels(), ["Conflict cleared", "Lamp off"])
        self.key(pg.K_1)
        self.assertIsNone(g.short_result)
        self.key(pg.K_2)
        self.assertTrue(g.is_lit("L"))
        self.assertNotIn("Lamp off", self.labels())

    def test_ordinary_wire_edits_keep_their_normal_instructions(self):
        self.begin(1, wired=True)
        self.g.remove(next(iter(self.g.wires)))
        self.assertIsNone(self.g.short_result)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(self.g.is_lit("A"))
        self.assertIsNone(self.g.short_result)

    def test_floating_tip_keeps_its_reading_and_move_highlight_after_removal(self):
        self.g.open_logic_board()
        game = self.g.sandbox
        self.frame()
        for row in (TOP_PLUS, TOP_MINUS):
            self.use(board.point(hole(0, 14, row)))
        self.key(pg.K_m)
        tips = [hole(0, 2, TOP_PLUS), hole(0, 9, 7)]
        for h in tips:
            self.use(board.point(h))
        self.use(RUN.center)
        self.assertIn("short", game.manual_reading.lower())
        self.use(REMOVE_MARKED.center)
        self.assertEqual(game.tips, tips)
        self.assertEqual(game.manual_reading, "Floating black probe. This strip has no reference.")
        self.assertEqual(game.probe_focus, "Move black")
        self.assertEqual(self.labels(), ["Short cleared", "Wire removed"])
        self.move(self.ui.project(MOVE_TIP[1].center))
        self.assertNotIn("Short cleared", self.labels())
        self.use(MOVE_TIP[1].center)
        self.assertEqual(game.moving_tip, 1)
        self.assertNotIn("Short cleared", self.labels())
        self.key(pg.K_ESCAPE)
        self.move((4, 420))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(game.tips, tips)
        self.assertIn("short", game.manual_reading.lower())
        self.assertEqual(self.labels(), ["Short circuit", "Check again"])
        self.key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertEqual(game.manual_reading, "Floating black probe. This strip has no reference.")
        self.assertEqual(self.labels(), ["Short cleared", "Wire removed"])
