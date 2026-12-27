"""Read a single electrical sample at the player's own pace."""

from battery_quest.island import replay_controls as controls
from battery_quest.island.island_flow import PART_TIME
from battery_quest.workbench import board_workspace as ui
from tests.island.test_board_workspace import BoardWindowFixture, pg
from tests.island.test_island import BUILDS, build


class ReplayControls(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = False

    def image(self):
        return pg.image.tobytes(self.g.c.screen.subsurface(self.ui.board_frame()), "RGB")

    def test_pause_stops_the_trace_until_resume_in_both_layouts(self):
        self.begin(1, wired=True)
        g = self.g
        before = g.snapshot(), g.past.copy(), g.future.copy(), g.stage, g.hints
        for guide in (False, True):
            if guide:
                self.key(pg.K_F2, .72)
            self.key(pg.K_RETURN, .23)
            self.use(controls.PAUSE.center)
            elapsed = g.flow_elapsed
            self.assertLess(elapsed, .3)
            self.assertTrue(g.flow_paused)
            self.assertFalse(g.is_lit("A"))
            image = self.image()
            self.frame(15)
            self.assertEqual(self.image(), image)
            self.assertEqual(g.flow_elapsed, elapsed)
            self.assertFalse(g.path.exists())
            self.key(pg.K_p, .12)
            self.assertFalse(g.flow_paused)
            self.assertAlmostEqual(g.flow_elapsed, elapsed + .12)
            self.key(pg.K_ESCAPE)
            self.assertEqual((g.snapshot(), g.past, g.future, g.stage, g.hints), before)

    def test_no_queued_confirmation_or_unseen_resume(self):
        self.begin(1, wired=True)
        g = self.g
        send = self.player.meter_key
        send(pg.K_RETURN)
        for key in (pg.K_RETURN, pg.K_SPACE, pg.K_KP_ENTER, pg.K_p, pg.K_RIGHT):
            send(key)
        self.assertEqual((g.mode, g.flow_paused), ("flow", False))
        self.frame(.13)
        self.key(pg.K_p, repeat=True)
        self.key(pg.K_p, mod=pg.KMOD_CTRL)
        self.key(pg.K_RETURN, repeat=True)
        self.assertEqual((g.mode, g.flow_paused), ("flow", False))
        send(pg.K_p)
        send(pg.K_p)
        self.frame(12)
        self.assertEqual((g.mode, g.flow_paused), ("flow", True))
        self.assertFalse(g.path.exists())
        self.key(pg.K_KP_ENTER)
        self.assertEqual((g.mode, g.best[1], g.flow_paused), ("win", 3, False))

    def test_step_into_a_gate_and_back_to_the_start_without_testing_a_new_row(self):
        self.begin(8, wired=True)
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_2)
        before = g.snapshot(), g.bits.copy(), g.stage, g.hints
        self.key(pg.K_RETURN, .01)
        flow = g.flow
        stops = list(flow.stops())
        self.assertIn(flow.parts["P+", "P"] - PART_TIME / 2, stops)
        for point in stops[1:]:
            self.use(controls.NEXT.center, delay=.01)
            self.assertTrue(g.flow_paused)
            self.assertAlmostEqual(g.flow_phase, point)
            self.assertEqual(g.is_lit("L"), point >= flow.leds["L"])
        self.key(pg.K_RIGHT)
        self.assertEqual(g.flow_phase, flow.stages)
        for point in reversed(stops[:-1]):
            self.key(pg.K_LEFT, .01)
            self.assertAlmostEqual(g.flow_phase, point)
        self.use(controls.PREV.center)
        self.assertEqual(g.flow_phase, 0)
        self.assertIs(g.flow, flow)
        self.assertFalse(g.is_lit("L"))
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), before)

    def test_step_across_a_jumper_in_both_directions_and_restore_the_origin(self):
        g = self.g
        g.begin(1)
        g.set_page(1)
        g.place_all()
        for pair in build(g.pins, BUILDS[1], alternate=True):
            for end in pair:
                g.connect(end)
        self.frame()
        self.key(pg.K_RETURN, .01)
        self.assertEqual(g.page, 0)
        self.key(pg.K_RIGHT)
        self.assertEqual(g.page, 0)
        self.key(pg.K_RIGHT)
        self.assertEqual(g.page, 1)
        self.frame(10)
        self.assertEqual(g.page, 1)
        self.key(pg.K_LEFT)
        self.assertEqual(g.page, 0)
        self.click(ui.QUICK.center)
        self.assertEqual((g.page, g.mode, g.flow_paused), (1, "play", False))

    def test_reduced_motion_holds_the_whole_trace_and_resumes_the_remaining_time(self):
        self.begin(1, wired=True)
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        self.key(pg.K_RETURN, 3.5)
        self.key(pg.K_p)
        self.assertTrue(g.is_lit("A"))
        image = self.image()
        for key in (pg.K_LEFT, pg.K_RIGHT):
            self.key(key, 6)
            self.assertTrue(g.flow_paused)
            self.assertEqual(g.flow_phase, g.flow.stages)
            self.assertEqual(image, self.image())
        self.use(controls.PAUSE.center, delay=.45)
        self.assertEqual((g.mode, g.flow_paused), ("flow", False))
        self.frame(.1)
        self.assertEqual((g.mode, g.best[1]), ("win", 3))

    def test_logic_board_preserves_observation_on_pause_skip_and_cancel(self):
        self.g.open_logic_board()
        self.frame()
        s = self.g.sandbox
        self.click(ui.QUICK.center)
        before = s.snapshot(), s.tips.copy(), s.manual_reading, s.path.read_bytes()
        for key in (pg.K_ESCAPE, pg.K_SPACE):
            self.key(pg.K_RETURN, .12)
            self.key(pg.K_p, 10)
            self.assertTrue(s.flow_paused)
            self.key(key)
            self.assertEqual((s.mode, s.flow_paused), ("play", False))
            self.assertEqual((s.snapshot(), s.tips, s.manual_reading, s.path.read_bytes()), before)
