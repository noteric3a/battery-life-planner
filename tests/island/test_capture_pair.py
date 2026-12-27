"""Play both practice lanes through a real missing-input diagnosis."""

import unittest
from itertools import product

import pygame as pg

from battery_quest.island import capture_display, capture_hint, capture_pair, island_board as board, island_hint
from tests.island import test_capture_hint as play


class PairedCaptureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CaptureHintPlay.setUpClass()
        cls.addClassCleanup(play.CaptureHintPlay.doClassCleanups)

    def start(self, missing, steady=False):
        lab = play.CaptureHintPlay()
        self.addCleanup(lab.doCleanups)
        lab.setUp()
        lab.start(43, spare=steady, steady=steady)
        lab.key(pg.K_1)
        lab.key(pg.K_t)
        lab.frame()
        self.assertEqual((lab.game.bits["Q1"], lab.game.bits["Q0"]), (0, 1))
        lab.key(pg.K_2)
        lab.frame()
        for pin in missing:
            lab.remove_at(pin)
        lab.key(pg.K_t)
        lab.frame()
        d = lab.game.circuit.floating_input
        visit, copy, before = lab.explain(d, lab.game.bits["Q" + d[1:]])
        lab.frame(.7)
        lab.key(pg.K_RETURN)
        lab.queued_click(capture_pair.BUTTONS[1].center)
        lab.key(pg.K_KP6)
        self.assertEqual(visit.page, 1)
        self.assertEqual([len(cell.history) for cell in copy.cells], [1, 1])
        lab.frame(.5)
        return lab, visit, copy, before

    def test_real_pending_data_cannot_skip_an_open_neighbor(self):
        for missing, steady in (("D0", False), ("D1", True)):
            with self.subTest(missing=missing):
                lab, visit, copy, before = self.start([missing], steady)
                first, second = copy.cells
                self.assertEqual((first.d, second.d), ("D1", "D0"))
                self.assertEqual((first.data, second.data), (None, 1) if missing == "D1" else (1, None))
                lab.player.click(capture_hint.TICK.center)
                self.assertIn(missing, visit.current_line)
                self.assertEqual((first.saved, second.saved), (0, 1))
                lab.player.click(capture_pair.BUTTONS[2 if missing == "D1" else 4].center)
                self.assertEqual((first.saved, second.saved), (0, 1))
                lab.key(pg.K_t)
                self.assertEqual((first.saved, second.saved), (1, 1 if missing == "D1" else 0))
                lab.close(before)

    def test_two_open_inputs_pause_as_a_pair_and_copy_on_the_same_edge(self):
        lab, visit, copy, before = self.start(["D1", "D0"], True)
        draft = lab.game.drafts.path.read_bytes()
        first, second = copy.cells
        self.assertIn("D1 and D0", lab.game.message)
        for key in (pg.K_3, pg.K_6):
            lab.key(key, repeat=True)
            lab.key(key, mod=pg.KMOD_CTRL)
        self.assertEqual((first.data, second.data), (None, None))
        lab.key(pg.K_KP3)
        lab.key(pg.K_t)
        self.assertIn("Check D0", visit.current_line)
        self.assertEqual((first.saved, second.saved), (0, 1))
        lab.key(pg.K_KP5)
        lab.key(pg.K_t)
        self.assertIn("01 to 10", visit.current_line)
        self.assertEqual((first.saved, second.saved), (1, 0))
        lab.key(pg.K_t)
        self.assertIn("already matched", visit.current_line)
        lab.key(pg.K_RETURN)
        lab.frame()
        lab.key(pg.K_KP1)
        self.assertEqual(visit.page, 2)
        self.assertEqual((first.data, second.data), (1, 0))
        lab.key(pg.K_LEFT)
        lab.frame()
        self.assertEqual(visit.page, 1)
        self.assertEqual((first.saved, second.saved), (1, 0))
        lab.close(before)
        self.assertEqual(lab.game.drafts.path.read_bytes(), draft)

    def test_both_missing_inputs_remain_unknown_in_zoom_after_a_practice_tick(self):
        lab, visit, practice, before = self.start(["D0", "D1"])
        g = lab.game
        draft = g.drafts.path.read_bytes()
        for key in (pg.K_3, pg.K_5, pg.K_t):
            lab.key(key)
        self.assertEqual(tuple(cell.saved for cell in practice.cells), (1, 0))
        lab.key(pg.K_RETURN)
        lab.key(pg.K_z)
        self.assertFalse(visit.zoomed)
        lab.frame()
        lab.player.click(island_hint.STRIP_ZOOM.center)
        lab.frame()
        self.assertTrue(visit.zoomed)
        pins = visit.part_map
        self.assertEqual(pins.pairs, (("D1", "Q1"), ("D0", "Q0")))
        self.assertEqual(pins.isolated, {"D0", "D1"})
        self.assertEqual(pins.readings, {"D1": None, "Q1": 0, "D0": None, "Q0": 1})
        self.assertEqual(pins.holes[pins.pin], visit.target)
        for pin in (practice.d, practice.q):
            self.assertTrue(pins.crop.collidepoint(board.point(g.pins[pin])))
        lab.key(pg.K_2)
        lab.key(pg.K_t)
        lab.key(pg.K_LEFT)
        lab.frame()
        self.assertFalse(visit.zoomed)
        self.assertEqual(visit.page, 1)
        self.assertEqual(tuple(cell.saved for cell in practice.cells), (1, 0))
        lab.close(before)
        self.assertEqual(g.drafts.path.read_bytes(), draft)

    def zoom_unknown_inputs(self, level, inputs, marked):
        lab = play.CaptureHintPlay()
        self.addCleanup(lab.doCleanups)
        lab.setUp()
        lab.game.begin(level)
        lab.player.click((1171, 44))
        lab.connect(f"{inputs}, Q0 L0, K0 R1, R2 -, Q1 L1, K1 U1, U2 -", spare=True)
        lab.blank_pointer()
        lab.player.check_circuit()
        lab.frame()
        visit, _, before = lab.explain(marked, 0)
        lab.frame(.8)
        for key in (pg.K_RETURN, pg.K_RETURN, pg.K_z):
            lab.key(key)
            lab.frame()
        self.assertTrue(visit.zoomed)
        pins = visit.part_map
        self.assertIsNone(pins.readings["D0"])
        self.assertIsNone(pins.readings["D1"])
        lab.close(before)
        return lab.game.circuit, pins

    def test_missing_signal_from_a_wired_gate_keeps_the_wire_in_the_picture(self):
        # The XOR output feeds one of its own inputs and never supplies a bit.
        circuit, pins = self.zoom_unknown_inputs(44, "X X1, B X2, X D0", "D1")
        self.assertEqual(circuit.signal_source(circuit.nodes["D0"]), "X")
        self.assertEqual(pins.isolated, {"D1"})
        self.assertIn("wire reaches D0", pins.note)

    def test_joining_two_inputs_without_a_source_leaves_both_unknown(self):
        circuit, pins = self.zoom_unknown_inputs(43, "D0 D1", "D0")
        self.assertEqual(circuit.nodes["D0"], circuit.nodes["D1"])
        self.assertFalse(pins.isolated)
        self.assertIn("both inputs", pins.note)

    def test_review_reads_both_old_bits_even_when_the_marked_pin_is_the_second_lane(self):
        lab, visit, copy, before = self.start(["D0"], True)
        self.assertEqual(copy.d, "D0")
        for key in (pg.K_5, pg.K_t, pg.K_4, pg.K_t, pg.K_6, pg.K_2, pg.K_t):
            lab.key(key)
        lab.frame()
        self.assertEqual(tuple(cell.saved for cell in copy.cells), (0, 1))
        first = capture_display.COLUMN
        lab.key(pg.K_r, mod=pg.KMOD_SHIFT)
        self.assertEqual(copy.review, 0)
        self.assertIn("from 01 to 10", visit.current_line)
        lab.queued_click(first.move(2 * first.w, 0).center)
        self.assertIn("D0", visit.current_line)
        self.assertIn("kept 10", visit.current_line)
        lab.key(pg.K_r)
        self.assertIn("D0 was open", visit.current_line)
        lab.key(pg.K_r, mod=pg.KMOD_SHIFT)
        self.assertEqual(copy.review, 2)
        lab.key(pg.K_t)
        lab.frame()
        self.assertIsNone(copy.review)
        self.assertIn("already matched 01", visit.current_line)
        self.assertEqual(tuple(cell.saved for cell in copy.cells), (0, 1))
        lab.close(before)

    def test_all_pairs_and_bounded_history_match_the_visible_clock(self):
        for still in (True, False):
            lab, visit, copy, before = self.start(["D0", "D1"], still)
            first, second = copy.cells
            saved = (0, 1)
            for i, j in product(range(3), repeat=2):
                lab.queued_click(capture_pair.BUTTONS[i].center)
                lab.queued_click(capture_pair.BUTTONS[3 + j].center)
                self.assertEqual((first.saved, second.saved), saved)
                lab.key(pg.K_t)
                if i and j:
                    saved = (i - 1, j - 1)
                self.assertEqual((first.saved, second.saved), saved)
                self.assertEqual(first.history[-1].action, "Tick" if i and j else "Paused")
                self.assertEqual(first.history[-1].action, second.history[-1].action)
                self.assertEqual(visit.page, 1)
            self.assertEqual((len(first.history), len(second.history)), (6, 6))
            area = lab.game.c.screen.subsurface(pg.Rect(490, 172, 405, 160))
            lab.frame(.17)
            moving = pg.image.tobytes(area, "RGB")
            lab.frame(.87)
            self.assertEqual(moving == pg.image.tobytes(area, "RGB"), still)
            lab.close(before)
