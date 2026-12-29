"""Picking one of several near-identical saved circuits must be reversible."""

from battery_quest.sandbox.sandbox import EXAMPLES
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class RecentControlChecks(BoardWindowFixture):
    def test_example_choice_waits_for_the_visible_picker_even_when_reopened(self):
        self.g.open_logic_board()
        s = self.g.sandbox
        self.frame()
        self.key(pg.K_b)
        self.player.meter_key(pg.K_RETURN)
        self.player.meter_key(pg.K_KP_ENTER)
        self.assertEqual((s.mode, s.drawn_mode, s.empty), ("examples", "recent", True))

        self.frame(0)
        self.key(pg.K_DOWN)
        self.key(pg.K_RETURN)
        self.assertTrue(s.build_title().startswith("Two-button AND"))
        before = s.snapshot(), len(s.past), s.path.read_bytes()
        self.key(pg.K_e)
        self.key(pg.K_DOWN)
        for key in (pg.K_ESCAPE, pg.K_e, pg.K_KP_ENTER):
            self.player.meter_key(key)
        self.assertEqual((s.mode, s.drawn_mode, s.example_index), ("examples", "examples", 0))
        self.assertEqual((s.snapshot(), len(s.past), s.path.read_bytes()), before)

        self.frame(0)
        self.key(pg.K_KP_ENTER)
        self.assertTrue(s.build_title().startswith("Lamp and switch"))
        self.assertEqual(len(s.past), before[1] + 1)

    def test_opening_recent_waits_to_save_or_load_until_its_cards_are_drawn(self):
        self.g.open_logic_board()
        s = self.g.sandbox
        self.frame()
        self.key(pg.K_n)
        not_build = s.snapshot(), tuple(s.tips)
        self.player.meter_key(pg.K_b)
        self.player.meter_key(pg.K_s)
        self.assertFalse(s.recent_path.exists())
        self.frame(0)
        self.key(pg.K_s)
        self.assertTrue(s.recent_path.exists())

        self.key(pg.K_ESCAPE)
        self.key(pg.K_e)
        self.key(pg.K_RETURN)
        before = s.snapshot(), len(s.past), s.path.read_bytes(), s.recent_path.read_bytes()
        self.player.meter_key(pg.K_b)
        self.player.meter_key(pg.K_KP_ENTER)
        self.assertEqual((s.mode, s.drawn_mode), ("recent", "play"))
        self.assertEqual((s.snapshot(), len(s.past), s.path.read_bytes(), s.recent_path.read_bytes()), before)

        self.frame(0)
        self.key(pg.K_KP_ENTER)
        self.assertEqual((s.snapshot(), tuple(s.tips)), not_build)

    def test_truth_navigation_sets_first_focus_without_applying_an_unseen_row(self):
        self.g.open_logic_board()
        s = self.g.sandbox
        self.frame()
        self.key(pg.K_n)
        before = s.snapshot(), len(s.past), s.path.read_bytes()
        for key in (pg.K_t, pg.K_DOWN, pg.K_KP_ENTER):
            self.player.meter_key(key)
        self.assertEqual((s.mode, s.drawn_mode), ("truth", "play"))
        expected = s.samples[s.truth_index].inputs
        self.assertNotEqual(expected, s.live_inputs)
        self.assertEqual((s.snapshot(), len(s.past), s.path.read_bytes()), before)

        self.frame(0)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(s.mode, "play")
        self.assertEqual("".join(map(str, s.bits.values())), expected)
        self.assertEqual((s.wires, len(s.past)), (before[0]["wires"], before[1] + 1))

    def test_recent_restores_a_parked_pair_in_wiring_after_using_another_example(self):
        self.g.open_logic_board()
        s = self.g.sandbox
        self.frame()
        self.key(pg.K_n)
        self.key(pg.K_s)
        original, pair, reading = s.snapshot(), tuple(s.tips), s.manual_reading
        self.key(pg.K_m)
        self.assertEqual((s.tips, s.last_pair), (None, pair))
        self.key(pg.K_e)
        self.key(pg.K_RETURN)
        self.assertEqual((s.tips, s.last_pair), (None, ()))

        self.key(pg.K_b)
        self.key(pg.K_RETURN)
        self.assertEqual((s.snapshot(), s.tips, s.last_pair), (original, None, pair))
        self.assertTrue(s.can_retest)
        s.history()
        self.assertEqual((s.tips, s.last_pair), (None, ()))
        s.history(redo=True)
        self.assertEqual((s.snapshot(), s.tips, s.last_pair), (original, None, pair))
        self.key(pg.K_v)
        self.assertEqual((tuple(s.tips), s.manual_reading), (pair, reading))

    def copies(self):
        self.g.open_logic_board()
        s = self.g.sandbox
        self.frame()
        for i, name in enumerate(("green", "blue", "red", "button", "button", "button", "button", "switch")):
            s.add_part(name)
            s.relocate((0, 4 + 5 * (i % 4), 3 if i < 4 else 6))
            self.assertIsNone(s.pending)
        self.frame()
        self.key(pg.K_m)
        for pin in ("+", "-"):
            self.use(board.point(s.pins[pin]))
        for key in (pg.K_1, pg.K_2, pg.K_3, pg.K_4, pg.K_1, pg.K_4):
            self.key(key)
            self.key(pg.K_b)
            self.key(pg.K_s)
            self.key(pg.K_ESCAPE)
        self.key(pg.K_b)
        self.assertEqual(len(s.copies), 6)
        return s

    def test_all_six_saved_button_rows_differ_before_opening(self):
        s = self.copies()
        before = (s.snapshot(), tuple(s.tips), len(s.past), s.path.read_bytes(), s.recent_path.read_bytes())
        controls = set()
        for page in (0, 1):
            if page:
                self.key(pg.K_RIGHT)
            for row in range(3):
                index = page * 3 + row
                top = 218 + 134 * row
                self.click((350, top + 40))
                self.assertEqual((s.mode, s.recent_index), ("recent", index))
                self.assertEqual((s.snapshot(), tuple(s.tips), len(s.past), s.path.read_bytes(),
                                  s.recent_path.read_bytes()), before)
                strip = s.c.screen.subsurface((469, top + 27, 352, 22))
                controls.add(pg.image.tobytes(strip, "RGB"))
        self.assertEqual(len(controls), 6)
        copy = s.copies[5]
        self.key(pg.K_RETURN)
        self.assertEqual((s.mode, s.snapshot(), tuple(s.tips)), ("play", copy.state, copy.probes))
        self.assertEqual(s.manual_reading, "5.00 V")
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((s.snapshot(), tuple(s.tips)), before[:2])

    def test_click_and_enter_in_one_frame_use_the_selected_thumbnail(self):
        s = self.copies()
        for steady in (False, True):
            s.c.reduced_motion = self.app.settings["reduced_motion"] = steady
            self.key(pg.K_HOME)
            self.click((310, 412), delay=.005)
            samples = set()
            for delay in (.01, .04, .04, .08, .1):
                self.frame(delay)
                corner = s.c.screen.subsurface((234, 353, 220, 119))
                samples.add(pg.image.tobytes(corner, "RGB"))
            self.assertEqual(len(samples) == 1, steady)
        expected = s.copies[2]
        self.press((611, 520))
        self.release((611, 520))
        self.key(pg.K_RETURN)
        self.assertEqual(s.snapshot(), expected.state)
        self.assertEqual(tuple(s.tips), expected.probes)

    def test_selection_on_the_previous_page_cannot_open_or_highlight_a_stale_copy(self):
        s = self.copies()
        old_click = next(action for rect, action in s.c.targets if rect.collidepoint(340, 534))
        self.player.meter_key(pg.K_PAGEDOWN)
        old_click()
        self.assertEqual((s.recent_page, s.recent_index), (1, 3))
        self.frame()
        self.key(pg.K_ESCAPE)
        self.assertEqual(s.mode, "play")
