"""Picking one of several near-identical saved circuits must be reversible."""

from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class RecentControlChecks(BoardWindowFixture):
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
