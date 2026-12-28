"""Exercise the optional challenge through the real board and retained campaign."""

import json
from copy import deepcopy

from battery_quest.common.wiring import normalized_wire
from battery_quest.island import island_board as board
from battery_quest.island.ferry_lantern_activity import FERRY_SAVE, FerryLanternActivity
from battery_quest.island.ferry_lanterns import FERRY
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
        self.assertIsNotNone(activity.marked_case)
        bad_wire = normalized_wire(activity.pins["P"], activity.pins["L1"])
        self.assertIn(bad_wire, activity.wires)
        self.assertEqual(json.loads(save_path.read_text())["seed"], seed)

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
