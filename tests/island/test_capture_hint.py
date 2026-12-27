"""Try the free clock explanation on real diagnosed memory inputs."""

import unittest

import pygame as pg

from battery_quest.common.wiring import strip
from battery_quest.island import capture_display, capture_hint, island_board as board
from battery_quest.island.island_pulse import along, arc_lengths
from battery_quest.island.island_troubleshooting import checked_contact
from tests.island import test_campaign as play


class CaptureHintPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.app, self.game = self.player.app, self.player.g

    def frame(self, seconds=.25):
        self.app.advance(seconds)
        self.app.draw()

    def key(self, key, *, mod=0, repeat=False):
        for kind in (pg.KEYDOWN, pg.KEYUP):
            self.app.event(pg.event.Event(kind, key=key, mod=mod, repeat=repeat))

    def queued_click(self, pos):
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(kind, pos=pos, button=1))

    def blank_pointer(self):
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=(139, 18), rel=(0, 0), buttons=(0, 0, 0)))
        self.frame()

    def start(self, level, *, steady=False, spare=False):
        g = self.game
        self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        g.begin(level)
        self.player.click((1171, 44))
        self.assertFalse(g.installing)
        self.connect(play.BUILDS[level], spare=spare)
        self.assertFalse(g.circuit.error)
        self.blank_pointer()

    def connect(self, plan, *, spare=False):
        g = self.game
        for wire in play.build(g.pins, plan, alternate=spare):
            if wire in g.wires:
                continue
            for contact in wire:
                self.player.click(board.point(contact))
            self.assertIn(wire, g.wires)

    def remove_at(self, pin):
        g = self.game
        wire, = (lead for lead in g.wires if any(strip(h) == strip(g.pins[pin]) for h in lead))
        path = board.paths(g)[wire]
        lengths = arc_lengths(path)
        for offset in range(8, int(lengths[-1]) - 8, 3):
            _, spot = along(path, lengths, offset)
            if board.part_at(g, spot) is None and board.wire_at(g, spot) == wire:
                self.player.click(spot, button=3)
                break
        self.assertNotIn(wire, g.wires)
        self.blank_pointer()

    def board_state(self):
        g = self.game
        return (g.snapshot(), g.bits.copy(), g.stage, g.view.crop.copy(), g.view.zoom,
                g.past.copy(), g.future.copy(), g.hints, g.best.copy(), g.indication, g.message)

    def explain(self, d, saved):
        g = self.game
        self.assertEqual(checked_contact(g), g.pins[d])
        self.assertIsNone(g.next_memory)
        self.assertNotIn(d, g.live.levels)
        baseline = self.board_state()
        self.key(pg.K_h)
        visit = g.hint_visit
        self.assertIsNotNone(visit)
        practice = visit.illustration
        self.assertIsInstance(practice, capture_hint.CapturePractice)
        self.assertEqual((practice.d, practice.q, practice.data, practice.saved), (d, "Q" + d[1:], None, saved))
        self.assertEqual(visit.page, 0)
        return visit, practice, baseline

    def close(self, baseline):
        g = self.game
        target = g.view.screen(board.point(g.hint_visit.target))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.queued_click(target)
        self.frame(.8)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.board_state(), baseline)

    @staticmethod
    def history(practice):
        return [(sample.action, sample.data, sample.saved) for sample in practice.history]

    def test_open_d0_uses_only_first_painted_practice_inputs_and_real_clock_stays_unchanged(self):
        self.start(40)
        self.remove_at("D0")
        self.player.check_circuit()
        self.frame()
        g = self.game
        self.assertEqual(g.repair_socket, g.pins["D0"])
        self.assertIn("No signal at D0. Tick paused.", g.message)
        self.assertIn("Q0 still holds 0", g.indication[2])
        visit, practice, baseline = self.explain("D0", 0)
        self.frame(.8)
        self.key(pg.K_t)
        self.key(pg.K_RETURN)
        self.key(pg.K_KP_ENTER)
        self.key(pg.K_KP3)
        self.queued_click(capture_hint.TICK.center)
        self.assertEqual(visit.page, 1)
        self.assertEqual(self.history(practice), [("Start", None, 0)])

        self.frame(.01)
        self.key(pg.K_KP3)
        self.key(pg.K_t, repeat=True)
        self.key(pg.K_t, mod=pg.KMOD_CTRL)
        self.assertEqual(self.history(practice)[-1], ("Set 1", 1, 0))
        self.key(pg.K_t)
        self.assertEqual((practice.data, practice.saved), (1, 1))
        self.key(pg.K_2, repeat=True)
        self.key(pg.K_2, mod=pg.KMOD_CTRL)
        self.assertEqual(practice.data, 1)
        self.player.click(capture_hint.CHOICES[0].center)
        self.player.click(capture_hint.TICK.center)
        self.assertEqual((practice.data, practice.saved), (None, 1))
        self.player.click(capture_hint.CHOICES[1].center)
        self.key(pg.K_t)
        self.assertEqual(self.history(practice), [
            ("Set 1", 1, 0), ("Tick", 1, 1), ("Open", None, 1),
            ("Paused", None, 1), ("Set 0", 0, 1), ("Tick", 0, 0),
        ])

        self.frame()
        self.key(pg.K_RETURN)
        self.frame()
        self.key(pg.K_t)
        self.key(pg.K_3)
        self.assertEqual((visit.page, practice.data, practice.saved), (2, 0, 0))
        self.close(baseline)
        self.connect("A D0")
        self.blank_pointer()
        self.assertFalse(self.game.circuit.error)
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.assertEqual(self.game.bits["Q0"], 1)

    def test_review_reads_a_scrolled_tick_without_replaying_or_changing_the_copy(self):
        self.start(40)
        self.remove_at("D0")
        self.key(pg.K_t)
        self.frame()
        visit, copy, before = self.explain("D0", 0)
        self.frame(.8)
        self.key(pg.K_RETURN)
        self.frame()
        first = capture_display.COLUMN
        self.queued_click(first.move(first.w, 0).center)
        self.assertIsNone(copy.review)
        self.key(pg.K_r)
        self.assertEqual(copy.review, 0)
        self.assertIn("start", visit.current_line)

        for key in (pg.K_3, pg.K_t, pg.K_1, pg.K_t, pg.K_2, pg.K_t, pg.K_t):
            self.key(key)
        # Neither keyboard nor pointer should see the new table until it is drawn.
        self.key(pg.K_r)
        self.queued_click(first.center)
        self.assertIsNone(copy.review)
        self.frame(1)
        record = self.history(copy), copy.previous, copy.changed
        self.queued_click(first.center)
        self.assertEqual(copy.review, 0)
        self.assertIn("Q0 went from 0 to 1", visit.current_line)
        self.frame(.4)
        self.queued_click(capture_display.REVIEW.center)
        self.assertEqual(copy.review, 5)
        self.assertIn("already held 0", visit.current_line)
        self.key(pg.K_r, repeat=True)
        self.key(pg.K_r, mod=pg.KMOD_CTRL)
        self.assertEqual(copy.review, 5)
        self.key(pg.K_r, mod=pg.KMOD_SHIFT)
        self.assertEqual(copy.review, 0)
        self.assertEqual((self.history(copy), copy.previous, copy.changed), record)
        self.assertEqual((copy.data, copy.saved), (0, 0))
        self.key(pg.K_RETURN)
        self.frame()
        self.key(pg.K_LEFT)
        self.frame()
        self.assertIsNone(copy.review)
        self.close(before)

    def test_paused_live_tick_explains_a_high_saved_bit_on_either_register(self):
        cases = ((40, "D0", "A D0", pg.K_1), (43, "D1", "B D1", pg.K_2))
        g = self.game
        for number, d, repair, input_key in cases:
            with self.subTest(level=number, pin=d):
                self.start(number, steady=True, spare=True)
                self.key(input_key)
                self.key(pg.K_t)
                self.frame()
                q = "Q" + d[1:]
                self.assertEqual(g.bits[q], 1)
                if d == "D1":
                    self.key(pg.K_1)  # D0 now wants 1, but the missing D1 must stop both captures.
                    self.frame()
                    self.assertEqual((g.live.levels["D0"], g.bits["Q0"]), (1, 0))
                held = g.bits.copy()
                self.remove_at(d)
                self.key(pg.K_t)
                self.frame()
                self.assertIsNotNone(g.blocked_tick_at)
                self.assertEqual(g.bits, held)
                self.assertIn(f"No signal at {d}. Tick paused.", g.message)
                self.assertIn(f"{q} still holds 1", g.indication[2])
                visit, practice, baseline = self.explain(d, 1)
                self.frame()
                self.player.click(visit.controls[2].center)
                self.frame()
                self.player.click(capture_hint.TICK.center)
                self.assertEqual(self.history(practice)[-1], ("Paused", None, 1))
                self.key(pg.K_KP2)
                self.player.click(capture_hint.TICK.center)
                self.assertEqual((practice.data, practice.saved), (0, 0))
                self.assertEqual(g.bits, held)
                self.key(pg.K_RETURN)
                self.frame()
                self.key(pg.K_z)
                self.frame()
                self.assertTrue(visit.zoomed)
                pins = visit.part_map
                self.assertEqual(pins.pin, d)
                self.assertEqual((pins.readings[d], pins.readings[q]), (None, 1))
                if d == "D1":
                    self.assertEqual((pins.readings["D0"], pins.readings["Q0"]), (1, 0))
                self.assertEqual(g.bits, held)
                self.close(baseline)
                self.connect(repair, spare=True)
                self.blank_pointer()
                self.assertFalse(g.circuit.error)
                if d == "D1":
                    self.key(pg.K_t)
                    self.frame()
                    self.assertEqual((g.bits["Q1"], g.bits["Q0"]), (1, 1))

    def test_wrong_but_driven_data_input_keeps_its_row_explanation(self):
        g = self.game
        self.start(40)
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.frame()
        self.remove_at("D0")
        self.connect("D0 -")
        self.blank_pointer()
        self.player.check_circuit()
        self.frame()
        target = checked_contact(g)
        self.assertIsNotNone(target)
        self.assertEqual(g.next_memory, {"Q0": 0})
        self.assertIsNone(capture_hint.capture_at(g, target))
        self.key(pg.K_h)
        self.assertIsNotNone(g.hint_visit)
        self.assertNotIsInstance(g.hint_visit.illustration, capture_hint.CapturePractice)
        self.assertIsNone(g.hint_visit.part_map)
        self.assertEqual(g.bits["Q0"], 1)

    def test_missing_source_power_and_a_held_edit_do_not_offer_capture_practice(self):
        g = self.game
        self.start(42)
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.frame()
        self.remove_at("V")
        self.key(pg.K_t)
        self.frame()
        self.assertEqual((g.bits["Q0"], g.missing_data, checked_contact(g)), (1, "D0", g.pins["V"]))
        self.assertIsNone(capture_hint.capture_at(g, g.pins["V"]))
        self.key(pg.K_h)
        self.assertIsNotNone(g.hint_visit)
        self.assertNotIsInstance(g.hint_visit.illustration, capture_hint.CapturePractice)
        self.key(pg.K_ESCAPE)
        self.frame(.8)

        self.start(40)
        self.remove_at("D0")
        self.player.click(board.point(g.pins["D0"]))
        self.frame()
        self.assertEqual(g.start, g.pins["D0"])
        self.key(pg.K_t)
        self.key(pg.K_h)
        self.assertEqual((g.start, g.bits["Q0"], g.hint_visit), (g.pins["D0"], 0, None))
