"""Check the guide's example wiring, reading room and controls on real boards."""

from unittest.mock import patch

from battery_quest.common.console import font
from battery_quest.common.wiring import TOP_PLUS, hole
from battery_quest.island import island_hint as hints, supply_note
from battery_quest.island.island_editor import MOVE_TIP
from tests.island.test_board_workspace import ALL_LEVELS, BoardWindowFixture, board, pg, ui


class ReadingHelp(BoardWindowFixture):
    def test_each_example_matches_the_lesson_and_each_line_fits_at_both_sizes(self):
        c = self.g.c
        v = hints.HintVisit(c, hints.elephant.NAME, "Hint 2", (), board_help=True, paid=True)
        for n, level in enumerate(ALL_LEVELS[1:], 1):
            for index, hint in enumerate(level.hints, 1):
                v.lines = hint.splitlines()
                v.supplies = supply_note.supply_rows(level) if index == 2 else ()
                for v.page, line in enumerate(v.lines):
                    for v.wide in (True, False):
                        with self.subTest(level=n, hint=index, page=v.page, wide=v.wide):
                            box = v.explain_text
                            if v.supplies and v.page == 0:
                                self.assertIn("red", line)
                                self.assertIn("blue", line)
                                expected = [pair for part in level.modules for pair in part.supply]
                                shown = [(label.split()[0].replace("−", "-"), sign)
                                         for sign, row in zip("+-", v.supplies, strict=True)
                                         for label in row if label]
                                self.assertCountEqual(shown, expected)
                                size, offset, pads = supply_note.layout(v.supplies, box.w)
                                self.assertGreaterEqual(size, 24)
                                end = offset + 110
                                for (x, w), pair in zip(pads, zip(*v.supplies, strict=True), strict=True):
                                    self.assertGreaterEqual(x - end, 17)
                                    self.assertTrue(all(font(size).size(s)[0] <= w - 12 for s in pair))
                                    end = x + w
                                self.assertLessEqual(end, box.w)
                                continue
                            with patch.object(c, "text") as text:
                                v.page_text(box, 32)
                            rows = [call.args for call in text.call_args_list]
                            self.assertEqual(" ".join(a[0] for a in rows).split(), line.split())
                            self.assertLessEqual(len(rows), 2)
                            for words, x, y, size, ink in rows:
                                self.assertGreaterEqual(size, 24)
                                self.assertTrue(box.contains(pg.Rect((x, y), font(size).size(words))))

    def test_first_clue_stays_a_clue_then_one_page_per_visible_press(self):
        self.begin(20)
        g = self.g
        self.key(pg.K_F4)
        self.use(ui.HELP_BUTTON.center, delay=.8)
        self.assertFalse(g.hint_visit.supplies)
        self.key(pg.K_ESCAPE, delay=.75)
        self.key(pg.K_F4)
        self.use(ui.HELP_BUTTON.center, delay=.8)
        v = g.hint_visit
        self.assertEqual(v.supplies, supply_note.supply_rows(ALL_LEVELS[20]))
        self.assertTrue(v.supplies)
        saved = g.drafts.path.read_bytes()
        for key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_RIGHT):
            self.player.meter_key(key)
        self.frame(.05)
        self.assertEqual(v.page, 1)
        self.click(v.controls[2].center, delay=.25)
        self.assertEqual(v.page, 1)
        for _ in range(3):
            self.press(v.controls[2].center)
            self.release(v.controls[2].center)
        self.frame(.25)
        self.assertEqual(v.page, 2)
        self.key(pg.K_LEFT)
        self.key(pg.K_LEFT)
        self.assertEqual((v.page, v.current_line, g.hints), (0, g.level.hints[1].splitlines()[0], 2))
        self.assertEqual(g.drafts.path.read_bytes(), saved)

    def test_hidden_paid_button_waits_for_the_board_to_be_drawn_again(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
                self.begin(14 if steady else 20)
                self.key(pg.K_F2, delay=.8)
                self.use(ui.HELP_BUTTON.center, delay=.85)
                v = self.g.hint_visit
                self.assertFalse(v.wide)
                self.assertEqual(v.paused, steady)
                self.player.meter_key(pg.K_ESCAPE)
                for x in (984, 1210):
                    self.press((x, 483))
                    self.release((x, 483))
                self.frame()
                self.assertIsNone(self.g.hint_visit)
                self.assertEqual(self.g.hints, 1)
                self.use(ui.HELP_BUTTON.center, delay=.85)
                self.assertEqual(self.g.hints, 2)
                self.key(pg.K_ESCAPE, delay=.8)
                self.key(pg.K_F2)

    def test_reading_help_handles_a_wire_then_a_lifted_probe_without_losing_either(self):
        self.begin(23, True)
        g = self.g
        start = hole(0, 20, TOP_PLUS)
        self.use(board.point(start))
        self.assertEqual(g.start, start)
        self.key(pg.K_F4)
        self.use(ui.HELP_BUTTON.center, delay=.85)
        self.assertIn("Finish the wire", g.hint_visit.current_line)
        self.key(pg.K_ESCAPE, delay=.8)
        self.assertEqual(g.start, start)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_m)
        self.use(board.point(g.pins["M"]))
        self.use(board.point(g.pins["-"]))
        self.use(MOVE_TIP[1].center)
        self.assertEqual(g.moving_tip, 1)
        before = g.snapshot(), g.tips[:], g.drafts.path.read_bytes()
        self.key(pg.K_F4)
        self.use(ui.HELP_BUTTON.center, delay=.85)
        line = g.hint_visit.current_line
        self.assertLess(line.index("Cancel move"), line.index("Return to lab meter"))
        self.key(pg.K_ESCAPE, delay=.8)
        self.assertEqual(g.moving_tip, 1)
        self.assertEqual(before, (g.snapshot(), g.tips, g.drafts.path.read_bytes()))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_m)
        self.key(pg.K_UP)
        self.assertEqual((g.measured, g.hints), (1, 0))

    def test_guide_reacts_to_a_real_short_and_stops_speaking_on_pause(self):
        self.begin(1)
        for pin in ("+", "-"):
            self.use(board.point(self.g.pins[pin]))
        self.assertTrue(self.g.circuit.short)
        self.key(pg.K_F4)
        with patch.object(hints, "shark_pose", wraps=hints.shark_pose) as draw:
            self.use(ui.HELP_BUTTON.center, delay=1.05)
            self.assertEqual(draw.call_args.kwargs["mood"], "alert")
            self.assertIn(draw.call_args.kwargs["voice"], (1, 2))
            self.key(pg.K_p)
            self.assertEqual(draw.call_args.kwargs["voice"], 0)
            read = self.g.hint_visit.read
            self.frame(.3)
            self.assertEqual(self.g.hint_visit.read, read)
            self.assertTrue(self.g.circuit.short)

    def test_reduced_motion_keeps_both_the_examples_and_the_guide_still(self):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = True
        self.begin(14)
        for _ in range(2):
            self.key(pg.K_F4)
            self.use(ui.HELP_BUTTON.center)
            if self.g.hints == 1:
                self.key(pg.K_ESCAPE)
        v = self.g.hint_visit
        self.assertIn("N−  Enable (EN)", v.supplies[1])
        self.assertEqual(v.guide, hints.elephant.NAME)
        region = pg.Rect(0, v.floor_top, v.explain_text.right, 784 - v.floor_top)

        def pixels():
            return pg.image.tobytes(self.g.c.screen.subsurface(region), "RGB")

        frame = pixels()
        for dt in (.2, .25, 14):
            self.frame(dt)
            self.assertEqual((v.page, v.read), (0, 0))
            self.assertTrue(frame == pixels())
