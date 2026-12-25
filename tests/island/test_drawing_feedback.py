"""Drive the illustrated examples with the same events as the workbench."""

from battery_quest.island import island_lab_view as lab
from battery_quest.island import island_problem as problem
from battery_quest.island.island_art import SWITCH_KEY
from tests.island.test_board_workspace import BoardWindowFixture, pg


class DrawingFeedbackChecks(BoardWindowFixture):
    def board_state(self):
        g = self.g
        return (g.snapshot(), g.bits.copy(), g.stage, g.hints, g.measured,
                g.probe_index, g.start, g.moving, g.tips, len(g.past))

    def drawing(self, number):
        g = self.g
        g.begin(number)
        if number in problem.START:
            g.problem()
        elif number == 3:
            g.open_reference()
        else:
            g.teach()
        self.frame(.55)
        self.assertTrue(g.c.board_buttons)
        return self.board_state()

    def pixels(self, area):
        return pg.image.tobytes(self.g.c.screen.subsurface(area), "RGB")

    def sequence(self, key, area):
        self.player.meter_key(key)
        frames = set()
        for _ in range(15):
            self.frame(1 / 30)
            frames.add(self.pixels(area))
        return len(frames)

    def test_call_flags_and_stage_have_reversible_examples(self):
        for number, index in ((27, 2), (34, 1), (39, 1)):
            with self.subTest(number=number):
                initial = self.drawing(number)
                demo = self.g.preview
                before = demo.bits.copy()
                self.assertEqual(demo.outputs["L"], "0")
                self.click(problem.BUTTONS[index].center, delay=.012)
                self.assertEqual(demo.outputs["L"], "1")
                self.key(pg.K_r, delay=.013)
                self.assertEqual(demo.bits, before)
                self.key(pg.K_1 + index)
                self.assertEqual(demo.outputs["L"], "1")
                self.click(problem.RESET.center)
                self.assertEqual(demo.bits, before)
                self.key(pg.K_KP_ENTER)
                self.assertEqual(self.g.mode, "play")
                self.assertEqual(self.board_state(), initial)

    def test_paused_tick_acknowledged_and_reset_restores_memory(self):
        initial = self.drawing(20)
        demo = self.g.preview
        self.key(pg.K_2)
        self.assertGreater(self.sequence(pg.K_t, problem.BUTTONS[2]), 2)
        self.assertEqual((demo.ticks, demo.held, demo.rising), (1, True, ()))
        self.key(pg.K_t, repeat=True)
        self.key(pg.K_t, mod=pg.KMOD_CTRL)
        self.assertEqual(demo.ticks, 1)
        self.key(pg.K_2)
        for pair, rising in (("01", ("L0",)), ("10", ("L1",)), ("11", ("L0",)), ("00", ())):
            self.key(pg.K_t, delay=.012)
            self.assertEqual(demo.outputs["L1"] + demo.outputs["L0"], pair)
            self.assertFalse(demo.held)
            self.assertEqual(demo.rising, rising)
        self.key(pg.K_r)
        self.assertEqual((demo.ticks, demo.held, demo.rising), (0, False, ()))
        self.assertEqual(self.board_state(), initial)

    def test_flag_moves_even_if_watcher_is_off(self):
        self.drawing(34)
        self.key(pg.K_3)
        self.assertGreater(self.sequence(pg.K_2, (753, 203, 324, 110)), 3)
        self.assertEqual(self.g.preview.outputs["L"], "0")

    def test_switch_and_lamp_respond_to_key_and_lever(self):
        initial = self.drawing(3)
        lamp = (693, 153, 96, 66)
        lit = self.pixels(lamp)
        self.assertGreater(self.sequence(pg.K_1, (405, 375, 57, 37)), 3)
        self.assertTrue(self.g.schematic_open)
        self.assertNotEqual(self.pixels(lamp), lit)
        self.click((436, 408))
        self.assertFalse(self.g.schematic_open)
        self.key(pg.K_SPACE, repeat=True)
        self.assertFalse(self.g.schematic_open)
        self.click(SWITCH_KEY.center)
        self.assertTrue(self.g.schematic_open)
        self.key(pg.K_RETURN)
        self.assertEqual(self.g.mode, "play")
        self.assertEqual(self.board_state(), initial)

    def test_branch_gaps_can_be_rejoined_before_returning(self):
        self.begin(6, True)
        initial = self.board_state()
        self.key(pg.K_b)
        self.assertEqual(self.g.mode, "paths")
        demo = self.g.preview
        self.key(pg.K_r)
        self.assertFalse(demo.opened)
        for index, part in enumerate(demo.resistors):
            self.key(pg.K_1 + index, delay=.02)
            self.assertIn(part, demo.opened)
        self.assertFalse(any(demo.current.conducting(demo.opened)))
        self.key(pg.K_r)
        self.assertTrue(all(demo.current.conducting(demo.opened)))
        self.key(pg.K_RETURN)
        self.assertEqual(self.g.mode, "play")
        self.assertEqual(self.board_state(), initial)

    def test_tide_probe_positions_and_rapid_bypass(self):
        initial = self.drawing(22)
        g = self.g
        self.click((515, 403))
        self.assertEqual(g.lesson_probe.black, "+")
        for _ in range(2):
            self.player.meter_key(pg.K_t)
            self.player.meter_key(pg.K_v)
        self.frame(.02)
        self.assertFalse(g.tide_bypass)
        self.assertEqual(g.lesson_probe.black, "+")
        self.click((1091, 403))
        self.assertEqual(g.lesson_probe, g.probes[0])
        self.key(pg.K_t)
        self.assertTrue(g.tide_bypass)
        self.assertEqual(self.board_state(), initial)

    def test_peak_and_trough_on_both_traces_share_the_hold(self):
        initial = self.drawing(23)
        g = self.g
        for pos, index in (((568, 463), 1), ((658, 527), 2), ((979, 458), 1), ((1069, 479), 2)):
            self.click(pos, delay=.02)
            self.assertEqual(g.lesson_probe, g.probes[index])
        self.key(pg.K_v)
        self.key(pg.K_1)
        self.click((979, 458))
        self.assertEqual(g.lesson_probe, g.probes[0])
        self.key(pg.K_UP)
        self.assertEqual(g.lesson_probe, g.probes[1])
        self.key(pg.K_DOWN)
        self.assertEqual(g.lesson_probe, g.probes[2])
        self.assertEqual(self.board_state(), initial)

    def test_bridge_cycles_link_without_breaking_the_player_board(self):
        initial = self.drawing(24)
        demo = self.g.bridge_example
        self.key(pg.K_t)
        for index, current in ((1, .35), (2, 0), (0, .33)):
            self.click(lab.BRIDGE_CENTER.center, delay=.016)
            self.assertEqual(demo.link, index)
            self.assertEqual(round(demo.readings()[-1], 2), current)
        self.key(pg.K_3)
        self.assertEqual(demo.link, 2)
        self.assertEqual(self.board_state(), initial)

    def test_echo_amplifier_is_clickable_and_has_a_key(self):
        initial = self.drawing(25)
        self.click(lab.AMPLIFIER.center)
        self.assertTrue(self.g.gain_demo)
        self.assertGreater(self.sequence(pg.K_g, lab.GAIN), 2)
        self.assertFalse(self.g.gain_demo)
        self.assertEqual(self.board_state(), initial)

    def test_repair_shortcut_is_deliberate_and_undoable(self):
        for n in range(21, 26):
            with self.subTest(n=n):
                initial = self.drawing(n)
                for key in (pg.K_r, pg.K_RETURN):
                    self.key(key, repeat=True)
                    self.key(key, mod=pg.KMOD_CTRL)
                self.assertEqual(self.g.mode, "lab")
                self.assertEqual(self.board_state(), initial)
                self.key(pg.K_r)
                self.assertTrue(self.g.repair)
                self.assertEqual(self.g.mode, "play")
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual(self.board_state(), initial)

    def test_a_held_wire_survives_the_lab_and_motion_toggle(self):
        self.g.begin(22)
        self.frame()
        self.key(pg.K_w)
        self.key(pg.K_RETURN)
        self.assertIsNotNone(self.g.start)
        self.key(pg.K_TAB)
        initial = self.board_state()
        cursor = self.ui.contacts.target
        self.g.teach()
        self.frame()
        self.assertFalse(self.g.can_repair)
        for k in (pg.K_r, pg.K_v, pg.K_F10, pg.K_t, pg.K_F10):
            self.key(k, delay=.012)
            self.assertEqual(self.g.mode, "lab")
        self.key(pg.K_RETURN)
        self.assertEqual(self.g.mode, "play")
        self.assertEqual(self.board_state(), initial)
        self.assertEqual(self.ui.contacts.target, cursor)

    def test_steady_drawings_update_without_extra_frames(self):
        self.g.c.reduced_motion = True
        for n, key in ((27, pg.K_3), (34, pg.K_2), (39, pg.K_2), (20, pg.K_t),
                       (21, pg.K_t), (22, pg.K_v), (23, pg.K_UP), (24, pg.K_3),
                       (25, pg.K_g), (3, pg.K_1)):
            with self.subTest(n=n):
                self.drawing(n)
                area = (740, 155, 356, 360) if n in problem.START else (457, 158, 698, 457)
                before = self.pixels(area)
                self.assertEqual(self.sequence(key, area), 1)
                self.assertNotEqual(self.pixels(area), before)
