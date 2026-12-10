"""Exercise real header contacts, wire clearance and older controller saves."""

import json
import tempfile
import unittest
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from battery_quest.common.wiring import strip
from battery_quest.island import island_board as board
from battery_quest.island.campaign import Campaign
from battery_quest.island.island_circuit import pin_holes
from battery_quest.island.island_drafts import capture
from battery_quest.island.island_nano import nano_slot
from tests.island.test_island import BUILDS, build


class NanoLayoutTests(unittest.TestCase):
    """Check that the physical footprint and the simulator use the same contacts."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def player(self):
        game = Campaign(SimpleNamespace(targets=[]), self.root, None)
        game.begin(15)
        return game

    @patch("pygame.key.get_mods", return_value=0)
    def test_power_and_io_wires_leave_the_correct_header_edge(self, _mods):
        game = self.player()
        game.place_all()
        self.assertFalse(game.installing)
        self.assertTrue(nano_slot(game.slots[1]))
        game.wires = dict.fromkeys(build(game.pins, BUILDS[15]), "Auto")
        mounted = board.body(game, 1)
        layout = board.wire_layout(game.level.modules, game.slots, 0)
        self.assertGreater(mounted.width, 14 * 25)
        for pin in ("V", "G", "I", "E"):
            terminal = game.pins[pin]
            start = board.point(terminal)
            self.assertTrue(mounted.collidepoint(start))
            self.assertEqual(board.target_at(game, start), (terminal, None))
            route = next(path for wire, path in board.paths(game).items() if terminal in wire)
            if route[0] != start:
                route = route[::-1]
            exit_point = layout.header_exits[start]
            self.assertEqual(route[:2], (start, exit_point))
            self.assertFalse(any(mounted.clipline(a, b) for a, b in pairwise(route[1:])))
            direction = -1 if pin in ("I", "E") else 1
            self.assertGreater(direction * (exit_point[1] - start[1]), 0)

    def test_small_board_draft_reconnects_the_nano_including_a_shared_strip(self):
        old = self.player()
        old.slots = [(0, 3, 3), (0, 7, 3), (0, 10, 0), (0, 18, 6)]
        contacts = pin_holes(old.level, old.slots)
        self.assertEqual(strip(contacts["E"]), strip(contacts["L"]))
        old.wires = dict.fromkeys(build(contacts, "+ V, - G, A I, K R1, R2 -"), "Blue")
        snapshot = capture(old)
        old.drafts.path.write_text(json.dumps({"15": snapshot}))
        original_slots = list(old.slots)

        new = self.player()
        self.assertTrue(new.drafts.restore(new))
        self.assertTrue(nano_slot(new.slots[1]))
        self.assertEqual(new.slots[:1] + new.slots[2:], original_slots[:1] + original_slots[2:])
        self.assertFalse(new.circuit.error)
        self.assertEqual([row.actual for row in new.circuit.rows], ["0", "1"])
        self.assertEqual(list(new.wires.values()).count("Blue"), len(old.wires))
        self.assertEqual(len(new.wires), len(old.wires) + 1)
        self.assertEqual(new.circuit.nodes["E"], new.circuit.nodes["L"])
        new.drafts.save(new)
        replayed = self.player()
        self.assertTrue(replayed.drafts.restore(replayed))
        self.assertEqual((replayed.pages, replayed.slots, replayed.wires), (new.pages, new.slots, new.wires))
