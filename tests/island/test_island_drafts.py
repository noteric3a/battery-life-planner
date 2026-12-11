"""Reopen a saved board mid-repair, with no undo history or live circuit cache."""

import json
import tempfile
import unittest
from dataclasses import replace
from types import SimpleNamespace

from battery_quest.island.campaign import Campaign
from battery_quest.island.island_circuit import pin_holes
from tests.island.test_island import BUILDS, build


class RepairDrafts(unittest.TestCase):
    """Check that a saved repair can resume without stale simulation state."""

    def setUp(self):
        """Allocate an isolated directory for saved builds and checkpoints."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def open_board(self, number, resume=False):
        """Start a campaign at the requested stop using the test save directory."""
        game = Campaign(SimpleNamespace(targets=[], reduced_motion=False), self.folder, None)
        game.begin(number)
        if resume:
            self.assertTrue(game.drafts.restore(game))
        else:
            game.place_all()
            game.wires = dict.fromkeys(build(game.pins, BUILDS[number]), "Auto")
            game.update()
            self.assertFalse(game.circuit.error)
        return game

    def interrupt(self, game):
        """Save the working build, introduce a wiring change and leave for the map."""
        game.drafts.save(game)
        game.connect(game.pins["+"])
        game.connect(game.pins["-"])
        self.assertTrue(game.circuit.short)
        game.show_map()

    def test_repair_resumes_trial_without_rewinding_memory_or_hint_cost(self):
        """Recover trial progress after a repair while retaining stored bits and hint cost."""
        game = self.open_board(45)
        game.toggle("A")
        game.tick()
        game.tick()
        self.interrupt(game)
        restored = self.open_board(45, resume=True)
        self.assertEqual(restored.stage, 0)
        self.assertFalse(restored.ready)
        self.assertFalse(restored.past)
        restored.toggle("A")
        restored.hints = 1
        restored.remove(restored.circuit.fault_wire)
        self.assertEqual(restored.stage, 2)
        self.assertEqual(restored.memory_value(restored.bits), 2)
        restored.tick()
        self.assertEqual(restored.memory_value(restored.bits), 2)
        restored.toggle("A")
        restored.tick()
        self.assertTrue(restored.ready)
        self.assertEqual(restored.rating, 2)

    def test_old_counter_save_loads_by_pin_name_even_when_ones_bit_comes_first(self):
        """Restore older counter drafts by terminal name regardless of key order."""
        game = self.open_board(20)
        game.toggle("A")
        game.tick()
        game.drafts.save(game)
        path = game.drafts.path
        data = json.loads(path.read_text())
        data["20"]["bits"] = {"A": 1, "B": 0, "Q0": 1, "Q1": 0}
        data["20"]["stage"] = 1  # Legacy saves counted live practice on the final puzzle.
        del data["20"]["hint_page"]
        path.write_text(json.dumps(data))
        restored = self.open_board(20, resume=True)
        self.assertEqual(restored.live.actual, "0110")
        self.assertEqual(restored.stage, 1)
        self.assertEqual(restored.live.lit, {"L0"})
        restored.tick()
        self.assertEqual(restored.live.actual, "1011")
        self.assertEqual(restored.live.lit, {"L1"})
        self.assertEqual(restored.stage, 1)

    def test_older_ferry_gate_draft_keeps_its_jumpers_when_the_permit_is_added(self):
        """Fit the expanded level around a saved circuit that predates the permit."""
        game = self.open_board(27)
        legacy = replace(game.level, modules=game.level.modules[:4])
        old_slots = game.slots[:4]
        pins = pin_holes(legacy, old_slots)
        old_wires = build(pins, "A O1, B O2, O L, K R1, R2 -")
        game.drafts.save(game)
        path = game.drafts.path
        data = json.loads(path.read_text())
        data["27"].update(
            slots=data["27"]["slots"][:4],
            wires=[[list(a), list(b), "Auto"] for a, b in old_wires],
            bits={"A": 1, "B": 0},
            stage=1,
        )
        path.write_text(json.dumps(data))
        restored = self.open_board(27, resume=True)
        self.assertEqual(restored.slots, [*old_slots, None, None])
        self.assertEqual(restored.wires, dict.fromkeys(old_wires, "Auto"))
        self.assertEqual(restored.bits, {"A": 1, "B": 0, "C": 0})
        self.assertEqual(restored.stage, 0)

    def test_probe_credit_is_specific_to_the_tested_connections(self):
        """Associate completed readings with the wiring on which they were taken."""
        game = self.open_board(23)
        game.move_probes()
        self.interrupt(game)
        restored = self.open_board(23, resume=True)
        restored.wires = dict.fromkeys(build(restored.pins, "+ R2, W T1, - U1, R1 T2 U2 M"), "Auto")
        restored.update()
        self.assertFalse(restored.circuit.error)
        self.assertEqual((restored.measured, restored.probe_index), (0, 0))
        restored.wires = dict.fromkeys(build(restored.pins, BUILDS[23], alternate=True), "Auto")
        restored.update()
        self.assertEqual((restored.measured, restored.probe_index), (1, 1))
        restored.move_probes()
        self.assertTrue(restored.ready)

    def test_missing_or_corrupt_checkpoint_does_not_discard_the_build_or_grant_credit(self):
        """Keep valid wiring but reset unverified progress when checkpoint data is bad."""
        game = self.open_board(8)
        game.toggle("A")
        game.toggle("B")
        game.check()
        game.advance(10)
        self.assertEqual(game.stage, 1)
        self.interrupt(game)
        path = game.drafts.path
        data = json.loads(path.read_text())
        checkpoint = data["8"].pop("last_check")
        for bad in (
            None,
            {},
            checkpoint | {"stage": True},
            checkpoint | {"stage": 3},
            checkpoint | {"groups": [[{}] * len(game.level.pins)]},
            checkpoint | {"groups": [["A"]]},
        ):
            with self.subTest(bad=bad):
                if bad is not None:
                    data["8"]["last_check"] = bad
                path.write_text(json.dumps(data))
                restored = self.open_board(8, resume=True)
                self.assertEqual(restored.snapshot(), game.snapshot())
                restored.remove(restored.circuit.fault_wire)
                self.assertFalse(restored.circuit.error)
                self.assertEqual(restored.stage, 0)
