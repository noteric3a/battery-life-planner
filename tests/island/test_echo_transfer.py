"""Verify the Echo step guide against the practice circuit's actual Tick."""

from unittest.mock import patch

from battery_quest.island import island_signals, lesson_zoom
from tests.island.test_board_workspace import BoardWindowFixture, pg


class EchoTransfer(BoardWindowFixture):
    def lesson(self, steady=False):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
        self.begin(44)
        self.g.teach()
        self.frame()
        return self.g.example

    def labels(self):
        with patch.object(island_signals, "center", wraps=island_signals.center) as center:
            self.frame(0)
        return {call.args[2]: call.args[1] for call in center.call_args_list}

    def test_echo_shows_old_q0_and_saved_q1_instead_of_the_new_d1(self):
        d = self.lesson()
        g = self.g
        build = g.snapshot(), g.past[:], g.best.copy(), g.hints

        # B alone produces the same first stored value but is not the requested row.
        self.key(pg.K_KP2)
        self.key(pg.K_t)
        self.assertTrue(d.needs_retry)
        self.assertEqual((d.before_tick, d.stored), ("00", "01"))
        bad = self.labels()
        self.assertEqual((bad[(811, 539)], bad[(1065, 539)]), (0, 0))
        self.assertEqual(bad[(938, 563)], "D1 now = 1 for the next Tick.")

        self.key(pg.K_r)
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.assertTrue(d.step_matched)
        self.key(pg.K_RETURN)
        self.key(pg.K_KP2)
        ready = self.labels()
        self.assertEqual((ready[(811, 516)], ready[(1065, 516)]), ("Q0 now", "Q1 holds"))
        self.assertEqual((ready[(811, 539)], ready[(1065, 539)]), (1, 0))

        self.key(pg.K_z)
        tick = island_signals.practice_button(d.buttons, "Tick")
        self.click(lesson_zoom.point(d, tick.center))
        self.assertTrue(d.step_matched)
        self.assertEqual((d.before_tick, d.stored, d.result["D1"]), ("01", "10", 0))
        saved = self.labels()
        self.assertEqual((saved[(811, 516)], saved[(1065, 516)]), ("Q0 before", "Q1 saved"))
        self.assertEqual((saved[(811, 539)], saved[(1065, 539)]), (1, 1))
        self.assertEqual(saved[(938, 563)], "D1 now = 0 for the next Tick.")

        self.key(pg.K_RETURN)
        self.assertEqual((d.stored, self.labels()[(1065, 539)]), ("10", 1))
        self.key(pg.K_t)
        self.assertTrue(d.step_matched)
        self.assertEqual((d.before_tick, d.stored), ("10", "00"))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.past, g.best, g.hints), build)

    def test_echo_capture_motion_moves_only_outside_reduced_motion(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                d = self.lesson(steady)
                self.key(pg.K_1)
                self.key(pg.K_t)
                self.key(pg.K_RETURN)
                self.key(pg.K_2)
                self.key(pg.K_t, delay=.02)
                self.assertEqual(d.stored, "10")

                def panel():
                    return pg.image.tobytes(self.g.c.screen.subsurface((746, 500, 384, 73)), "RGB")

                first = panel()
                self.frame(.25)
                self.assertEqual(first == panel(), steady)
                self.frame(.80)
                settled = panel()
                self.frame(.30)
                self.assertEqual(panel(), settled)
