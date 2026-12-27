"""A paused campaign check can show the guide without moving the playhead."""

from unittest.mock import patch

from battery_quest.island import replay_controls as controls, replay_gates, replay_guide
from battery_quest.workbench import board_workspace as ui
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class ReplayLayout(BoardWindowFixture):
    def start(self, *, steady=False, docked=False):
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        self.begin(14, wired=True)
        if docked:
            self.key(pg.K_F2)
        for key in (pg.K_1, pg.K_2, pg.K_3):
            self.key(key)
        self.key(pg.K_RETURN, .01)
        self.assertNotIn("guide", self.ui.controls)
        self.key(pg.K_p)
        self.key(pg.K_TAB)
        self.assertEqual(self.ui.controls["guide"], ui.REPLAY_GUIDE)
        self.assertIsNotNone(replay_gates.focus(g))
        return g

    def gate_at(self, pin):
        gate = next(m for m in self.g.circuit.blocks if m.pins[-1] == pin)
        return board.body(self.g, self.g.level.modules.index(gate)).center

    def test_open_after_a_long_pause_and_swap_gates_at_the_same_instant(self):
        g = self.start()
        self.use(self.gate_at("T"))
        self.frame(14)
        before = g.flow, g.flow_phase, g.snapshot(), g.bits.copy(), g.stage, g.hints
        with patch.object(replay_guide, "reply_pose", wraps=replay_guide.reply_pose) as pose:
            self.frame(4)
            pose.assert_not_called()
            self.key(pg.K_F2, .04)
            self.assertEqual(pose.call_args.args[2], 0)
        self.assertEqual(replay_gates.focus(g).pins[-1], "T")
        self.assertLess(0, self.ui.extent)
        self.assertLess(self.ui.extent, 1)
        self.use(self.gate_at("P"))
        self.assertEqual(self.ui.board_frame(), ui.BOARD)
        self.assertEqual(replay_gates.focus(g).pins[-1], "P")
        self.click(ui.REPLAY_GUIDE.center, delay=.05)
        self.assertTrue(0 < self.ui.extent < 1)
        self.assertEqual(self.ui.locate(self.ui.project(self.gate_at("P"))), self.gate_at("P"))
        self.frame()
        self.assertEqual(self.ui.board_frame(), ui.LARGE)
        self.assertEqual(replay_gates.focus(g).pins[-1], "P")
        self.assertEqual((g.flow, g.flow_phase, g.snapshot(), g.bits, g.stage, g.hints), before)
        self.use(controls.PAUSE.center, delay=.01)
        self.assertFalse(g.flow_paused)
        self.assertNotIn("guide", self.ui.controls)

    def test_steady_switch_is_immediate_in_both_directions_and_keeps_the_chosen_view(self):
        g = self.start(steady=True, docked=True)
        before = g.flow_phase, replay_gates.focus(g), g.snapshot()
        for target in (ui.LARGE, ui.BOARD, ui.LARGE):
            self.click(ui.REPLAY_GUIDE.center, delay=.001)
            self.assertEqual(self.ui.board_frame(), target)
            self.assertEqual((g.flow_phase, replay_gates.focus(g), g.snapshot()), before)
        self.click(ui.QUICK.center)
        self.assertEqual((g.mode, self.ui.panels, g.snapshot()), ("play", False, before[-1]))

    def test_a_queued_click_or_key_cannot_reuse_the_previous_layout(self):
        g = self.start()
        gate = replay_gates.focus(g)
        self.key(pg.K_F2, repeat=True)
        self.key(pg.K_F2, mod=pg.KMOD_CTRL)
        self.assertFalse(self.ui.panels)
        send = self.player.meter_key
        send(pg.K_F2)
        send(pg.K_F2)
        self.press(ui.PRIMARY.center)
        self.press(ui.REPLAY_GUIDE.center)
        send(pg.K_TAB)
        send(pg.K_p)
        self.frame()
        self.assertTrue(g.flow_paused and self.ui.panels)
        self.assertEqual(replay_gates.focus(g), gate)
        send(pg.K_ESCAPE)
        send(pg.K_F2)
        self.press(ui.REPLAY_GUIDE.center)
        self.frame()
        self.assertEqual((g.mode, self.ui.panels), ("play", True))

    def test_step_then_toggle_waits_for_the_new_stage_to_be_visible(self):
        self.begin(1, wired=True)
        self.key(pg.K_RETURN, .03)
        self.key(pg.K_F2, .01)
        self.assertFalse(self.ui.panels)
        self.player.meter_key(pg.K_RIGHT)
        self.player.meter_key(pg.K_F2)
        self.frame()
        self.assertFalse(self.ui.panels)
        self.key(pg.K_F2)
        self.assertTrue(self.ui.panels)
        self.use(controls.NEXT.center)
        self.assertTrue(self.g.flow_paused)
        self.use(ui.CHECK.center)
        self.assertEqual(self.g.mode, "win")
