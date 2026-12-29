"""A first click on rail insulation should explain that a jumper needs a hole."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole
from battery_quest.island.island_editor import WIRE_ENDS
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui


class RailGapCue(BoardWindowFixture):
    def gap(self):
        g = self.g
        for col in range(board.RAIL_COLUMNS[0], board.RAIL_COLUMNS[-1]):
            point = board.point(hole(g.page, col, TOP_PLUS))
            if col in board.RAIL_COLUMNS or not g.view.crop.collidepoint(point):
                continue
            target = self.ui.project(g.view.screen(point))
            if target and board.target_at(g, point) == (None, None):
                return target, board.rail_gap(point, g.page)
        self.fail("No exposed rail gap on this board")

    def state(self):
        g = self.g
        return (g.snapshot(), g.past[:], g.future[:], g.hints, g.alert, g.message,
                g.indication, g.marked_case, g.marked_wire, g.selected)

    def test_first_gap_click_shows_the_socket_cue_and_never_starts_a_jumper(self):
        for panels in (False, True):
            with self.subTest(panels=panels), patch.object(pg.display, "get_window_size", return_value=(640, 480)):
                self.begin(7)
                if panels:
                    self.key(pg.K_F2)
                self.assertEqual(self.ui.panels, panels)
                g = self.g
                target, nearby = self.gap()
                original = self.state()
                with patch.object(board_text, "show", wraps=board_text.show) as text:
                    self.click(target)
                self.assertEqual(self.state(), original)
                self.assertIsNone(g.start)
                self.assertEqual(g.input_notice.contact, nearby)
                self.assertIn("No hole here", g.input_message)
                self.assertIn(g.input_message, [call.args[2] for call in text.call_args_list])

                self.use(g.view.screen(board.point(nearby)))
                self.assertEqual(g.start, nearby)
                self.assertIsNone(g.input_notice)
                self.assertEqual(g.snapshot(), original[0])
                self.key(pg.K_ESCAPE)
                held = hole(g.page, nearby[2], TOP_MINUS)
                self.use(g.view.screen(board.point(held)))
                with patch.object(board_text, "show", wraps=board_text.show) as text:
                    self.click(target)
                self.assertEqual(g.start, held)
                self.assertEqual(g.message, "No hole here. Your first end is still in place.")
                self.assertEqual(g.indication[0], board.point(nearby))
                self.assertIn("Choose a square hole or the rail label. Esc cancels.", g.indication[2])
                self.assertNotIn("same rail", g.indication[2])
                self.assertIn(g.indication[2], [call.args[2] for call in text.call_args_list])
                self.key(pg.K_ESCAPE)
                self.assertIsNone(g.start)
                self.assertEqual(g.snapshot(), original[0])

    def test_first_gap_click_keeps_a_checked_fault_in_place(self):
        self.begin(7)
        self.key(pg.K_RETURN)
        if self.g.mode == "flow":
            self.key(pg.K_SPACE)
        g = self.g
        self.assertEqual(g.mode, "play")
        self.assertTrue(g.alert and g.indication)
        fault = self.state(), g.checked_hole
        self.click(self.gap()[0])
        self.assertEqual((self.state(), g.checked_hole), fault)
        self.assertIn("Click a square hole or the rail label", g.input_message)

    def test_tutorial_check_after_a_miss_keeps_the_end_in_hand(self):
        for guide in (False, True):
            with self.subTest(guide=guide):
                self.begin(0)
                g = self.g
                g.dock.prepare_wiring()
                self.frame()
                if guide:
                    self.key(pg.K_F2)
                for pin in ("+", "R1", "R2", "A"):
                    self.use(board.point(g.pins[pin]))
                self.assertFalse(g.check_paused)
                self.use(board.point(g.pins["K"]))
                for check in (lambda: self.key(pg.K_RETURN), lambda: self.use(ui.CHECK.center)):
                    self.click(self.gap()[0])
                    self.assertEqual(g.start, g.pins["K"])
                    self.assertIn("first end is still in place", g.message)
                    before = g.snapshot(), g.past[:], g.future[:], g.indication

                    check()
                    self.assertEqual(g.start, g.pins["K"])
                    self.assertTrue(g.check_paused)
                    self.assertIn("other end", g.message)
                    self.assertEqual((g.snapshot(), g.past, g.future, g.indication), before)
                    self.assertEqual(g.mode, "play")

                self.use(board.point(g.pins["-"]))
                self.assertTrue(g.ready)
                self.assertFalse(g.check_paused)
                self.key(pg.K_RETURN)
                self.assertEqual(g.mode, "flow")

    def test_first_gap_click_keeps_the_selected_wire_and_its_edit_tools(self):
        self.begin(7, wired=True)
        g = self.g
        wire = next(iter(g.wires))
        for h in wire:
            self.use(board.point(h))
        self.assertEqual(g.selected, wire)
        before = self.state()
        self.click(self.gap()[0])
        self.assertEqual(self.state(), before)
        self.assertIsNone(g.start)
        self.assertIn("No hole here", g.input_message)
        self.use(WIRE_ENDS[0].center)
        self.assertEqual(g.moving_wire, wire)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.moving_wire)
        self.assertEqual(g.snapshot(), before[0])
