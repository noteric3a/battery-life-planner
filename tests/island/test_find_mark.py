"""Read a checked contact again after zooming away without touching the circuit."""

from battery_quest.common.wiring import LOWER_MINUS, LOWER_PLUS, hole
from battery_quest.island import board_pages
from battery_quest.island.island_hint import EXPLAIN
from battery_quest.island.island_troubleshooting import checked_contact, explain_label, marked_contact
from tests.island.test_board_workspace import BoardWindowFixture, BUILDS, board, build, pg


class FindMark(BoardWindowFixture):
    def state(self):
        g = self.g
        return (g.snapshot(), g.stage, g.page, g.bits.copy(), g.hints, g.rating, g.start, g.view.zoom,
                g.marked_wire, g.indication, g.past[:], g.future[:], g.drafts.path.read_bytes())

    def zoom_away(self, target):
        self.assertEqual(checked_contact(self.g), target)
        frame = self.ui.board_frame().inflate(-40, -40)
        pos = self.ui.project(self.g.view.screen(board.point(target)))
        corner = max((frame.bottomleft, frame.topright), key=lambda p: pg.Vector2(p).distance_squared_to(pos))
        self.move(corner)
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=4))
        self.frame()
        self.assertIsNone(checked_contact(self.g))
        self.assertEqual(marked_contact(self.g), target)

    def open_pin(self):
        self.begin(40)
        g = self.g
        target = g.pins["D0"]
        for wire in build(g.pins, BUILDS[40]):
            if target not in wire:
                for h in wire:
                    self.use(board.point(h))
        self.key(pg.K_RETURN, .8)
        if g.mode == "flow":
            self.key(pg.K_SPACE)
        self.zoom_away(target)
        self.assertEqual(explain_label(g), "Find D0")
        return target

    def test_aim_follows_the_mark_without_connecting_or_freezing_the_previous_frame(self):
        target = self.open_pin()
        g = self.g
        old = hole(0, 2, 8)
        self.move(self.ui.project(g.view.screen(board.point(old))))
        self.key(pg.K_w)
        self.assertEqual(self.ui.contacts.target, old)
        before = self.state()
        self.key(pg.K_h, repeat=True)
        self.key(pg.K_h, mod=pg.KMOD_CTRL)
        self.assertIsNone(checked_contact(g))
        for key in (pg.K_h, pg.K_h, pg.K_RETURN):
            self.player.meter_key(key)
        self.frame(.6)
        self.assertIsNone(g.hint_visit)
        self.assertEqual((checked_contact(g), self.ui.contacts.target, explain_label(g)), (target, target, "Explain"))
        self.assertEqual(self.state(), before)
        self.key(pg.K_h, .8)
        visit = g.hint_visit
        self.assertEqual((visit.target, visit.paid, visit.illustration.d), (target, False, "D0"))
        self.assertTrue(visit.focus[1].bounds.collidepoint(visit.focus[0]))
        self.key(pg.K_ESCAPE, .8)
        self.assertEqual((self.ui.contacts.target, self.state()), (target, before))

    def test_tasks_accept_finds_first_and_waits_for_the_new_button(self):
        g = self.g
        g.c.reduced_motion = True
        target = self.open_pin()
        self.key(pg.K_F2)
        self.key(pg.K_F4)
        self.assertTrue(self.ui.task_visible(EXPLAIN))
        before = self.state()
        for _ in range(6):
            if self.ui.menu_keys.focus == EXPLAIN:
                break
            self.key(pg.K_TAB)
        self.assertEqual(self.ui.menu_keys.focus, EXPLAIN)
        self.player.meter_key(pg.K_RETURN)
        self.player.meter_key(pg.K_KP_ENTER)
        self.frame()
        self.assertIsNone(self.ui.drawer)
        self.assertIsNone(g.hint_visit)
        self.assertIsNone(g.motion.destination)
        self.assertEqual(checked_contact(g), target)
        self.assertEqual(self.state(), before)
        self.use(EXPLAIN.center, delay=.8)
        self.assertFalse(g.hint_visit.paid)
        self.assertEqual((g.hint_visit.target, self.state()), (target, before))

    def test_find_cannot_use_an_old_crop_or_a_repaired_contact(self):
        target = self.open_pin()
        g = self.g
        find = next(action for rect, action in g.c.targets if rect == EXPLAIN)
        self.move(self.ui.board_frame().center)
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=-4))
        self.player.meter_key(pg.K_h)
        self.assertIsNone(g.hint_visit)
        self.frame()
        self.assertEqual(checked_contact(g), target)
        for h in (g.pins["A"], target):
            self.use(board.point(h))
        self.assertFalse(g.circuit.error)
        self.assertIsNone(marked_contact(g))
        before = self.state()
        find()
        self.key(pg.K_h)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.state(), before)

    def test_short_keeps_the_physical_spare_hole_and_leaves_other_boards_alone(self):
        self.begin(4, wired=True)
        g = self.g
        self.use(board_pages.ADD.center)
        self.key(pg.K_PAGEUP)
        target = hole(0, 10, 4)
        for h in (g.pins["+"], hole(0, 10, 0), g.pins["-"], target):
            self.use(board.point(h))
        self.key(pg.K_RETURN)
        self.zoom_away(target)
        self.assertEqual(explain_label(g), "Find E11")
        find = next(action for rect, action in g.c.targets if rect == EXPLAIN)
        before = self.state()
        self.key(pg.K_F4)
        self.use(EXPLAIN.center)
        self.assertEqual((checked_contact(g), self.state()), (target, before))
        self.assertIsNone(self.ui.contacts.target)
        self.assertIsNotNone(g.motion.destination)
        self.key(pg.K_PAGEDOWN)
        self.assertEqual(g.page, 1)
        other = self.state()
        find()
        self.key(pg.K_h)
        self.assertIsNone(marked_contact(g))
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.state(), other)

    def test_lower_rails_name_their_polarity_and_refocus_the_exact_hole(self):
        for row, sign in ((LOWER_MINUS, "−"), (LOWER_PLUS, "+")):
            with self.subTest(row=row):
                self.begin(4, wired=True)
                g = self.g
                target = hole(0, 15, row)
                for h in (g.pins["+"], hole(0, 10, row), g.pins["-"], target):
                    self.use(board.point(h))
                self.key(pg.K_RETURN)
                self.zoom_away(target)
                self.assertEqual(explain_label(g), f"Find Bottom {sign}")
                before = self.state()
                self.use(EXPLAIN.center)
                self.assertEqual((checked_contact(g), self.state()), (target, before))
                self.key(pg.K_h, .8)
                self.assertEqual((g.hint_visit.target, g.hint_visit.paid), (target, False))
                self.key(pg.K_ESCAPE, .8)
                self.assertEqual(self.state(), before)
