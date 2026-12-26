"""Keep the new controls visible across Cargo Count's primer and adder turn."""

from battery_quest.island import island_board, lesson_zoom
from battery_quest.island.island_binary import CARGO_COUNT, TWOS_BIT
from battery_quest.island.island_signals import practice_button
from tests.island.test_board_workspace import BoardWindowFixture, pg


class CargoPrimerHandoff(BoardWindowFixture):
    def frame(self, delay=.42):
        self.app.advance(delay)
        self.app.present(delay)

    def click_now(self, pos):
        self.move(pos)
        self.press(pos)
        self.release(pos)

    def pixels(self, rect):
        return pg.image.tobytes(self.g.c.screen.subsurface(rect), "RGB")

    def check_tint(self, steady):
        turn = self.app.transition
        if steady:
            self.assertIsNone(turn.outgoing)
        else:
            self.assertIsNotNone(turn.area)
            self.assertEqual(turn.outgoing.get_alpha(), 64)

    def reach_adder(self):
        for key in (pg.K_RETURN,) * 4 + (pg.K_LEFT, pg.K_RETURN, pg.K_RETURN):
            self.key(key)
        demo = self.g.example
        self.assertTrue(demo.counting.complete)
        return demo

    def test_first_primer_and_adder_frames_show_their_own_controls(self):
        for steady in (False, True):
            for zoom in (False, True):
                with self.subTest(steady=steady, zoom=zoom):
                    g = self.g
                    self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                    g.begin(CARGO_COUNT)
                    g.teach()
                    self.frame()
                    demo = g.example
                    board = g.snapshot(), g.bits.copy(), g.best.copy(), g.rating
                    if zoom:
                        self.key(pg.K_z)
                    self.click_now(demo.controls.next.center)
                    self.frame(.012)
                    if not steady:
                        self.assertNotEqual(self.app.transition.outgoing.get_alpha(), 64)
                    for _ in range(2):
                        self.key(pg.K_RETURN)
                    twos = lesson_zoom.point(demo, TWOS_BIT.center)
                    card = pg.Rect(0, 0, 96, 24)
                    card.center = lesson_zoom.point(demo, (TWOS_BIT.centerx, TWOS_BIT.y + 123))
                    sample = self.pixels(card)
                    self.click_now(demo.controls.next.center)
                    self.click_now(twos)
                    self.assertEqual(demo.counting.answer, 0)
                    self.frame(.012)
                    self.check_tint(steady)
                    self.assertTrue(self.pixels(card) != sample, "Expected the visible practice-card label")
                    self.click_now(twos)
                    self.assertEqual(demo.counting.answer, 2)

                    self.frame()
                    practice = self.pixels(card)
                    self.click_now(demo.controls.back.center)
                    self.frame(.012)
                    self.check_tint(steady)
                    self.assertTrue(self.pixels(card) != practice, "Expected the label for the fixed crate sample")
                    self.assertFalse(any(rect.collidepoint(twos) for rect, _ in g.c.targets))
                    self.key(pg.K_RETURN)
                    self.key(pg.K_LEFT)
                    self.key(pg.K_RETURN)
                    self.assertTrue(demo.counting.solved)

                    button = practice_button(demo.buttons, "B")
                    if zoom:
                        button = pg.Rect(lesson_zoom.point(demo, button.topleft), (button.w * 2, button.h * 2))
                    outgoing = self.pixels(button)
                    self.click_now(demo.controls.next.center)
                    self.click_now(button.center)
                    self.assertEqual(demo.bits["B"], 0)
                    self.frame(.012)
                    self.check_tint(steady)
                    self.assertTrue(self.pixels(button) != outgoing, "Expected the visible adder input")
                    self.assertIn(button, [rect for rect, _ in g.c.targets])
                    self.click_now(button.center)
                    self.assertEqual(demo.bits["B"], 1)

                    self.frame()
                    old_diagram = self.pixels(button)
                    self.click_now(demo.controls.back.center)
                    self.frame(.012)
                    self.check_tint(steady)
                    self.assertTrue(self.pixels(button) != old_diagram, "Expected the visible solved primer")
                    self.assertTrue(demo.counting_active and demo.counting.solved)
                    self.assertEqual(demo.counting.answer, 2)
                    self.assertFalse(any(rect.collidepoint(twos) for rect, _ in g.c.targets))
                    self.assertEqual((g.snapshot(), g.bits, g.best, g.rating), board)

    def test_adder_step_turn_shows_the_new_action_before_it_can_be_clicked(self):
        g = self.g
        g.begin(CARGO_COUNT)
        g.teach()
        self.frame()
        demo = self.reach_adder()
        self.key(pg.K_2)
        old = self.pixels(demo.controls.next)
        self.click_now(demo.controls.next.center)
        self.assertEqual(demo.step, 1)
        self.frame(.012)
        self.check_tint(False)
        self.assertTrue(self.pixels(demo.controls.next) != old, "Expected the next step's visible action")
        self.click_now(demo.controls.next.center)
        self.assertEqual(demo.step, 2)

    def test_lesson_departure_shows_the_circuit_on_its_first_clickable_frame(self):
        g = self.g
        for steady in (False, True):
            for skip in (False, True):
                with self.subTest(steady=steady, skip=skip):
                    self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                    self.begin(CARGO_COUNT)
                    g.teach()
                    self.frame()
                    demo = g.example
                    if not skip:
                        self.reach_adder()
                        for _ in range(demo.last_step):
                            self.key(pg.K_RETURN)
                    old = g.c.screen.copy()
                    leave = demo.controls.skip if skip else demo.controls.next
                    self.click_now(leave.center)
                    self.assertEqual((g.mode, g.drawn_mode), ("play", "lesson"))
                    self.frame(.013)
                    self.assertEqual(g.drawn_mode, "play")
                    turn = self.app.transition
                    self.assertIsNone(turn.area)
                    if steady:
                        self.assertIsNone(turn.outgoing)
                    else:
                        self.assertEqual(turn.outgoing.get_alpha(), 64)

                    contact = g.pins["+"]
                    point = self.ui.project(g.view.screen(island_board.point(contact)))
                    self.assertIsNotNone(point)
                    target = pg.Rect(0, 0, 32, 24)
                    target.center = point
                    self.assertTrue(self.pixels(target) != pg.image.tobytes(old.subsurface(target), "RGB"))
                    self.click_now(point)
                    self.assertEqual(g.start, contact)
