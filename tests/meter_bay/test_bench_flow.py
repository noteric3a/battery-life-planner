"""The moving markers on Meter Bay fixtures must follow the instrument connections."""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, Console, font
from battery_quest.common.wiring import hole
from battery_quest.island.island_pulse import CYAN, YELLOW
from battery_quest.meter_bay.bench_board import _mounts, draw_bench, pad
from battery_quest.meter_bay.bench_paths import CAPTION, TRACE, meter_position, path_name, sections
from battery_quest.meter_bay.bench_session import Experiment


class BenchFlowTests(unittest.TestCase):
    """Check how instrument settings affect the bench current animation."""

    @classmethod
    def setUpClass(cls):
        """Start a display and a fresh font cache for the bench renderer."""
        pg.init()
        font.cache_clear()
        cls.c = Console(pg.display.set_mode(SIZE))

    @classmethod
    def tearDownClass(cls):
        """Drop cached fonts before shutting down the shared display."""
        font.cache_clear()
        pg.quit()

    def paths(self, s, t=0.5, *, color=YELLOW, steady=False):
        """Capture pulse paths for one frame, filtered by the requested current color."""
        self.c.reduced_motion = steady
        with patch("battery_quest.meter_bay.bench_board.pulse") as pulse:
            legend = draw_bench(self.c, s, s.read(), None, None, t)
        self.assertEqual(bool(legend), pulse.called)
        paths = []
        for call in pulse.call_args_list:
            self.assertEqual(call.args[3], color)
            self.assertEqual(call.kwargs["steady"], steady)
            paths.append(tuple(call.args[1]))
        return paths

    def test_reversing_ac_heats_only_the_resistor_in_each_direction(self):
        """Check that the resistor effect follows both halves of the AC cycle."""
        self.c.reduced_motion = False
        s = Experiment(20)
        traces = []
        for t in (1, 3):
            with patch("battery_quest.island.island_pulse._heat") as heat:
                draw_bench(self.c, s, s.read(), None, None, t)
                heat.assert_called_once()
                traces.append(heat.call_args.args[1])
        self.assertEqual(traces[0], traces[1][::-1])

    def test_voltage_probes_do_not_conduct_or_reverse_current(self):
        """Verify that swapping voltage probes leaves the active paths unchanged."""
        s = Experiment(2)
        active = self.paths(s)
        self.assertEqual(len(active), 3)
        s.probe(pad("B"))
        s.probe(pad("A"))
        self.assertLess(s.read().value, 0)
        self.assertEqual(self.paths(s), active)
        s.power()
        self.assertFalse(self.paths(s))

    def test_meter_supplies_only_the_measured_path_in_ohms(self):
        """Trace the meter's test current through just the resistance under test."""
        s = Experiment(7)
        s.power()
        s.select("Ω")
        s.probe(hole(0, 15, 4))  # Same strip as B.
        self.assertFalse(self.paths(s))
        s.probe(pad("C"))
        # Two tips and only the second resistor.
        self.assertEqual(len(self.paths(s, color=CYAN)), 3)
        s.probe(pad("A"))
        s.probe(pad("C"))
        self.assertEqual(len(self.paths(s, color=CYAN)), 4)

    def test_open_branch_is_dark_until_meter_bridges_it(self):
        """Confirm that inserting the ammeter restores only the interrupted branch."""
        s = Experiment(14)
        s.power()
        s.link()
        s.power()
        upper = self.paths(s)
        self.assertEqual(len(upper), 3)  # Top resistor and its two supply leads.
        s.power()
        s.select("mA")
        s.probe(pad("A"))
        s.probe(pad("D"))
        self.assertFalse(self.paths(s))
        s.power()
        both = self.paths(s)
        self.assertEqual(len(both), 7)  # Lower branch adds resistor, return and both tips.
        self.assertTrue(set(upper).issubset(both))

    def test_fork_has_two_different_one_kilohm_paths(self):
        s = Experiment(9)
        s.power()
        s.select("Ω")
        for pair, expected, shares, groups, caption in (
            ("AB", 1000, (1, 0, 0), ((0,),), "One resistor"),
            ("EF", 1000, (0, .5, .5), ((1, 2),), "Parallel"),
            ("AF", 2000, (1, .5, .5), ((0,), (1, 2)), "Series + parallel"),
            ("EB", 0, (0, 0, 0), (), "Joined · 0 Ω"),
        ):
            with self.subTest(pair=pair):
                for contact in pair:
                    s.probe(pad(contact))
                for direction in (1, -1):
                    reading = s.read()
                    self.assertAlmostEqual(reading.value, expected)
                    self.assertEqual(sections(s, reading), groups)
                    self.assertEqual(path_name(reading, groups), caption)
                    for actual, share in zip(reading.test_flow, shares, strict=True):
                        self.assertAlmostEqual(actual, direction * share)
                    s.swap()

    def test_current_does_not_animate_around_a_direct_jumper(self):
        s = Experiment(9)
        s.power()
        s.select("Ω")
        s.probe(pad("A"))
        s.probe(pad("E"))  # B and E are joined. Going around the fork adds no test current.
        self.assertEqual(sections(s, s.read()), ((0,),))
        for still in (False, True):
            paths = self.paths(s, color=CYAN, steady=still)
            self.assertEqual(len(paths), 4)  # Two grips, the first resistor and B to E.
            s.swap()
            # Fixed parts reverse in place. The probe grips change sides after a swap.
            reverse = self.paths(s, color=CYAN, steady=still)
            self.assertEqual(reverse[:2], [p[::-1] for p in paths[:2]])
            s.swap()

    def test_power_audit_disconnected_rail_and_unequal_branches(self):
        s = Experiment(15)
        s.power()
        s.select("Ω")
        s.link()
        s.probe(pad("+"))
        s.probe(pad("B"))
        self.assertIn("OL", s.read().error)
        self.assertFalse(s.read().test_flow)
        self.assertEqual(path_name(s.read(), sections(s, s.read())), "Open path · OL")
        s.link()
        s.probe(pad("D"))
        s.probe(pad("E"))
        self.assertAlmostEqual(s.read().value, 2000 / 3)
        upper, lower = s.read().test_flow
        self.assertAlmostEqual(upper, 2 / 3)
        self.assertAlmostEqual(lower, 1 / 3)

    def test_resistance_diagram_holds_still_and_clears_with_the_tips(self):
        s = Experiment(7)
        s.power()
        s.select("Ω")

        def diagram(t, steady=False):
            self.c.reduced_motion = steady
            draw_bench(self.c, s, s.read(), None, None, t)
            return tuple(pg.image.tobytes(self.c.screen.subsurface(box), "RGB") for box in (TRACE, CAPTION))

        empty = diagram(0)
        s.probe(pad("A"))
        self.assertEqual(diagram(0), empty)
        s.probe(pad("C"))
        self.assertEqual(path_name(s.read(), sections(s, s.read())), "Series")
        self.assertNotEqual(diagram(.1)[0], diagram(.7)[0])
        self.assertEqual(diagram(.1, True), diagram(.7, True))
        self.assertNotEqual(diagram(.1, True)[1], empty[1])
        s.clear()
        self.assertEqual(diagram(0), empty)

    def test_ammeter_position_and_branch_currents_survive_reversed_probes(self):
        for number, position, branches, measured in (
            (11, "Feed", (5,), 5),
            (12, "Feed", (2.5,), 2.5),
            (13, "Return", (2.5, 2.5), 2.5),
            (14, "Lower", (5, 2.5), 2.5),
            (15, "Both", (5, 2.5), 7.5),
        ):
            with self.subTest(lab=number):
                s = Experiment(number)
                self.assertEqual(meter_position(s.rig), position)
                if s.powered:
                    s.power()
                if s.linked:
                    s.link()
                s.select("mA")
                for name in s.rig.gap:
                    s.probe(pad(name))
                for sign in (1, -1):
                    self.assertFalse(s.read().branch_ma)
                    s.power()
                    self.assertAlmostEqual(s.read().value, sign * measured)
                    for actual, wanted in zip(s.read().branch_ma, branches, strict=True):
                        self.assertAlmostEqual(actual, wanted)
                    s.power()
                    s.swap()

    def test_branch_patrol_and_main_feed_draw_different_meters_on_the_same_fork(self):
        def diagram(t):
            with patch("battery_quest.meter_bay.bench_board.pulse") as flow:
                draw_bench(self.c, s, s.read(), None, None, t)
            passes = [call.args[2] for call in flow.call_args_list if call.kwargs["resistors"]]
            return pg.image.tobytes(self.c.screen.subsurface(TRACE), "RGB"), passes

        diagrams = []
        for n in (14, 15):
            s = Experiment(n)
            s.power()
            if n == 15:
                s.select("Ω")
                s.probe(pad("A"))
                s.probe(pad("B"))
                s.log()
                s.advance()
            s.link()
            s.select("mA")
            self.c.reduced_motion = False
            before, _ = diagram(.2)
            for name in s.rig.gap:
                s.probe(pad(name))
            ready, _ = diagram(.2)
            s.power()
            live, passes = diagram(.2)
            self.assertEqual(len({before, ready, live}), 3)
            self.assertEqual(len(passes), 2)
            self.assertAlmostEqual(passes[0], 2 * passes[1])
            diagrams.append(live)
            self.c.reduced_motion = True
            self.assertEqual(diagram(.97)[0], live)
            for i, part in enumerate(_mounts(s.rig)):
                box = part.name.inflate(16, 5)
                gold = self.c.screen.get_at((box.centerx, box.top)) == pg.Color(YELLOW)
                self.assertEqual(gold, n == 15 or i == 1)
            # Upper bar reaches five full segments. The lower one stops halfway through three.
            def segment(index, offset, row):
                return self.c.screen.get_at((CAPTION.left + 77 + index * 13 + offset, CAPTION.centery + row))

            self.assertEqual(segment(4, 9, -6) == pg.Color(YELLOW), n == 15)
            self.assertEqual(segment(2, 2, 6), pg.Color(YELLOW))
            self.assertNotEqual(segment(2, 8, 6), pg.Color(YELLOW))
            s.power()
            self.assertEqual(diagram(.2)[0], ready)
            s.clear()
            self.assertEqual(diagram(.2)[0], before)
        self.assertNotEqual(*diagrams)

    def test_filter_current_reverses_and_stops_at_the_plates(self):
        """Keep animated AC paths on opposite sides of the capacitor dielectric."""
        s = Experiment(20)
        charge = self.paths(s)
        self.assertEqual(len(charge), 5)
        self.assertLess(charge[-2][-1][0], charge[-1][0][0])
        self.assertEqual(self.paths(s, 2.5), [p[::-1] for p in charge])
        self.assertEqual(len(self.paths(s, 0, steady=True)), 5)

    def test_filter_ohmmeter_keeps_test_current_direction_with_generator_off(self):
        """Let probe polarity alone set the direction of the meter's test current."""
        s = Experiment(20)
        s.power()
        s.select("Ω")
        s.probe(pad("A"))
        s.probe(pad("B"))
        self.assertAlmostEqual(s.read().value, 1000)
        paths = self.paths(s, color=CYAN)
        self.assertEqual(len(paths), 3)  # The two probes and the resistor only.
        self.assertEqual(self.paths(s, 2.5, color=CYAN), paths)
        for t in (0.5, 2.5):
            legend = draw_bench(self.c, s, s.read(), None, None, t)
            self.assertEqual(legend, (CYAN, "Meter test current  ·  supply off"))
        s.swap()
        self.assertEqual(self.paths(s, color=CYAN)[0], paths[0][::-1])
