"""The ferry comparison reads the selected row but only Apply may request board changes."""

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch

from battery_quest.island import ferry_lantern_goal as goal
from battery_quest.island.island_circuit import Reading
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_levels import led, with_gates
from tests.island.test_board_workspace import BoardWindowFixture, pg


class LanternGoalTests(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        # Put the dock first physically and a spare gate last. Pin names determine lamp order.
        base = ALL_LEVELS[27]
        modules = (led("L1 K1", green=True, fixture="post"), *base.modules)
        table = ("00", "00", "01", "11", "01", "11", "01", "11")
        level = with_gates(replace(base, modules=modules, outputs=("L", "L1"), table=table), ("OR",))
        rows = [Reading(f"{i:03b}", target, target[0] + "?", {}, set(), set()) for i, target in enumerate(table)]
        self.host = SimpleNamespace(
            c=self.g.c, mode="ferry_goal", drawn_mode="ferry_goal", input_pause="",
            bits={"A": 0, "B": 1, "C": 1}, circuit=SimpleNamespace(rows=rows), level=level,
            close_ferry_goal=Mock(),
        )
        self.panel = goal.FerryLanternGoal(self.host)

    def send(self, key, **kwargs):
        self.panel.event(pg.event.Event(pg.KEYDOWN, key=key, **kwargs))

    def tap(self, rect):
        self.panel.event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=rect.center))

    def test_all_five_examples_and_only_the_displayed_pattern_can_be_applied(self):
        for i, pattern in enumerate(("100", "010", "101", "001", "000")):
            with self.subTest(pattern=pattern):
                self.host.close_ferry_goal.reset_mock()
                self.panel = goal.FerryLanternGoal(self.host)
                self.send(pg.K_RETURN)
                self.panel.draw()
                self.send(pg.K_1 + i)
                if i:
                    self.send(pg.K_KP_ENTER)
                    self.tap(goal.APPLY)
                self.host.close_ferry_goal.assert_not_called()
                self.panel.draw()
                self.send(pg.K_KP_ENTER)
                self.send(pg.K_RETURN)
                self.host.close_ferry_goal.assert_called_once_with(pattern)
                self.assertEqual(self.host.bits, {"A": 0, "B": 1, "C": 1})

    def test_small_window_shows_both_named_lamps_unknown_and_unsafe(self):
        self.host.c.small_window = self.host.c.reduced_motion = True
        self.host.circuit.rows[5].actual = "!?"
        self.panel.draw()
        self.tap(self.panel.choices[2])
        with patch.object(goal, "lamp_card", wraps=goal.lamp_card) as cards:
            self.panel.draw()
        self.assertEqual([(args[1].pins[0], args[3]) for args, _ in cards.call_args_list],
                         [("L", "1"), ("L1", "1"), ("L", "!"), ("L1", "?")])
        self.tap(goal.APPLY)
        self.host.close_ferry_goal.assert_called_once_with("101")

    def test_short_keeps_goal_visible_and_paused_input_keeps_back_available(self):
        self.host.circuit.rows.clear()
        self.host.input_pause = "Finish the wire or press Esc."
        self.panel = goal.FerryLanternGoal(self.host)
        self.host.input_pause = ""
        with patch.object(goal, "lamp_card", wraps=goal.lamp_card) as cards:
            self.panel.draw()
        self.assertEqual([args[3] for args, _ in cards.call_args_list], ["0", "1", "?", "?"])
        self.send(pg.K_RETURN)
        self.tap(goal.APPLY)
        self.host.close_ferry_goal.assert_not_called()
        self.tap(goal.BACK)
        self.host.close_ferry_goal.assert_called_once_with(None)

    def test_repeat_modified_and_stale_presses_do_not_change_the_board(self):
        self.panel.draw()
        self.send(pg.K_2, repeat=True)
        self.send(pg.K_3, mod=pg.KMOD_SHIFT)
        self.send(pg.K_ESCAPE, mod=pg.KMOD_CTRL)
        self.send(pg.K_RETURN, repeat=True)
        self.host.drawn_mode = "play"
        self.tap(goal.APPLY)
        self.host.close_ferry_goal.assert_not_called()
        self.assertEqual(self.panel.index, 0)
        self.host.drawn_mode = "ferry_goal"
        self.send(pg.K_KP5)
        self.assertEqual(self.panel.index, 4)
        self.send(pg.K_ESCAPE)
        self.host.close_ferry_goal.assert_called_once_with(None)

    def test_selected_failed_row_is_labeled_without_replacing_the_preview_or_live_heading(self):
        self.host.c.small_window = self.host.c.reduced_motion = True
        self.panel = goal.FerryLanternGoal(self.host, tested="110")
        with patch.object(goal, "center", wraps=goal.center) as labels:
            self.panel.draw()
        self.assertIn("Tested inputs", [call.args[1] for call in labels.call_args_list])
        self.assertIn("Board preview", [call.args[1] for call in labels.call_args_list])
        self.send(pg.K_1)
        self.send(pg.K_KP6)
        self.assertEqual(self.panel.index, 5)
        self.host.bits = {"A": 1, "B": 1, "C": 0}
        with patch.object(goal, "center", wraps=goal.center) as labels:
            self.panel.draw()
        self.assertIn("Tested inputs", [call.args[1] for call in labels.call_args_list])
        self.assertIn("This board", [call.args[1] for call in labels.call_args_list])
