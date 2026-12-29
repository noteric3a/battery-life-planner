"""Round trips and failure recovery for the sandbox autosave."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from battery_quest.common.wiring import hole, normalized_wire, strip
from battery_quest.island.island_circuit import pin_holes
from battery_quest.island.island_drafts import valid_slots
from battery_quest.sandbox.sandbox_circuit import make_level
from battery_quest.sandbox.sandbox_save import RECENT_LIMIT, load, recent, remember, save


class SandboxSaveTests(unittest.TestCase):
    """Exercise autosave, recovery copies and invalid sandbox files."""

    def setUp(self):
        """Prepare an isolated save path and a build with nonconsecutive part IDs."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "results" / "sandbox.json"
        self.game = SimpleNamespace(
            keys=["button", "red", "switch", "r330", "green"],
            ids=[2, 3, 1, 1, 1],
            slots=[0, 1, 2, 3, 1200],
            pages=101,
            page=100,
            bits={"B": 1},
            switch_open=True,
            ink="Blue",
            wires={
                normalized_wire(hole(100, 3, 3), hole(0, 0, -2)): "Auto",
                normalized_wire(hole(0, 4, 7), hole(0, 17, 6)): "Violet",
            },
        )

    def test_sparse_ids_and_cross_board_wires(self):
        """Round-trip the exact device IDs and jumpers spanning multiple boards."""
        self.assertIsNone(load(self.path))
        save(self.path, self.game)
        self.assertEqual(load(self.path), vars(self.game))

    def test_old_button_beside_a_resistor_preserves_the_wiring(self):
        """Make room for a new power pin without resetting the saved build."""
        self.game.keys = ["button", "r330"]
        self.game.ids = [1, 1]
        self.game.slots = [(0, 8, 3), (0, 5, 3)]
        self.game.pages, self.game.page = 1, 0
        self.game.bits = {"A": 1}
        self.game.switch_open = False
        old_output = hole(0, 8, 3)
        self.game.wires = {normalized_wire(old_output, hole(0, 18, 3)): "Blue"}
        level = make_level(self.game.keys, self.game.ids)
        self.assertFalse(valid_slots(level, self.game.slots, 1))
        save(self.path, self.game)
        loaded = load(self.path)
        self.assertTrue(valid_slots(level, loaded["slots"], loaded["pages"]))
        pins = pin_holes(level, loaded["slots"])
        self.assertEqual(strip(pins["A"]), strip(old_output))
        self.assertEqual(loaded["slots"][1], self.game.slots[1])
        self.assertEqual(loaded["wires"], self.game.wires)
        self.assertEqual(loaded["bits"], {"A": 1})

    def test_old_inverter_can_shift_rows_to_fit_its_ground_pin(self):
        """Restore an old gate beside a resistor without losing the signal strips or jumpers."""
        self.game.keys = ["not", "r330"]
        self.game.ids = [1, 1]
        self.game.slots = [(0, 8, 3), (0, 12, 3)]
        self.game.pages, self.game.page = 1, 0
        self.game.bits = {}
        self.game.switch_open = False
        old_input, old_output = hole(0, 7, 3), hole(0, 9, 3)
        self.game.wires = {normalized_wire(old_input, hole(0, 1, -1)): "Blue"}
        level = make_level(self.game.keys, self.game.ids)
        self.assertFalse(valid_slots(level, self.game.slots, 1))
        save(self.path, self.game)

        loaded = load(self.path)
        self.assertTrue(valid_slots(level, loaded["slots"], loaded["pages"]))
        pins = pin_holes(level, loaded["slots"])
        self.assertEqual(strip(pins["X1"]), strip(old_input))
        self.assertEqual(strip(pins["O1"]), strip(old_output))
        self.assertEqual(loaded["wires"], self.game.wires)

    def test_failed_replace_keeps_previous_build(self):
        """Preserve the previous save if the final file replacement fails."""
        save(self.path, self.game)
        self.game.ink = "Pink"
        with patch.object(Path, "replace", side_effect=PermissionError), self.assertRaises(PermissionError):
            save(self.path, self.game)
        self.assertEqual(load(self.path)["ink"], "Blue")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_recent_builds_keep_distinct_circuits_and_protect_the_one_being_opened(self):
        """Keep distinct snapshots and protect the chosen build during history eviction."""
        path = self.path.with_name("sandbox-recent.json")
        for i in range(RECENT_LIMIT):
            state = dict(vars(self.game), pages=101 + i)
            remember(path, state, f"Build {i}")
            remember(path, dict(state, page=1, ink="Pink"), f"Build {i}")
        copies = recent(path)
        self.assertEqual(len(copies), RECENT_LIMIT)
        self.assertEqual(copies[-1].label, "Build 0")
        remember(path, dict(state, switch_open=True), "Switch open", copies[-1].state)
        saved = recent(path)
        self.assertEqual(len(saved), RECENT_LIMIT)
        self.assertEqual(saved[1], copies[-1])
        self.assertTrue(saved[0].state["switch_open"])
        self.assertEqual(saved[0].state["wires"], self.game.wires)
        with patch.object(Path, "replace", side_effect=PermissionError), self.assertRaises(PermissionError):
            remember(path, vars(self.game), "Unwritable")
        self.assertEqual(recent(path), saved)
        self.assertFalse(self.path.exists())

    def test_recent_contacts_are_optional_and_do_not_change_circuit_identity(self):
        """Remember only real holes and tolerate damaged or earlier probe records."""
        path = self.path.with_name("sandbox-recent.json")
        tips = (hole(0, 3, 1), hole(100, 0, -1))
        state = vars(self.game)
        for contacts in ((), tips[:1], tips):
            remember(path, state, "Measured", probes=contacts)
            item, = recent(path)
            self.assertEqual((item.probes, item.state), (contacts, state))
        records = json.loads(path.read_bytes())
        for damaged in (True, [tips[0], tips[0]], [hole(101, 5, 0)], [None], [*tips, tips[1]]):
            records[0][2]["meter_tips"] = damaged
            path.write_text(json.dumps(records))
            item, = recent(path)
            self.assertEqual((item.probes, item.state), ((), state))

    def test_recent_parked_probes_survive_relaunch_and_require_two_contacts(self):
        path = self.path.with_name("sandbox-recent.json")
        tips = (hole(0, 3, 1), hole(100, 0, -1))
        state = vars(self.game)
        remember(path, state, "In Wiring", probes=tips, parked=True)
        remember(path, state, "After relaunch", opening=state)
        item, = recent(path)
        self.assertEqual((item.probes, item.parked), (tips, True))

        rows = json.loads(path.read_bytes())
        rows[0][2]["meter_tips"] = tips[:1]
        path.write_text(json.dumps(rows))
        item, = recent(path)
        self.assertEqual((item.probes, item.parked), (tips[:1], False))

    def test_invalid_history_is_backed_up_before_saving_a_new_copy(self):
        """Retain damaged history in a backup before writing a fresh entry."""
        path = self.path.with_name("sandbox-recent.json")
        remember(path, vars(self.game), "Working")
        rows = json.loads(path.read_bytes())
        rows[0][2]["keys"] = ["invalid"]
        path.write_text(json.dumps(rows))
        before = path.read_bytes()
        with self.assertRaises(ValueError):
            recent(path)
        with patch("battery_quest.sandbox.sandbox_save.backup", side_effect=PermissionError), self.assertRaises(PermissionError):
            remember(path, vars(self.game), "Retry")
        self.assertEqual(path.read_bytes(), before)
        remember(path, vars(self.game), "New copy")
        self.assertEqual(recent(path)[0].state, vars(self.game))
        self.assertEqual([p.read_bytes() for p in path.parent.glob("*.bak")], [before])

    def test_invalid_builds_cannot_restore_partial_data(self):
        """Reject the entire save if any required field or connection is invalid."""
        save(self.path, self.game)
        data = json.loads(self.path.read_text())
        a, b, color = data["wires"][0]
        for changes in (
            {"ids": [2, 1, 1, 1, 1]},
            {"ids": [5, 3, 1, 1, 1]},
            {"ids": [True, 3, 1, 1, 1]},
            {"keys": [["button"]]},
            {"slots": [0, 1, 2, 3, 0]},
            {"slots": [0, 1, 2, 3, None]},
            {"page": 101},
            {"pages": 100, "page": 0},
            {"bits": {"A": 1}},
            {"switch_open": 1},
            {"ink": "Invisible"},
            {"wires": [[a, b, color], [b, a, color]]},
            {"wires": [[a, hole(101, 2, 0), color]]},
            {"wires": [[a, hole(0, 5, -1), color]]},
            {"wires": [[a, a, color]]},
            {"best": {"5": 3}},
        ):
            with self.subTest(changes=changes):
                self.path.write_text(json.dumps({**data, **changes}))
                with self.assertRaises(ValueError):
                    load(self.path)
