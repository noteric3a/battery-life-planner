"""Keep queued lesson input away from an unpainted campaign board."""

from unittest.mock import patch

from battery_quest.island import lesson_zoom
from battery_quest.island.island_binary import CARGO_COUNT
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class LessonDeparture(BoardWindowFixture):
    def state(self):
        g = self.g
        return (g.snapshot(), g.bits.copy(), g.stage, g.past[:], g.future[:], g.hints,
                g.start, g.view.crop.copy(), g.view.zoom, g.drafts.path.read_bytes())

    def raw_click(self, point):
        self.press(point)
        self.release(point)

    def test_skip_then_escape_undo_or_zoom_waits_for_the_board(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                g = self.g
                self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                self.begin(CARGO_COUNT, wired=True)
                g.teach()
                self.frame()
                before = self.state()
                self.raw_click(g.example.controls.skip.center)
                self.assertEqual((g.mode, g.drawn_mode), ("play", "lesson"))
                self.player.meter_key(pg.K_ESCAPE)
                self.assertEqual(g.mode, "play")
                self.player.meter_key(pg.K_z, mod=pg.KMOD_CTRL)
                self.move(board.BOARD.center)
                self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=1, precise_y=1))
                self.raw_click(board.point(g.pins["+"]))
                self.assertEqual(self.state(), before)

                with patch.object(g.view, "event", wraps=g.view.event) as view:
                    release = pg.event.Event(pg.KEYUP, key=pg.K_SPACE, mod=0)
                    self.app.event(release)
                view.assert_called_once_with(release, False)
                self.frame(.01)
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual(len(g.wires), len(before[0][0]) - 1)
                self.key(pg.K_y, mod=pg.KMOD_CTRL)
                self.assertEqual(g.snapshot(), before[0])
                self.use(board.point(g.pins["+"]))
                self.assertEqual(g.start, g.pins["+"])
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.mode, g.start), ("play", None))
                self.key(pg.K_ESCAPE)
                self.assertEqual(g.mode, "map")

    def test_final_lesson_button_and_key_require_a_visible_board_before_check(self):
        for pointer in (False, True):
            with self.subTest(pointer=pointer):
                g = self.g
                self.begin(8, wired=True)
                g.teach()
                self.frame()
                demo = g.example
                self.key(pg.K_z)
                self.assertIs(demo.controls, lesson_zoom.LARGE)
                # The sheet's own Escape returns to precisely the same lesson.
                self.key(pg.K_d)
                self.assertEqual(g.mode, "sheet")
                self.player.meter_key(pg.K_ESCAPE)
                self.player.meter_key(pg.K_RETURN)
                self.assertEqual((g.mode, demo.step), ("lesson", 0))
                self.frame()
                for _ in range(demo.last_step):
                    self.key(pg.K_RETURN)
                self.assertEqual(demo.step, demo.last_step)
                before = self.state()
                if pointer:
                    self.raw_click(demo.controls.next.center)
                else:
                    self.player.meter_key(pg.K_RETURN)
                self.assertEqual((g.mode, g.drawn_mode), ("play", "lesson"))
                with patch.object(g, "check", wraps=g.check) as check:
                    for k in (pg.K_ESCAPE, pg.K_RETURN, pg.K_KP_ENTER, pg.K_F1, pg.K_h, pg.K_1):
                        self.player.meter_key(k)
                    check.assert_not_called()
                    self.assertEqual(g.mode, "play")
                    self.assertIsNone(g.hint_visit)
                    self.assertEqual(self.state(), before)
                    self.frame(.01)
                    self.player.meter_key(pg.K_KP_ENTER)
                    check.assert_called_once_with()
                self.assertIsNotNone(g.flow)
