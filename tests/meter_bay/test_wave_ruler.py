"""Play Triple T's enlarged time and voltage demonstrations through the real guide."""

from itertools import permutations
import unittest

from battery_quest.meter_bay.bench_demo import TRY, setup_example
from battery_quest.meter_bay.bench_instruments import scope_marks, scope_sample, GRID
from battery_quest.meter_bay.bench_wave import GRAPH, WaveRuler, point_at
from tests.meter_bay import test_meter_bay_play as play

pg = play.pg


class WavePractice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.MeterBayPlay.setUpClass()
        cls.addClassCleanup(play.MeterBayPlay.tearDownClass)

    def test_every_pair_uses_elapsed_time_between_actual_extrema_in_either_order(self):
        example = setup_example("Scope", 2)
        reading = example.read()
        for i, j in permutations(range(4), 2):
            with self.subTest(start=i, end=j):
                wave = WaveRuler(reading, example.scale)
                wave.pick(i)
                self.assertIsNone(wave.gap)
                wave.pick(j)
                self.assertAlmostEqual(wave.gap, abs(i - j) * .5)
                self.assertEqual(wave.solved, {i % 2} if abs(i - j) == 2 else set())
                for k, _, (x, y) in wave.markers():
                    ms, volts = scope_sample(reading, example.scale, GRID.w * (x - GRAPH.x) / GRAPH.w)
                    self.assertEqual(ms, wave.points[k][0])
                    self.assertAlmostEqual(volts, 4.5 if k % 2 == 0 else .5)
                    self.assertEqual((x, y), point_at(ms, volts, example.scale))

    def visit(self, steady):
        self.player = play.MeterBayPlay()
        self.addCleanup(self.player.doCleanups)
        self.bay = self.player.window_lab(17)
        self.app = self.player.app
        self.app.settings["reduced_motion"] = self.bay.c.reduced_motion = steady
        for key in (pg.K_4, pg.K_a, pg.K_MINUS, pg.K_RIGHT, pg.K_SPACE, pg.K_UP, pg.K_m):
            self.player.key(key)
        self.assertIsNotNone(self.bay.scope_anchor)
        self.original = self.state()
        self.player.key(pg.K_F1)
        self.click(self.bay.guide_tabs()["Scope"][1].center)
        self.frame(.9)
        self.v = self.player.game.hint_visit
        self.key(pg.K_RIGHT)
        return self.v.illustration

    def state(self):
        s = self.bay.session
        return s.settings(), self.bay.scope_anchor, s.history[:], s.hints

    def frame(self, delay=.3):
        self.app.advance(delay)
        self.app.draw()

    def key(self, key, *, delay=.3, **kwargs):
        self.app.event(pg.event.Event(pg.KEYDOWN, key=key, **kwargs))
        self.frame(delay)

    def click(self, pos):
        self.player.click(pos, dismiss_dialogue=False)
        self.frame(.14)

    def test_zoom_and_measure_in_both_directions_keep_real_held_scope_unchanged(self):
        demo = self.visit(False)
        self.assertEqual(demo.example.scale, .1)
        self.click(TRY.center)
        self.assertEqual(demo.example.scale, .2)
        self.assertEqual(demo.example.read().frequency, 1000)
        self.key(pg.K_z)
        self.assertEqual(demo.example.scale, .1)
        self.key(pg.K_RIGHT)
        wave = demo.ruler
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.key(pg.K_3, repeat=True)
        self.assertFalse(wave.picked)
        self.click(GRAPH.center)
        self.assertIsNone(self.v.leaving)
        self.key(pg.K_KP1)
        self.key(pg.K_2)
        self.assertIn("half", self.v.current_line)
        self.assertFalse(wave.solved)
        self.key(pg.K_4)
        self.key(pg.K_KP1)
        self.assertIn("kept going", self.v.current_line)
        self.assertFalse(wave.solved)
        markers = list(wave.markers())
        self.click(markers[2][1].center)
        self.click(markers[0][2])
        self.assertEqual(wave.solved, {0})
        self.key(pg.K_2)
        self.key(pg.K_4)
        self.assertEqual(wave.solved, {0, 1})
        self.assertIn("Both ways", self.v.current_line)
        self.click(TRY.center)
        self.assertEqual((wave.picked, wave.solved), ((), {0, 1}))
        self.key(pg.K_RIGHT)
        high, low = scope_marks(demo.example.read(), demo.example.scale)
        self.click(point_at(high.ms, high.volts, demo.example.scale))
        self.assertEqual(demo.cursor, high.pos)
        self.key(pg.K_DOWN)
        self.assertEqual(demo.cursor, low.pos)
        self.key(pg.K_LEFT)
        self.assertFalse(demo.ruler.solved)
        self.key(pg.K_ESCAPE, delay=.8)
        self.assertIsNone(self.player.game.hint_visit)
        self.player.key(pg.K_F1)
        self.assertEqual(self.original, self.state())

    def test_measuring_sweep_settles_immediately_in_steady_mode(self):
        for steady in (False, True):
            demo = self.visit(steady)
            self.key(pg.K_RIGHT)
            self.key(pg.K_1)
            self.key(pg.K_1)
            self.assertFalse(demo.ruler.picked)
            self.key(pg.K_1)
            self.key(pg.K_3, delay=.18)
            panel = self.app.canvas.screen.subsurface(GRAPH)
            at_start = pg.image.tobytes(panel, "RGB")
            self.frame(.8)
            self.assertEqual(at_start == pg.image.tobytes(panel, "RGB"), steady)
            self.assertEqual(self.original, self.state())

    def test_time_to_think_keeps_the_first_mark_and_next_still_works(self):
        demo = self.visit(False)
        self.frame(self.v.duration + 1)
        self.assertEqual(demo.page, 2)
        self.key(pg.K_2)
        self.frame(3 * self.v.duration)
        self.assertEqual((self.v.page, demo.ruler.picked), (2, (1,)))
        self.key(pg.K_4)
        self.assertEqual(demo.ruler.solved, {1})
        self.frame(12)
        self.click(self.v.controls[-1].center)
        self.assertEqual(demo.page, 3)
        self.assertFalse(self.v.manual)
        self.assertEqual(self.original, self.state())
