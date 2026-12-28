"""Exercise the optional challenge through the real board and retained campaign."""

import json
from copy import deepcopy

from battery_quest.common.wiring import normalized_wire
from battery_quest.island import island_board as board
from battery_quest.island.ferry_lantern_activity import FERRY_SAVE, FerryLanternActivity
from battery_quest.island.ferry_lantern_goal import CASES
from battery_quest.island.ferry_lanterns import FERRY
from battery_quest.island.island_check import task_rect
from battery_quest.island.island_progress import write_progress
from tests.island.test_board_workspace import BoardWindowFixture, pg
from tests.island.test_ferry_lanterns import record, spare


class FerryLanternActivityTests(BoardWindowFixture):
    def show_finished_map(self, finished):
        self.g.best[FERRY] = 3
        self.g.drafts.completed[FERRY] = finished
        write_progress(self.g.path, self.g.best)
        self.g.drafts.flush()
        self.g.visit(1, stop=FERRY)
        self.g.entry = None
        self.frame()

    def test_finished_map_uses_a_copy_and_reloads_an_attempt(self):
        source = {**record(), "bits": {"C": 0, "B": 1, "A": 0}}
        self.show_finished_map(source)
        self.assertIsNone(self.g.number)
        original = {path: path.read_bytes() for path in (self.g.path, self.g.drafts.path)}
        self.key(pg.K_u)
        activity = self.app.campaign
        self.assertIsInstance(activity, FerryLanternActivity)
        self.assertEqual(activity.mode, "ferry_goal")
        save_path = self.g.path.with_name(FERRY_SAVE)
        seed = json.loads(save_path.read_text())["seed"]

        self.key(pg.K_3)
        self.key(pg.K_RETURN)
        self.assertEqual(activity.bits, {"A": 1, "B": 0, "C": 1})
        self.assertEqual(activity.mode, "play")
        self.use(board.point(activity.pins["P"]))
        self.use(board.point(activity.pins["L1"]))
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertEqual(sum(row.passed for row in activity.circuit.rows), 5)
        self.assertFalse(activity.won)
        self.assertEqual(activity.marked_case.inputs, "010")
        bad_wire = normalized_wire(activity.pins["P"], activity.pins["L1"])
        self.assertIn(bad_wire, activity.wires)
        self.assertEqual(json.loads(save_path.read_text())["seed"], seed)

        saved = save_path.read_bytes()
        self.key(pg.K_u)
        self.assertEqual(activity.goal.cases, CASES)
        self.assertEqual(activity.goal.cases[activity.goal.index][0], "010")
        self.key(pg.K_ESCAPE)
        self.assertEqual(activity.bits, {"A": 1, "B": 0, "C": 1})
        self.assertEqual(save_path.read_bytes(), saved)

        activity.show_map()
        self.player.meter_key(pg.K_RETURN)
        self.assertIsNone(self.g.entry)
        self.frame()
        self.assertIs(self.app.campaign, self.g)
        self.assertEqual(self.g.mode, "map")
        self.assertEqual(original, {path: path.read_bytes() for path in original})
        self.assertEqual(self.g.drafts.completed[FERRY], source)

        restored = FerryLanternActivity.open(self.g.c, self.g.path.parent, self.g.settings, None, lambda g: None)
        self.assertIn(bad_wire, restored.wires)
        self.assertIsNotNone(restored.marked_case)
        self.assertEqual(restored.bits, activity.bits)
        restored.request_entry(FERRY)
        self.assertNotIn(bad_wire, restored.wires)
        self.assertEqual(json.loads(save_path.read_text())["seed"], seed)

    def test_failed_both_docks_row_opens_as_an_extra_example_and_only_apply_changes_inputs(self):
        self.show_finished_map(record())
        self.key(pg.K_u)
        activity = self.app.campaign
        self.assertEqual(activity.goal.index, 0)
        self.key(pg.K_ESCAPE)

        # An XOR dock branch passes each caller alone. Only the two both-call rows fail.
        activity.set_page(1)
        activity.gates()
        activity.pick_gate("XOR")
        activity.place_in_view(next(board.positions(activity.pending_gate, activity.page)))
        for a, b in (("A", "G1a"), ("B", "G1b"), ("+", "G1+"), ("-", "G1-"), ("G1", "L1")):
            activity.wires[normalized_wire(activity.pins[a], activity.pins[b])] = "Auto"
        activity.update()
        self.frame()
        self.assertEqual(set(activity.circuit.failed_cases), {"110", "111"})
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertEqual(activity.marked_case.inputs, "110")
        saved = activity.drafts.path.read_bytes()
        before = activity.bits.copy()
        self.assertNotEqual(before, {"A": 1, "B": 1, "C": 0})

        self.key(pg.K_u)
        self.assertEqual(activity.goal.cases, (*CASES, ("110", "Tested row")))
        self.assertEqual(activity.goal.index, 5)
        self.key(pg.K_1)
        self.assertEqual(activity.goal.index, 0)
        self.click(activity.goal.choices[5].center)
        self.assertEqual(activity.goal.index, 5)
        self.key(pg.K_ESCAPE)
        self.assertEqual(activity.bits, before)
        self.assertEqual(activity.drafts.path.read_bytes(), saved)

        wires = activity.wires.copy()
        self.key(pg.K_u)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(activity.mode, "play")
        self.assertEqual(activity.bits, {"A": 1, "B": 1, "C": 0})
        self.assertEqual(activity.wires, wires)
        self.assertEqual(set(activity.circuit.failed_cases), {"110", "111"})

    def test_regular_victory_and_its_copy_keep_distinct_results(self):
        self.g.begin(FERRY)
        self.g.drafts.completed[FERRY] = deepcopy(record())
        self.g.drafts.restore(self.g)
        self.g.complete()
        self.frame(10)
        best = self.g.best.copy()
        wires = self.g.wires.copy()
        bonus = next(button for button in self.g.victory_buttons() if button.label == "Try two ferry lanterns")
        self.click(bonus.rect.center)
        activity = self.app.campaign
        self.assertIsInstance(activity, FerryLanternActivity)
        self.key(pg.K_ESCAPE)
        used = {h for wire in activity.wires for h in wire}
        source = spare(activity.pins["O"], used, range(10))
        self.use(board.point(source))
        self.use(board.point(activity.pins["L1"]))
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertTrue(activity.won)
        self.assertEqual(sum(row.passed for row in activity.circuit.rows), 8)
        self.assertEqual(self.g.best, best)
        self.assertEqual(self.g.wires, wires)
        self.assertTrue(self.g.won)
        onward = activity.victory_buttons()[2].rect.center
        self.click(onward, delay=.04)
        self.click(onward, delay=.04)
        self.assertIs(self.app.campaign, self.g)
        self.assertEqual(self.g.mode, "win")
        self.assertEqual(self.g.wires, wires)

    def test_tasks_goal_compares_the_failed_case_without_running_another_check(self):
        self.show_finished_map(record())
        self.key(pg.K_u)
        activity = self.app.campaign
        self.key(pg.K_3)
        self.key(pg.K_RETURN)
        self.use(board.point(activity.pins["B"]))
        self.use(board.point(activity.pins["L1"]))
        self.key(pg.K_RETURN)
        self.frame(10)
        failed = activity.marked_case.inputs
        bits = activity.bits.copy()
        saved = activity.drafts.path.read_bytes()

        for guide, keyboard in ((False, False), (False, True), (True, False)):
            with self.subTest(guide=guide, keyboard=keyboard):
                if self.ui.panels != guide:
                    self.key(pg.K_F2)
                self.key(pg.K_F4)
                self.assertEqual(self.ui.drawer, "tasks")
                if keyboard:
                    self.key(pg.K_RETURN)
                else:
                    self.use(task_rect(0, 1).center)
                self.assertEqual(activity.mode, "ferry_goal")
                self.assertEqual(activity.goal.cases[activity.goal.index][0], failed)
                self.key(pg.K_4)
                self.key(pg.K_ESCAPE)
                self.assertEqual(activity.bits, bits)
                self.assertEqual(activity.drafts.path.read_bytes(), saved)

        self.key(pg.K_F4)
        self.key(pg.K_u)
        self.assertEqual(activity.mode, "ferry_goal")
        self.key(pg.K_ESCAPE)
        self.assertEqual(activity.drafts.path.read_bytes(), saved)
        self.key(pg.K_RETURN, delay=.02)
        self.assertEqual(activity.mode, "flow")
