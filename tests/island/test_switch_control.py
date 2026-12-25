"""The physical slider, toolbar and number key must operate the same live circuit."""

from zlib import crc32

from battery_quest.island import board_pages, switch_control as panel
from battery_quest.island.island_editor import MOVE_TIP
from battery_quest.sandbox import sandbox_library
from tests.island.test_board_workspace import BoardWindowFixture, board, normalized_wire, pg, ui


class SwitchControlChecks(BoardWindowFixture):
    def example(self):
        self.g.open_logic_board()
        self.frame()
        s = self.g.sandbox
        s.replace_board("Lamp and switch")
        self.frame()
        return s

    def body(self, g):
        i = next(i for i, m in enumerate(g.level.modules) if m.label == "Closed switch")
        return board.body(g, i)

    def tap(self, rect, delay=.015):
        pos = self.ui.project(rect.center)
        self.assertIsNotNone(pos)
        self.move(pos)
        self.frame(.025)
        self.click(pos, delay)

    def connect(self, g, a, b):
        for pin in (a, b):
            self.use(board.point(g.pins[pin]))

    def check(self):
        self.key(pg.K_RETURN)
        self.frame(12)
        self.frame()

    def test_drawbridge_can_finish_from_the_toolbar_and_physical_switch(self):
        self.begin(3, True)
        g = self.g
        before = g.snapshot(), len(g.past)
        self.assertEqual(self.ui.project(panel.BRIDGE.center), ui.QUICK.center)
        self.tap(panel.BRIDGE)
        self.assertTrue(g.switch_open and g.can_record)
        self.assertTrue(g.drafts.boards[3]["switch_open"])
        self.check()
        self.assertEqual(g.stage, 1)
        self.key(pg.K_F2)
        self.tap(self.body(g))
        self.assertTrue(g.can_record and not g.switch_open)
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.check()
        self.assertEqual(g.stage, 2)
        self.check()
        self.assertEqual((g.mode, g.rating), ("win", 3))

    def test_remote_switch_travels_even_when_the_slider_is_on_a_different_board(self):
        self.begin(3, True)
        g = self.g
        self.tap(board_pages.ADD)
        for guide in False, True:
            if guide != self.ui.panels:
                self.key(pg.K_F2)
            self.tap(panel.BRIDGE)
            self.frame(.043)
            position = g.motion.position(g, None, g.switch_open)
            self.assertTrue(0 < position < 1)
            self.assertTrue(g.switch_open)
            self.player.meter_key(pg.K_1)
            self.frame(0)
            self.assertEqual(g.motion.position(g, None, g.switch_open), position)
            self.frame(.35)
            self.assertEqual((g.page, g.switch_open, g.stage), (1, False, 0))
            self.assertEqual(g.motion.position(g, None, g.switch_open), 0)

    def test_a_direct_short_stays_marked_until_the_wire_is_removed(self):
        self.begin(3, True)
        g = self.g
        before = g.snapshot()
        self.connect(g, "+", "-")
        self.check()
        short = normalized_wire(g.pins["+"], g.pins["-"])
        self.assertEqual(g.wire_marker, short)
        saved = g.indication, g.snapshot(), len(g.past)
        for rect in (self.body(g), panel.BRIDGE, None):
            if rect is not None:
                self.tap(rect)
            else:
                self.key(pg.K_KP1)
            self.assertFalse(g.switch_open)
            self.assertEqual((g.indication, g.snapshot(), len(g.past)), saved)
            self.assertEqual(g.wire_marker, short)
            self.assertIn("marked wire", g.input_message)
            self.assertTrue(g.alert and g.circuit.short)
        self.use((827, 693))
        self.assertEqual(g.snapshot(), before)
        self.tap(panel.BRIDGE)
        self.assertTrue(g.switch_open and g.can_record)

    def test_opening_the_switch_is_allowed_when_it_is_the_short(self):
        self.begin(3)
        g = self.g
        self.connect(g, "+", "S1")
        self.connect(g, "S2", "-")
        self.check()
        self.assertTrue(g.circuit.short)
        self.assertIsNone(g.wire_marker)
        self.tap(panel.BRIDGE)
        self.assertTrue(g.switch_open)
        self.assertFalse(g.circuit.short)

    def test_loose_wire_and_selected_wire_do_not_get_cleared_by_live_controls(self):
        self.begin(3, True)
        g = self.g
        self.use(board.point(g.pins["+"]))
        for key in (pg.K_1, pg.K_KP1):
            self.key(key)
            self.assertEqual(g.start, g.pins["+"])
            self.assertFalse(g.switch_open)
        self.tap(panel.BRIDGE)
        self.assertEqual(g.start, g.pins["+"])
        self.assertIn("Finish the wire", g.input_message)
        self.key(pg.K_ESCAPE)
        self.connect(g, "S1", "S2")
        self.connect(g, "S1", "S2")
        wire = normalized_wire(g.pins["S1"], g.pins["S2"])
        self.assertEqual(g.selected, wire)
        self.tap(self.body(g))
        self.assertEqual(g.selected, wire)
        self.assertFalse(g.switch_open)

    def test_probe_changes_are_live_but_a_lifted_probe_keeps_its_reading(self):
        s = self.example()
        self.key(pg.K_m)
        self.connect(s, "S2", "-")
        saved = s.snapshot(), s.tips.copy(), s.manual_reading
        self.assertEqual(s.manual_reading, "5.00 V")
        self.tap(panel.METER)
        self.assertTrue(s.switch_open)
        self.assertIn("Floating red", s.manual_reading)
        self.assertEqual(s.tips, saved[1])
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((s.snapshot(), s.tips, s.manual_reading), saved)
        self.tap(MOVE_TIP[0])
        before = len(s.past)
        self.tap(panel.METER)
        self.assertIn("Place the probe", s.input_message)
        self.key(pg.K_1)
        self.assertEqual((s.snapshot(), s.tips, s.manual_reading), saved)
        self.assertEqual((len(s.past), s.moving_tip), (before, 0))

    def test_sandbox_warning_survives_clicks_and_disappears_after_repair(self):
        s = self.example()
        self.key(pg.K_1)
        self.connect(s, "S2", "-")
        self.check()
        self.assertIn("short", s.message)
        before = s.snapshot(), s.indication, len(s.past)
        self.tap(panel.LOGIC)
        self.assertIn("Closing would short", s.input_message)
        self.tap(self.body(s))
        self.key(pg.K_KP1)
        self.assertEqual((s.snapshot(), s.indication, len(s.past)), before)
        self.assertTrue(s.alert and s.switch_open)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertFalse(s.switch_pause)
        self.key(pg.K_KP1)
        self.assertTrue(s.is_lit("A1"))
        self.assertFalse(s.circuit.short)

    def test_only_switch_uses_one_until_a_logic_button_is_placed(self):
        s = self.example()
        self.key(pg.K_1, repeat=True)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.assertFalse(s.switch_open)
        self.key(pg.K_F2)
        self.tap(sandbox_library.card("button"))
        self.use(board.block(0).center)
        self.key(pg.K_1)
        self.assertEqual(s.bits, {"A": 1})
        self.assertFalse(s.switch_open)
        self.assertNotIn(panel.LOGIC, [box for box, _ in s.c.targets])

    def test_reduced_motion_holds_the_final_contact_while_normal_mode_animates(self):
        s = self.example()
        for steady in (False, True):
            self.app.settings["reduced_motion"] = s.c.reduced_motion = steady
            self.tap(panel.LOGIC)
            x, y = self.ui.project(panel.LOGIC.center)
            rect = pg.Rect(x - 142, y - 15, 48, 30)
            frames = set()
            for _ in range(9):
                self.frame(.021)
                frames.add(crc32(pg.image.tobytes(s.c.screen.subsurface(rect), "RGB")))
            self.assertTrue(len(frames) == 1 if steady else len(frames) >= 3, (steady, len(frames)))
            self.assertEqual(s.motion.position(s, None, s.switch_open), int(s.switch_open))

    def test_practice_cancels_an_incomplete_slider_press_and_the_next_press_still_works(self):
        self.begin(3, True)
        g = self.g
        pos = self.ui.project(self.body(g).center)
        self.press(pos)
        self.frame(.02)
        self.key(pg.K_F1)
        self.release(pos)
        self.key(pg.K_ESCAPE)
        self.assertFalse(g.switch_open)
        self.assertIsNone(g.switch_press)
        self.tap(panel.BRIDGE)
        self.assertTrue(g.switch_open)
