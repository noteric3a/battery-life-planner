"""The reading survives a paused action on both versions of the probe toolbar."""

from battery_quest.island.island_editor import CLEAR_TIPS, MOVE_TIP, SWAP_TIPS
from battery_quest.sandbox.sandbox_library import RUN
from battery_quest.workbench.board_workspace import CHECK, PRIMARY
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class ProbeButtons(BoardWindowFixture):
    def inverter(self):
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_n)
        s = self.g.sandbox
        self.assertEqual(s.manual_reading, "5.00 V")
        return s

    @staticmethod
    def reading(g):
        return (tuple(g.tips), g.moving_tip, g.manual_reading, g.snapshot(), len(g.past), len(g.future))

    def protected(self, g):
        before = self.reading(g)
        for key, target, label in ((pg.K_s, SWAP_TIPS, "Swap"), (pg.K_BACKSPACE, CLEAR_TIPS, "Clear"),
                                   (pg.K_m, g.meter_button, "Wiring")):
            self.key(key, delay=.02)
            self.assertEqual(g.probe_pause[0], label)
            self.assertEqual(before, self.reading(g))
            self.use(target.center, delay=.02)
            self.assertEqual(g.probe_pause[0], label)
            self.assertEqual(before, self.reading(g))

    def test_clicks_and_keys_protect_the_not_output_until_cancelled(self):
        s = self.inverter()
        tips = s.tips.copy()
        saved = s.path.read_bytes()
        for dock in (False, True):
            if dock:
                self.key(pg.K_F2)
            for index in (0, 1):
                self.use(MOVE_TIP[index].center)
                self.assertEqual(s.moving_tip, index)
                self.protected(s)
                self.assertEqual(s.path.read_bytes(), saved)
                self.use(MOVE_TIP[index].center)
                self.assertIsNone(s.probe_pause)
                self.assertIsNone(s.moving_tip)
                self.use(SWAP_TIPS.center)
                self.assertEqual((s.manual_reading, s.tips), ("-5.00 V", tips[::-1]))
                self.key(pg.K_s)
                self.assertEqual((s.manual_reading, s.tips), ("5.00 V", tips))
        self.use(CLEAR_TIPS.center)
        self.assertEqual(s.tips, [])
        self.use(s.meter_button.center)
        self.assertIsNone(s.tips)

    def test_pier_lab_keeps_its_last_measurement_while_moving_black(self):
        self.begin(22, True)
        g = self.g
        self.key(pg.K_m)
        for pin in ("M", "-"):
            self.use(board.point(g.pins[pin]))
        self.use(MOVE_TIP[1].center)
        self.assertEqual(g.measured, 0)
        for dock in (False, True):
            if dock:
                self.key(pg.K_F2)
            self.protected(g)
            if dock:
                self.use(g.lab_button.center)
                self.assertEqual(g.probe_pause[0], "Wiring")
            self.assertEqual((g.moving_tip, g.measured), (1, 0))
            self.assertAlmostEqual(g.manual_reading[0], 1)
        self.use(board.point(g.pins["+"]))
        self.assertIsNone(g.probe_pause)
        self.assertIsNone(g.moving_tip)
        self.assertAlmostEqual(g.manual_reading[0], -4)
        self.assertTrue(g.ready)

    def test_dismissing_color_by_swap_keeps_the_active_tip_and_contact(self):
        s = self.inverter()
        self.key(pg.K_TAB)
        self.move(self.ui.project(board.point(s.pins["X1"])))
        self.key(pg.K_c)
        self.key(pg.K_w)
        self.assertFalse(self.ui.strip.open)
        self.assertEqual(self.ui.contacts.target, s.pins["X1"])
        before = self.reading(s)
        for dock in (False, True):
            if dock:
                self.key(pg.K_F2)
            self.key(pg.K_c)
            self.key(pg.K_s)
            self.assertFalse(self.ui.strip.open)
            self.assertEqual((s.probe_pause[0], self.ui.contacts.target), ("Swap", s.pins["X1"]))
            self.assertEqual(self.reading(s), before)
        self.key(pg.K_RETURN)
        self.assertEqual((s.manual_reading, s.tips[0]), ("0.00 V", s.pins["X1"]))
        self.assertIsNone(s.probe_pause)

    def paused_check(self, g, target, action):
        before = self.reading(g)
        for key in (pg.K_RETURN, pg.K_KP_ENTER, None):
            if key:
                self.key(key, delay=.01)
            else:
                self.use(target.center, delay=.01)
            self.assertEqual(g.probe_pause[0], action)
            self.assertEqual(g.mode, "play")
            self.assertEqual(self.reading(g), before)

    def test_check_and_finish_both_wait_for_the_black_probe(self):
        self.begin(22, True)
        g = self.g
        self.key(pg.K_m)
        for pin in ("M", "-"):
            self.use(board.point(g.pins[pin]))
        for ready in (False, True):
            self.use(MOVE_TIP[1].center)
            for dock in (True, False):
                self.key(pg.K_F2)
                self.assertEqual(self.ui.panels, dock)
                self.paused_check(g, CHECK, "Finish level" if ready else "Check circuit")
                self.assertEqual((g.ready, g.measured, g.moving_tip), (ready, int(ready), 1))
                self.assertNotIn(22, g.best)
            if not ready:
                self.use(board.point(g.pins["+"]))
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.moving_tip)
        self.click(PRIMARY.center)
        self.frame(10)
        self.assertEqual((g.mode, g.best[22]), ("win", 3))

    def test_sandbox_run_pauses_without_changing_the_gate_or_saved_circuit(self):
        s = self.inverter()
        self.key(pg.K_TAB)
        saved = s.path.read_bytes()
        for dock in (False, True):
            if dock:
                self.key(pg.K_F2)
            self.paused_check(s, RUN, "Run")
            self.assertEqual((s.moving_tip, s.manual_reading), (0, "5.00 V"))
            self.assertEqual(s.path.read_bytes(), saved)
        self.use(board.point(s.pins["X1"]))
        self.assertEqual((s.moving_tip, s.manual_reading), (None, "0.00 V"))
        self.key(pg.K_RETURN)
        self.assertEqual(s.mode, "flow")
        self.key(pg.K_SPACE)
        self.assertEqual(s.mode, "play")

    def test_primary_key_glint_returns_after_landing_only_with_motion_enabled(self):
        s = self.inverter()
        for steady in (False, True):
            self.app.settings["reduced_motion"] = s.c.reduced_motion = steady
            self.key(pg.K_TAB)
            self.key(pg.K_ESCAPE, delay=.01)
            frames = set()
            for _ in range(9):
                frames.add(pg.image.tobytes(s.c.screen.subsurface(PRIMARY), "RGB"))
                self.frame(.025)
            if steady:
                self.assertEqual(len(frames), 1)
            else:
                self.assertGreater(len(frames), 3)

    def test_cancel_highlight_moves_or_stays_steady_and_expires_in_place(self):
        s = self.inverter()
        self.key(pg.K_TAB)
        box = MOVE_TIP[0].inflate(6, 6).move(0, 112)
        def frame_bytes():
            return pg.image.tobytes(s.c.screen.subsurface(box), "RGB")
        for steady in (False, True):
            self.app.settings["reduced_motion"] = s.c.reduced_motion = steady
            self.frame(2)
            idle = frame_bytes()
            self.key(pg.K_m, delay=.01)
            samples = {frame_bytes()}
            for _ in range(6):
                self.frame(.036)
                samples.add(frame_bytes())
            self.assertNotIn(idle, samples)
            self.assertEqual(len(samples) == 1, steady)
            self.frame(2)
            self.assertEqual(frame_bytes(), idle)
            self.assertEqual((s.manual_reading, s.moving_tip), ("5.00 V", 0))
