"""Check practice readings using the switches on the free Explain page."""

import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.island import gate_hint_output as output, open_hint
from tests.island import test_open_hint as lessons


class PracticeReadings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lessons.OpenHintPlay.setUpClass()
        cls.addClassCleanup(lessons.OpenHintPlay.doClassCleanups)

    def setUp(self):
        self.play = lessons.OpenHintPlay()
        self.addCleanup(self.play.doCleanups)
        self.play.setUp()
        self.text = self.enterContext(patch.object(output, "show", wraps=output.show))

    def enter(self):
        visit, self.before = self.play.open_visit()
        self.play.frame(.8)
        self.play.key(pg.K_RETURN)
        self.play.frame(.25)
        self.assertEqual(visit.page, 1)
        return visit.illustration

    def reading(self, bit, status, key=None):
        if key is not None:
            self.play.key(key)
        self.text.reset_mock()
        self.play.frame(.01)
        screen = self.play.game.c.screen
        practice = self.play.game.hint_visit.illustration
        self.assertEqual(practice.output, bit)
        self.assertEqual([call.args[2] for call in self.text.call_args_list],
                         [f"Output {practice.gate.pins[-1]}", status])
        self.assertEqual(self.play.state(), self.before)
        return pg.image.tobytes(screen.subsurface(output.CARD), "RGB")

    def test_connected_second_input_with_no_bit_is_not_diagnosed_as_a_missing_wire(self):
        self.play.start(9, "T O2, A T1, O L, K R1, R2 -", alternate=True)
        practice = self.enter()
        self.assertEqual(practice.pin, "O1")
        circuit = self.play.game.circuit
        self.assertEqual(circuit.nodes["T"], circuit.nodes["O2"])
        self.reading(None, "Check both")
        self.reading(None, "Check O2", pg.K_2)
        self.reading(None, "Check O2", pg.K_3)
        self.play.click(open_hint.OTHER_CHOICES[2].center)
        self.reading(1, "5 V · High")
        self.reading(1, "5 V · High", pg.K_2)
        self.play.click(open_hint.OTHER_CHOICES[0].center)
        self.reading(None, "Check O2")
        self.play.click(open_hint.OTHER_PAD.center)
        self.reading(0, "0 V · Low")
        self.assertEqual(practice.values, (None, None))
        self.assertEqual(circuit.nodes["T"], circuit.nodes["O2"])

    def test_two_unknowns_can_be_sampled_explicitly_then_compared_with_the_real_gate(self):
        for steady in (False, True):
            self.play.start(8, "P L, K R1, R2 -", steady=steady, alternate=steady)
            practice = self.enter()
            self.reading(None, "Check P2", pg.K_3)
            self.play.key(pg.K_4, repeat=True)
            self.play.key(pg.K_4, mod=pg.KMOD_CTRL)
            self.reading(None, "Check P2")
            self.reading(0, "0 V · Low", pg.K_KP4)
            self.play.click(open_hint.TRY_OTHER.center)
            self.reading(1, "5 V · High")
            self.assertEqual(practice.values, (None, None))
            self.play.key(pg.K_RETURN)
            self.play.frame()
            self.play.key(pg.K_z)
            self.play.frame()
            visit = self.play.game.hint_visit
            self.assertTrue(visit.zoomed)
            self.assertTrue(all(visit.part_map.readings[pin] is None for pin in ("P1", "P2", "P")))
            self.play.key(pg.K_4)
            self.play.key(pg.K_LEFT)
            self.play.frame()
            self.reading(1, "5 V · High")
            self.reading(None, "Check P2", pg.K_4)
            self.play.key(pg.K_ESCAPE)
            self.play.frame(.8)
            self.assertEqual(self.play.state(), self.before)

    def test_try_other_does_not_override_a_real_bit_or_add_a_second_input_to_not(self):
        for index, plan in ((8, "A P1, P L, K R1, R2 -"), (7, "N L, K R1, R2 -")):
            self.play.start(index, plan)
            practice = self.enter()
            self.play.key(pg.K_3)
            self.play.frame()
            original = (practice.output, practice.changed, practice.values)
            self.play.key(pg.K_4)
            self.play.click(open_hint.TRY_OTHER.center)
            self.play.click(open_hint.OTHER_PAD.center)
            self.play.click(open_hint.OTHER_CHOICES[1].center)
            self.play.frame()
            self.assertEqual((practice.output, practice.changed, practice.values), original)
            self.play.key(pg.K_ESCAPE)
            self.play.frame(.8)

    def test_first_frame_already_shows_the_bit_and_only_motion_marks_its_arrival(self):
        for steady in (False, True):
            self.play.start(7, "N L, K R1, R2 -", steady=steady)
            self.enter()
            self.reading(None, "N1 open")
            self.play.click(open_hint.SOURCES[1].center)
            first = self.reading(1, "5 V · High")
            self.play.frame(.8)
            arrival = self.reading(1, "5 V · High")
            self.play.frame(.4)
            settled = self.reading(1, "5 V · High")
            self.assertEqual(first, settled)
            self.assertEqual(arrival == settled, steady)
            self.reading(0, "0 V · Low", pg.K_3)
            self.reading(None, "N1 open", pg.K_1)
            self.play.key(pg.K_ESCAPE)
            self.play.frame(.8)

    def test_high_enable_releases_the_output_even_with_power(self):
        self.play.start(7, "A N1, N L, K R1, R2 -")
        self.play.remove_supply("N-")
        self.enter()
        self.reading(None, "EN open")
        self.reading(None, "EN high", pg.K_2)
        self.reading(1, "5 V · High", pg.K_1)
        self.reading(0, "0 V · Low", pg.K_3)
        released = self.reading(None, "EN high", pg.K_2)
        self.play.frame(.8)  # No old signal should arrive after EN goes high.
        self.assertEqual(self.reading(None, "EN high"), released)

    def test_power_and_return_are_separate_requirements(self):
        self.play.start(8, "A P1, B P2, P L, K R1, R2 -")
        self.play.remove_supply("P+")
        self.enter()
        self.reading(None, "No power")
        self.reading(None, "No power", pg.K_2)
        self.reading(None, "No return", pg.K_1)
        self.reading(0, "0 V · Low", pg.K_2)

    def test_power_copy_has_its_own_enable_switch(self):
        self.play.start(7, "A N1, N L, K R1, R2 -")
        self.play.remove_supply("N+")
        self.enter()
        self.reading(None, "No power")
        self.reading(None, "No power", pg.K_2)
        self.reading(None, "EN open", pg.K_1)
        self.reading(1, "5 V · High", pg.K_2)
