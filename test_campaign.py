"""Full Pygame actions, including hit testing. Keep scores and designs in scratch directories."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

import island_board
from breadboard import load_catalog, read_board
from campaign import progress
from console import SIZE, font
from game import Workbench
from island_art import STOPS
from island_board import block, point
from island_guide import TOPICS, Example, pin_row
from island_levels import LESSONS
from test_island import BUILDS, build
from wiring import Wiring, hole, normalized_wire


class CampaignChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        font.cache_clear()
        cls.surface = pg.display.set_mode(SIZE)
        cls.catalog = load_catalog()

    @classmethod
    def tearDownClass(cls):
        font.cache_clear()
        pg.quit()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Workbench(self.surface, self.catalog, Path(temp.name))
        self.click((310, 584))
        self.g = self.app.campaign

    def click(self, pos, button=1):
        self.app.advance(0.032)
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        self.app.draw()
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(kind, pos=pos, button=button))

    def place_wires(self, i, alternate=False):
        for wire in build(self.g.pins, BUILDS[i], alternate):
            for h in wire:
                self.click(point(h))
            self.assertIn(wire, self.g.wires)

    def test_play_through_both_routes(self):
        g = self.g
        for alternate in (False, True):
            self.click(STOPS[0])
            for i in range(21):
                with self.subTest(i=i, alternate=alternate):
                    self.assertEqual(g.number, i)
                    if not alternate:
                        self.assertEqual(g.mode, "lesson")
                        self.click((240, 644))  # Skip the explanation, never the challenge.
                    self.assertEqual(g.mode, "play")
                    if not i:
                        self.click(block(6 if alternate else 1).center)
                    self.click((1100, 740))
                    self.assertEqual(g.mode, "play")
                    self.assertTrue(g.alert)
                    self.place_wires(i, alternate)
                    self.click((1100, 740))
                    self.assertEqual(g.mode, "win", g.message)
                    self.assertEqual(g.rating, 3 if i else 0)
                    self.click((751, 619))
            self.assertEqual(g.mode, "map")
            self.assertEqual(sum(progress(g.path).values()), 60)
        self.assertFalse(self.app.save_path.exists())
        self.click((1192, 35))
        self.assertEqual(self.app.view, "home")

    def test_hints_progress_and_lock(self):
        g = self.g
        self.click(STOPS[1])
        self.assertEqual(g.mode, "map")
        self.click(STOPS[0])
        self.assertTrue(g.installing)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN, mod=0))
        self.assertNotIn(0, g.best)
        self.click(block(0).center)
        self.place_wires(0)
        self.click((1100, 740))
        self.click((751, 619))
        self.click((240, 644))
        self.place_wires(1)
        self.click(point(hole(0, 29, 8)))
        self.click(point(hole(0, 27, 8)))
        self.assertEqual(g.rating, 2.5)
        self.click((1080, 357))
        self.assertEqual(g.rating, 1.5)
        self.assertEqual(g.speech(), LESSONS[1].hints[0])
        self.click((57, 37))
        self.click(STOPS[1])
        self.assertEqual(g.rating, 1.5)
        self.click((1080, 357))
        self.assertEqual(g.rating, 1)
        self.click((966, 166))
        self.assertEqual(g.speech(), LESSONS[1].hints[0])
        self.click((1100, 740))
        self.assertEqual(progress(g.path), {0: 0, 1: 1})
        self.click((582, 618))
        self.place_wires(1)
        self.click((1100, 740))
        self.assertEqual(progress(g.path), {0: 0, 1: 3})
        self.click((582, 618))
        self.click((1080, 357))
        self.place_wires(1)
        self.click((1100, 740))
        self.assertEqual(progress(g.path), {0: 0, 1: 3})
        g.path.write_text('{"0":0,"2":3}')
        self.assertEqual(progress(g.path), {0: 0})
        g.path.write_text("{")
        self.assertEqual(progress(g.path), {})

    def test_multiple_boards_wire_colors_and_undo(self):
        g = self.g
        g.begin(1)
        self.click(block(1).center)
        self.click((906, 640))
        self.click(block(8).center)
        self.assertEqual(g.pins["A"][1], 1)
        self.click((499, 641))
        for pin, rail in (("A", "+"), ("K", "-")):
            self.click(point(g.pins[pin]))
            self.click((754, 642))
            self.click(point(g.pins[rail]))
            self.click((863, 642))
        self.assertFalse(g.circuit.error)
        self.assertEqual(g.rating, 3)
        self.assertEqual(list(g.wires.values()), ["Orange", "Orange"])
        w = next(iter(g.wires))
        end = island_board.wire_path(w, 1)[-1]
        self.click(end, 3)
        self.assertTrue(g.circuit.error)
        self.click((52, 641))
        self.assertFalse(g.circuit.error)
        self.click((132, 641))
        self.assertTrue(g.circuit.error)

    def test_start_from_lamp_and_recolor_at_endpoint(self):
        g = self.g
        self.click(STOPS[0])
        self.click((240, 644))
        self.click(block(1).center)
        lamp = point(g.pins["L"])
        self.click(lamp)
        self.assertIn("Starting at the lamp", g.speech())
        self.click(block(1).center)
        self.assertIn("module title", g.message)
        self.click(point(g.pins["+"]))
        self.assertFalse(g.circuit.error)
        wire = next(iter(g.wires))
        previous = pg.key.get_mods()
        try:
            pg.key.set_mods(pg.KMOD_SHIFT)
            self.click(lamp)
        finally:
            pg.key.set_mods(previous)
        self.assertEqual(g.selected, wire)
        self.click((499, 641))
        self.assertEqual(g.wires[wire], "Orange")
        self.click((52, 641))
        self.assertEqual(g.wires[wire], "Auto")
        self.assertFalse(g.circuit.error)

    def test_every_lesson_and_reference_is_free(self):
        self.assertEqual(len(TOPICS), len(LESSONS))
        g = self.g
        for n, level in enumerate(LESSONS):
            with self.subTest(level=n):
                g.begin(n)
                self.click((688, 36))
                self.assertEqual(g.mode, "lesson")
                if level.inputs:
                    for m in level.modules:
                        _, incoming, outgoing, _ = pin_row(m)
                        names = (incoming + " " + outgoing).replace("–", "").split()
                        self.assertCountEqual(names, m.pins)
                    self.click((665, 645))
                    self.assertEqual(g.mode, "sheet")
                    for i, module in enumerate(level.modules):
                        self.click((250, 228 + 32 * i))
                        self.assertIs(g.sheet_module, module)
                    self.assertEqual(g.mode, "sheet")
                    self.click((1100, 64))
                    self.assertEqual(g.mode, "lesson")
                    inputs = [k for k in g.bits if not k.startswith("Q")]
                    self.click((653, 409 - (len(inputs) - 1) * 26))
                    self.assertEqual(g.example.bits["A"], 1)
                else:
                    self.click((679, 519))
                    self.assertTrue(g.example.alternate)
                self.click((1002, 643))
                self.assertEqual(g.mode, "play")
                self.assertEqual(g.hints, 0)
                self.assertFalse(g.best or g.wires or any(g.bits.values()))

    def test_and_lesson_and_sheet_preserve_a_partial_build(self):
        g = self.g
        g.begin(8)
        self.click(point(g.pins["B"]))
        self.click(point(g.pins["P2"]))
        self.click(point(g.pins["A"]))
        self.click((687, 36))
        for y, expected in ((383, 0), (435, 1), (383, 0), (435, 0)):
            self.click((650, y))
            self.assertEqual(g.example.result["L"], expected)
        self.click((650, 383))
        self.click((659, 645))
        self.click((242, 643))  # No click-through.
        self.assertEqual(g.mode, "sheet")
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        self.assertEqual(g.mode, "lesson")
        self.assertEqual(g.example.bits, {"A": 1, "B": 0})
        self.click((1002, 643))
        self.click((819, 36))
        self.assertEqual(g.mode, "sheet")
        self.click((1100, 64))
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.start, g.pins["A"])
        self.assertEqual(g.bits, {"A": 0, "B": 0})
        self.click(point(g.pins["P1"]))
        self.click(point(g.pins["P"]))
        self.click(point(g.pins["L"]))
        self.assertFalse(g.circuit.error)
        self.assertEqual(g.rating, 3)

    def test_demo_clock_uses_both_old_bits(self):
        demo = Example(LESSONS[20])
        demo.toggle("A")
        for state in (1, 2, 3, 0):
            demo.tick()
            self.assertEqual(2 * demo.bits["Q1"] + demo.bits["Q0"], state)
        demo.toggle("B")
        demo.tick()
        self.assertEqual(demo.result, dict.fromkeys(LESSONS[20].outputs, 0))

    def test_passive_diagrams_and_switch(self):
        g = self.g
        for i in range(1, 7):
            g.begin(i)
            for _ in range(3):
                self.click((1060, 358))
            self.assertEqual(g.mode, "schematic")
            self.click((935, 179))
            self.assertEqual(g.mode, "play")
            self.assertEqual(g.rating, 1)
        g.begin(3)
        self.place_wires(3)
        self.assertTrue(g.is_lit("A"))
        self.click((1100, 602))
        self.assertFalse(g.is_lit("A"))
        self.click((1100, 602))
        self.assertTrue(g.is_lit("A"))

    def test_clock_and_live_table(self):
        g = self.g
        g.begin(20)
        self.place_wires(20)
        self.click((988, 555))
        for state in (1, 2, 3, 0):
            self.click((1142, 555))
            self.assertEqual(g.bits["Q0"] + 2 * g.bits["Q1"], state)
        self.click((1067, 555))
        self.click((1142, 555))
        self.assertEqual(g.live.actual, "0000")
        self.click((1094, 658))
        self.assertEqual(g.mode, "table")
        self.click((880, 78))
        self.assertEqual(g.mode, "play")

    def test_editor_recolor_roundtrip_and_auto(self):
        self.click((1199, 34))
        self.click((307, 392))
        self.click((371, 711))
        b = self.app.bench
        a, d = hole(0, 2, 0), hole(0, 12, 4)
        w = normalized_wire(a, d)
        b.choose_pin(a)
        b.choose_pin(d)
        self.assertEqual(b.layout.colors[w], "Orange")
        self.app.edits.select_wire(w)
        self.click((503, 709))
        self.assertEqual(b.layout.colors[w], "Violet")
        self.app.save()
        saved, _, _ = read_board(self.app.save_path)
        self.assertEqual(saved.wiring.colors[w], "Violet")
        self.app.edits.history()
        self.assertEqual(self.app.bench.layout.colors[w], "Orange")
        self.app.edits.history(True)
        self.assertEqual(self.app.bench.layout.colors[w], "Violet")
        self.app.edits.select_wire(w)
        self.click((279, 712))
        self.assertNotIn(w, self.app.bench.layout.colors)
        data = saved.wiring.encoded()
        del data["colors"]
        self.assertEqual(Wiring.decode(data, saved).colors, {})
        saved.wiring.remove_wires([w])
        self.assertNotIn(w, saved.wiring.colors)
