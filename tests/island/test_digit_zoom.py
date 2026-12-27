"""Exercise the magnified draft in the real workshop, including the clock handoff."""

import unittest
from unittest.mock import patch

from battery_quest.island import digit_zoom as zoom, workshop, workshop_digit as digit
from tests.island import test_fpga_entry as entry

pg = entry.pg


class ZoomJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entry.FPGAEntry.setUpClass()
        cls.addClassCleanup(entry.FPGAEntry.doClassCleanups)

    def setUp(self):
        self.r = entry.FPGAEntry()
        self.addCleanup(self.r.doCleanups)
        self.r.setUp()
        self.key, self.click, self.frame = self.r.key, self.r.click, self.r.frame
        self.frame(.5)
        for key in (pg.K_f, pg.K_w, pg.K_3):
            self.key(key)
            self.frame(.5)
        self.yard = self.r.game.deck.workshop
        self.board = self.yard.board

    def chip(self):
        b, y = self.board, self.yard
        return (b.active, b.live, b.q, b.checks.copy(), b.done, y.badges.copy(),
                y.path.read_bytes() if y.path.exists() else None, self.r.map_state())

    def test_failed_row_shortcut_then_real_clock_verification(self):
        b, y = self.board, self.yard
        self.click(digit.ARROWS[0].center)
        self.key(pg.K_t)
        self.frame(.5)
        self.assertEqual((b.preview, b.q, b.zoom_row), (3, 1, 1))
        self.assertIn("Zoom 1", b.advice()[1][0])
        before = self.chip()
        self.click(zoom.ZOOM.center)
        self.key(pg.K_r)
        self.key(pg.K_t)
        self.key(pg.K_a)
        self.click(zoom.BARS[1].center)
        self.frame(.5)
        self.assertEqual(self.r.app.transition.scene, ("fpga", zoom.DigitZoom.scene))
        self.assertEqual((b.preview, tuple(b.draft)), (1, digit.START))
        self.click(zoom.BARS[0].center)
        self.key(pg.K_l)
        self.key(pg.K_t)
        self.key(pg.K_r)
        self.key(pg.K_RIGHT)
        self.click(zoom.BARS[5].center)  # Row 2 has not been drawn yet.
        self.assertEqual((b.preview, b.draft[2]), (2, digit.START[2]))
        self.frame()
        self.key(pg.K_KP1)
        self.click(zoom.ARROWS[1].center)
        self.key(pg.K_f)
        self.key(pg.K_RIGHT)
        self.key(pg.K_5)
        self.assertEqual(tuple(b.draft), digit.GOALS)
        self.assertEqual(self.chip(), before)
        self.click(zoom.DONE.center)
        self.key(pg.K_l)
        self.click(digit.TICK.center)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(y.replay)
        self.frame(.5)
        self.assertIs(y.board, b)
        self.assertEqual(self.chip(), before)

        # All drafts are right, but the chip still has the old bars.
        self.key(pg.K_t)
        self.assertEqual((b.preview, b.q, b.zoom_row, b.checks[2]), (0, 2, 2, False))
        self.assertRegex(b.advice()[1][0], r"\bLoad\b")
        self.key(pg.K_l)
        self.assertEqual((b.q, b.active, b.checks), (2, digit.GOALS, {}))
        for i in range(4):
            self.key(pg.K_t)
            self.assertEqual(b.done, i == 3)
        self.assertEqual(workshop.read_badges(y.path), {"fpga.digit-decoder"})

    @patch.object(pg.mouse, "get_pos", return_value=(0, 0))
    def test_hover_and_keyboard_compare_only_the_selected_row(self, mouse):
        b = self.board
        self.key(pg.K_v)
        self.frame(.5)
        before = self.chip()
        self.key(pg.K_b, repeat=True)
        self.key(pg.K_c, mod=pg.KMOD_CTRL)
        self.assertEqual(tuple(b.draft), digit.START)

        def compare(index, draft, stored):
            with patch.object(zoom, "center", wraps=zoom.center) as labels:
                self.frame(.4)
            painted = {call.args[2]: call.args[1] for call in labels.call_args_list}
            self.assertEqual(painted[640, 415], "Bar " + digit.SEGMENTS[index].upper())
            self.assertEqual((painted[576, 517], painted[704, 517]),
                             tuple("On" if value & (1 << index) else "Off" for value in (draft, stored)))
            self.assertEqual(self.chip(), before)

        for row in (3, 0, 2, 1):
            self.click(zoom.ROWS[row].center)
            self.frame()
            for index, rect in enumerate(zoom.BARS):
                mouse.return_value = rect.center
                compare(index, digit.START[row], digit.START[row])
            # A parked mouse over G must not steal focus from the keyboard.
            self.key(pg.K_e)
            compare(4, digit.START[row] ^ 16, digit.START[row])
            mouse.return_value = zoom.BARS[1].center
            compare(1, digit.START[row] ^ 16, digit.START[row])
        self.assertEqual(tuple(b.draft), tuple(value ^ 16 for value in digit.START))

    def test_zoom_preserves_an_unedited_clue_and_steady_guide(self):
        self.key(pg.K_h)
        self.key(pg.K_SPACE)
        self.frame(.5)
        y, c = self.yard, self.r.game.c
        before = self.chip(), y.clue, y.revealed, y.since, y.started
        self.key(pg.K_v)
        self.frame(.5)
        boxes = [box for box, _ in c.targets]
        for rect in (*zoom.ROWS, *zoom.ARROWS, *zoom.BARS, zoom.DONE, zoom.HELP, zoom.BACK):
            self.assertEqual(sum(rect.colliderect(box) for box in boxes), 1)
        self.assertFalse(any(box.colliderect(bar) for box in boxes for bar in zoom.STORED))
        for steady in (False, True):
            self.r.app.settings["reduced_motion"] = c.reduced_motion = steady
            self.key(pg.K_h)
            self.key(pg.K_SPACE)
            self.assertTrue(y.replay.revealed)

            def guide(elapsed):
                self.frame(elapsed)
                return pg.image.tobytes(c.screen.subsurface((78, 600, 134, 135)), "RGB")

            self.assertEqual(guide(.08) == guide(.36), steady)
        self.key(pg.K_KP_ENTER)
        self.frame(.5)
        self.assertIsNone(y.replay)
        self.assertEqual((self.chip(), y.clue, y.revealed, y.since, y.started), before)
