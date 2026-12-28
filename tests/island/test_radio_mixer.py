"""The drawing is a separate experiment. The board scope follows the player's wiring."""

import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.common.wiring import hole
from battery_quest.island import island_board as board
from battery_quest.island import island_lab_view
from battery_quest.island.island_circuit import Circuit
from battery_quest.island.island_editor import MOVE_TIP
from battery_quest.island.island_hint import HELP_BUTTON, REVIEW
from battery_quest.island.island_lab_view import MIXER_CASES, SCOPE_LIVE, mixer_output
from battery_quest.island.island_meter import meter, meter_cue, readout, wave_time
from tests.island import test_campaign as play
from tests.island.test_island import BUILDS, build


class RadioMixer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.p = play.CampaignChecks()
        self.addCleanup(self.p.doCleanups)
        self.p.setUp()
        self.g = self.p.g
        self.g.begin(23)
        self.key = self.p.meter_key
        self.click = self.p.click

    def hover(self, point):
        self.p.app.event(pg.event.Event(pg.MOUSEMOTION, pos=point, rel=(0, 0), buttons=(0, 0, 0)))
        self.p.app.draw()

    def connect(self, plan, *, spare=False):
        for wire in build(self.g.pins, plan, alternate=spare):
            for end in wire:
                self.click(board.point(end))
            self.assertIn(wire, self.g.wires)

    def mixer_help(self, *, paid=0):
        g = self.g
        before = g.snapshot(), g.past.copy(), g.marked_wire, g.probe_index, g.measured
        self.click(HELP_BUTTON.center)
        self.p.app.advance(.8)
        self.p.app.draw()
        visit = g.hint_visit
        self.assertIsNotNone(visit)
        self.assertEqual(visit.paid, bool(paid))
        self.assertTrue(visit.manual)
        if paid:
            self.assertEqual((visit.title, len(visit.lines)), (f"Hint {paid}", 2))
            self.assertNotRegex(" ".join(visit.lines), r"\b[RTU][12]\b")
        else:
            self.assertEqual(len(visit.lines), 1)
        for page in range(len(visit.lines)):
            self.p.app.advance(20)
            self.p.app.draw()
            self.assertIs(g.hint_visit, visit)
            self.assertEqual(visit.page, page)
            self.key(pg.K_RETURN)
        self.p.app.advance(.8)
        self.p.app.draw()
        self.assertIsNone(g.hint_visit)
        self.assertEqual((g.snapshot(), g.past, g.marked_wire, g.probe_index, g.measured), before)
        return visit.illustration

    def test_saved_mixer_hints_follow_either_missing_source_and_the_real_repair(self):
        cases = (
            ("+ U2, W T1, - R1, U1 T2 M", "M R2", False, ("+", "W"), 1),
            ("+ T2, - U2, R1 T1 U1 M", "W R2", True, ("+", "-"), 0),
        )
        for plan, repair, spare, sources, amplitude in cases:
            with self.subTest(plan=plan):
                g = self.g
                self.p.app.settings["reduced_motion"] = g.c.reduced_motion = spare
                g.begin(23)
                self.click((1171, 44))
                self.connect(plan, spare=spare)
                self.p.check_circuit()
                self.key(pg.K_h)
                self.assertFalse(g.hint_visit.paid)
                self.p.dismiss_hint()
                self.assertEqual(g.hints, 0)
                for number in (1, 2):
                    tip = self.mixer_help(paid=number)
                    self.assertEqual((g.hints, g.rating), (number, 3 - number))
                    self.assertEqual(tip.inputs, sources)
                    self.assertAlmostEqual(tip.signal[0], 2.5)
                    self.assertAlmostEqual(tip.signal[1], amplitude)
                    self.assertEqual((tip.phase, tip.sample), (None, 2.5))
                self.click(REVIEW[1].center)
                saved = g.snapshot(), g.speech()
                self.g = g = self.p.reopen_island()
                g.begin(23)
                self.assertTrue(g.drafts.restore(g))
                self.assertEqual((g.snapshot(), g.speech()), saved)
                self.assertEqual((g.hints, g.shown_hint, g.hint_page), (2, 2, 1))
                self.connect("+ R1", spare=spare)  # The old second hint prescribed this on both boards.
                self.assertTrue(g.circuit.error)
                self.assertEqual(bool(g.circuit.short), not spare)
                self.assertEqual(g.reading, (5, 0) if spare else None)
                self.assertEqual(g.live_paid_hint(2).signal, g.reading)
                self.assertNotEqual(g.speech(), saved[1])
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual((g.snapshot(), g.speech()), saved)
                self.connect(repair, spare=spare)
                self.assertTrue(g.has_task_help)
                self.assertEqual((g.shown_hint, g.measured), (0, 0))
                self.assertAlmostEqual(g.reading[0], 5 / 3)
                self.assertAlmostEqual(g.reading[1], 2 / 3)
                self.key(pg.K_UP)
                self.key(pg.K_DOWN)
                self.p.check_circuit()
                self.assertEqual((g.mode, g.hints, g.rating), ("win", 2, 1))

    def test_mixer_midpoint_alone_does_not_prove_the_wave_is_connected(self):
        g = self.g
        self.click((1171, 44))
        self.connect("+ R1, R2 T1, T2 M U1, U2 -")
        tip = self.mixer_help(paid=1)
        self.assertAlmostEqual(tip.signal[0], 5 / 3)
        self.assertEqual(tip.signal[1], 0)
        self.assertNotIn("W", tip.inputs)
        self.key(pg.K_UP)
        self.key(pg.K_DOWN)
        self.p.check_circuit()
        self.assertEqual((g.mode, g.measured, g.hints), ("play", 0, 1))

    def test_free_mixer_help_follows_real_holds_without_recording_a_reading(self):
        g = self.g
        self.p.place_wires(23)
        steps = ((pg.K_DOWN, 0, None, 1.67), (pg.K_UP, 1, 1, 2.33),
                 (pg.K_DOWN, 2, 3, 1.00), (pg.K_v, 2, None, 1.67))
        for key, measured, phase, volts in steps:
            with self.subTest(measured=measured, phase=phase):
                self.key(key)
                tip = self.mixer_help()
                self.assertEqual((g.measured, g.hints, tip.phase), (measured, 0, phase))
                self.assertEqual(tip.inputs, ("+", "W", "-"))
                self.assertEqual(tip.sample, volts)
        self.p.check_circuit()
        self.assertEqual((g.mode, g.rating), ("win", 3))

    def test_three_practice_layouts_match_the_solver_and_preserve_the_repair(self):
        g = self.g
        g.start_repair()
        self.p.check_circuit()
        wire = g.wire_marker
        self.assertTrue(wire)
        layout = g.snapshot()
        self.click(g.lab_button.center)
        self.assertEqual(g.mode, "lab")
        for i, plan in enumerate(("+ R1, + T1, R2 T2 U2 M", "+ R1, W T1, R2 T2 U2 M", BUILDS[23])):
            self.click(MIXER_CASES[i].center)
            self.assertEqual(g.mixer_stage, i)
            expected = meter(Circuit(g.level, g.pins, build(g.pins, plan)))
            for actual, value in zip(mixer_output(i), expected):
                self.assertAlmostEqual(actual, value)
            self.key(pg.K_DOWN)
            self.assertEqual(g.lesson_probe, g.probes[2])
            self.key(pg.K_v)
            self.assertEqual(g.lesson_probe, g.probes[0])
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.wire_marker), (layout, wire))
        self.assertEqual((g.hints, g.measured, g.probe_index), (0, 0, 0))

    def test_radio_drawing_points_back_to_the_board_to_record_a_peak(self):
        g = self.g

        def shown(cue):
            with patch.object(g.c, "text", wraps=g.c.text) as labels:
                self.p.app.draw()
            self.assertIn("Practice here. " + cue, [call.args[0] for call in labels.call_args_list])

        self.click((692, 36))
        self.assertTrue(g.can_repair)
        shown("Choose Start empty to build your own mixer.")
        self.key(pg.K_RETURN)
        self.p.place_wires(23)
        original = g.snapshot()
        self.key(pg.K_DOWN)
        self.assertIn("Hold crest [Up]", g.message)
        self.click((692, 36))
        shown("Choose To board to record a peak on your circuit.")
        self.key(pg.K_UP)
        self.assertEqual(g.lesson_probe, g.probes[1])
        self.assertEqual((g.snapshot(), g.probe_index, g.measured), (original, 0, 0))
        self.key(pg.K_RETURN)
        self.key(pg.K_UP)
        self.assertEqual((g.snapshot(), g.probe_index, g.measured), (original, 1, 1))
        self.assertEqual(readout(g.reading, g.now, g.probes[1]), "2.33 V")

    def test_lesson_keys_cannot_move_the_players_probes(self):
        g = self.g
        self.p.place_wires(23)
        self.key(pg.K_UP)
        self.key(pg.K_m)
        for pin in ("W", "M"):
            self.click(board.point(g.pins[pin]))
        before = list(g.tips), g.manual_reading
        g.teach()
        for i, key in enumerate((pg.K_KP1, pg.K_2, pg.K_KP3)):
            self.key(key)
            self.key(pg.K_1, repeat=True)
            self.key(pg.K_2, mod=pg.KMOD_CTRL)
            self.key(pg.K_4)
            self.assertEqual(g.mixer_stage, i)
        self.key(pg.K_DOWN)
        self.key(pg.K_ESCAPE)
        self.assertEqual((list(g.tips), g.manual_reading), before)
        self.assertEqual((g.probe_index, g.measured), (1, 1))

    def test_source_hover_and_live_button_do_not_change_recorded_points(self):
        g = self.g
        self.p.place_wires(23)
        for reduced in (False, True):
            g.c.reduced_motion = reduced
            self.key(pg.K_UP)
            for pos in (board.body(g, 0).center, board.card(g, 0).center):
                self.hover(pos)
                self.assertTrue(g.comparing_wave)
                self.assertEqual(wave_time(g), 1)
            self.hover(SCOPE_LIVE.center)
            self.assertFalse(g.comparing_wave)
            self.click(SCOPE_LIVE.center)
            self.assertEqual((g.probe_index, g.measured), (0, 1))
            self.assertEqual(wave_time(g), 0 if reduced else g.now % 4)
        self.key(pg.K_UP)
        self.assertEqual(wave_time(g), 1)
        self.key(pg.K_DOWN)
        self.assertEqual(wave_time(g), 3)
        self.key(pg.K_v)
        self.assertTrue(g.ready)
        self.assertEqual(wave_time(g), 0)

    def test_no_comparison_or_sampling_while_holding_a_wire_or_hand_probe(self):
        g = self.g
        self.p.place_wires(23)
        self.click(board.point(g.pins["M"]))
        self.hover(board.body(g, 0).center)
        self.assertFalse(g.comparing_wave)
        self.key(pg.K_UP)
        self.click((1079, 292))
        self.assertEqual(g.start, g.pins["M"])
        self.key(pg.K_ESCAPE)
        self.key(pg.K_m)
        self.click(board.point(hole(0, 1, 10)))
        self.hover(board.card(g, 0).center)
        self.assertFalse(g.comparing_wave)
        self.assertTrue(g.red_open)
        self.assertEqual(meter_cue(g).control, "Clear tips")
        self.key(pg.K_BACKSPACE)
        self.assertFalse(g.red_open)
        self.assertEqual(g.measured, 0)

    def test_check_with_hand_probes_freezes_the_source_at_the_sampled_time(self):
        g = self.g
        self.p.place_wires(23)
        self.key(pg.K_UP)
        self.key(pg.K_m)
        for pin in ("W", "-"):
            self.click(board.point(g.pins[pin]))
        g.time = 7
        g.check()
        self.p.app.advance(.3)
        self.assertEqual(g.mode, "flow")
        self.assertEqual(wave_time(g), 3)
        self.p.wait_for_check()
        self.assertEqual(wave_time(g), g.now % 4)
        self.assertEqual(g.measured, 1)

    def test_open_scope_names_the_move_that_preserves_the_working_probe(self):
        g = self.g
        self.p.place_wires(23)
        self.key(pg.K_m)
        original = g.snapshot(), g.past.copy(), g.future.copy()
        spare = hole(0, 1, 10)

        def scope_labels():
            with patch.object(island_lab_view, "center", wraps=island_lab_view.center) as labels:
                self.p.app.draw()
            return {call.args[2]: call.args[1] for call in labels.call_args_list}

        for pair, bad, pin, name, destination in (
            ((g.pins["M"], spare), 1, "-", "black", "the 0 V rail"),
            ((spare, g.pins["-"]), 0, "W", "red", "W"),
        ):
            with self.subTest(name=name):
                for h in pair:
                    self.click(board.point(h))
                self.assertEqual(g.open_tips, (bad,))
                for working_selected in (False, True):
                    if working_selected:
                        self.click(MOVE_TIP[1 - bad].center)
                        self.assertEqual(g.moving_tip, 1 - bad)
                    labels = scope_labels()
                    self.assertEqual(labels[(1101, 317)], f"{name.title()}   •   OPEN")
                    self.assertEqual(labels[(1101, 346)], f"Move {name}, then {destination}.")
                self.click(MOVE_TIP[bad].center)
                self.assertEqual(g.moving_tip, bad)
                self.assertEqual(scope_labels()[(1101, 346)], f"Put {name} on {destination}.")
                self.click(board.point(g.pins[pin]))
                self.assertEqual(g.tips[1 - bad], pair[1 - bad])
                self.assertEqual(g.tips[bad], g.pins[pin])
                self.assertIsNotNone(g.manual_reading)
                self.assertFalse(g.measured)
                self.assertEqual((g.snapshot(), g.past, g.future), original)
                self.key(pg.K_BACKSPACE)
