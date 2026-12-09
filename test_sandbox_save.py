"""Round trips and failure recovery for the sandbox autosave."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from sandbox_save import load, save
from wiring import hole, normalized_wire


class SandboxSaveTests(unittest.TestCase):
    def setUp(self):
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
        self.assertIsNone(load(self.path))
        save(self.path, self.game)
        self.assertEqual(load(self.path), vars(self.game))

    def test_failed_replace_keeps_previous_build(self):
        save(self.path, self.game)
        self.game.ink = "Pink"
        with patch.object(Path, "replace", side_effect=PermissionError), self.assertRaises(PermissionError):
            save(self.path, self.game)
        self.assertEqual(load(self.path)["ink"], "Blue")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_invalid_builds_cannot_restore_partial_data(self):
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
