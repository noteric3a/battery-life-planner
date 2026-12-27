"""Keep a queued board click off traces that Tidy has yet to paint."""

from unittest.mock import patch

from battery_quest.common.wiring import TOP_PLUS, hole, normalized_wire, strip
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class TidyHandoff(BoardWindowFixture):
    def raw_click(self, pos, button=1):
        self.move(pos)
        self.press(pos, button)
        self.release(pos, button)

    def test_first_painted_routes_own_clicks_in_campaign(self):
        for steady, docked, from_tools in ((False, False, False), (True, True, False), (False, False, True)):
            with self.subTest(steady=steady, docked=docked, from_tools=from_tools):
                self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
                if self.ui.panels:
                    self.key(pg.K_F2)
                self.begin(8, wired=True)
                if docked:
                    self.key(pg.K_F2)
                g = self.g
                old = list(g.wires.items())
                point = (706, 475)
                click = self.ui.project(point)
                old_wire = board.wire_at(g, point)
                self.assertIsNotNone(click)
                self.assertIsNotNone(old_wire)
                key = self.player.meter_key
                if from_tools:
                    self.key(pg.K_F5, .55)
                    self.assertFalse(self.ui.cover.collidepoint(click))
                    self.raw_click(self.ui.tidy_control.center)
                else:
                    key(pg.K_l, mod=pg.KMOD_CTRL)
                tidied = list(g.wires.items())
                self.assertNotEqual(tidied, old)
                new_wire = board.wire_at(g, point)
                self.assertIsNotNone(new_wire)
                self.assertNotEqual(tuple(map(strip, new_wire)), tuple(map(strip, old_wire)))
                state = g.snapshot(), tuple(g.past), tuple(g.future)
                self.raw_click(click, 3)
                self.raw_click(click)
                self.assertEqual((g.snapshot(), tuple(g.past), tuple(g.future)), state)
                self.assertIsNone(g.selected)
                self.assertIsNone(g.start)
                self.assertIn("Tidied", g.input_message)

                key(pg.K_w)
                aim = self.ui.contacts.target
                self.assertIsNotNone(aim)
                key(pg.K_RIGHT)
                self.assertNotEqual(self.ui.contacts.target, aim)
                key(pg.K_ESCAPE)
                key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual(list(g.wires.items()), old)
                key(pg.K_y, mod=pg.KMOD_CTRL)
                self.assertEqual(list(g.wires.items()), tidied)
                self.frame()
                self.raw_click(self.ui.project(point), 3)
                self.assertEqual(list(g.wires.items()), [(w, ink) for w, ink in tidied if w != new_wire])

    def test_presses_arriving_during_routing_are_handled_before_paint(self):
        self.begin(8, wired=True)
        g = self.g
        old = g.wires.copy()
        point = (706, 475)
        pos = self.ui.project(point)
        tidy = pg.event.Event(pg.KEYDOWN, key=pg.K_l, mod=pg.KMOD_CTRL)
        press = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=pos, button=3)
        release = pg.event.Event(pg.MOUSEBUTTONUP, pos=pos, button=3)
        aim = pg.event.Event(pg.KEYDOWN, key=pg.K_w, mod=0)
        batches = [[tidy], [press, release, aim], [press, release]]
        with patch("pygame.event.get", side_effect=batches):
            self.app.poll_input()
            self.assertNotEqual(g.wires, old)
            self.assertEqual(len(g.wires), len(old))
            self.assertIsNotNone(self.ui.contacts.target)
            self.player.meter_key(pg.K_ESCAPE)
            self.frame()
            tidied = g.wires.copy()
            del tidied[board.wire_at(g, point)]
            self.app.poll_input()
            self.assertEqual(g.wires, tidied)

    def test_press_during_redraw_cannot_cut_the_new_wire_before_display_flip(self):
        self.begin(8, wired=True)
        g = self.g
        point = (706, 475)
        pos = self.ui.project(point)
        tidy = pg.event.Event(pg.KEYDOWN, key=pg.K_l, mod=pg.KMOD_CTRL)
        press = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=pos, button=3)
        release = pg.event.Event(pg.MOUSEBUTTONUP, pos=pos, button=3)
        aim = pg.event.Event(pg.KEYDOWN, key=pg.K_w, mod=0)
        batches = [[tidy], [], [press, release, aim], [], [press, release]]
        with patch("pygame.event.get", side_effect=batches):
            self.app.poll_input()
            tidied = g.wires.copy()
            self.app.present(.04)
            self.app.poll_input()
            self.assertEqual(g.wires, tidied)
            self.assertIsNotNone(self.ui.contacts.target)
            self.player.meter_key(pg.K_ESCAPE)
            del tidied[board.wire_at(g, point)]
            self.app.poll_input()
            self.assertEqual(g.wires, tidied)

    def test_sandbox_only_blocks_presses_until_the_new_board_is_painted(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        wire = normalized_wire(hole(0, 2, TOP_PLUS), hole(0, 25, 2))
        for contact in wire:
            self.use(board.point(contact))
        self.assertIn(wire, g.wires)
        self.player.meter_key(pg.K_l, mod=pg.KMOD_CTRL)
        new_wire, = g.wires
        self.assertNotEqual(new_wire, wire)
        target = self.ui.project(board.point(new_wire[-1]))
        self.assertIsNotNone(target)
        self.raw_click(target, 3)
        self.assertEqual(list(g.wires), [new_wire])
        self.frame()
        self.raw_click(target, 3)
        self.assertFalse(g.wires)

    def test_no_op_tidy_does_not_lock_the_old_board(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        wire = normalized_wire(hole(0, 2, 0), hole(0, 3, 0))
        for contact in wire:
            self.use(board.point(contact))
        self.assertIn(wire, g.wires)
        self.player.meter_key(pg.K_l, mod=pg.KMOD_CTRL)
        self.assertIn("No shorter", g.input_message)
        self.raw_click(self.ui.project(board.point(wire[0])), 3)
        self.assertFalse(g.wires)
