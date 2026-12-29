"""Walk the Star Book through the same mouse and keyboard path as the game."""

from battery_quest.island.island_entry import CANCEL, ENTER, START_OVER
from battery_quest.island.island_route import PIER_LABS, STORY
from battery_quest.island.island_stars import BOOK_KEYS, CLOSE, COUNTER, NEXT, PREV, ROWS, TABS
from tests.island.test_board_workspace import BoardWindowFixture, pg


class StarControls(BoardWindowFixture):
    def full_map(self):
        self.g.best = {n: 3 if n else 0 for n in (*STORY, *PIER_LABS)}
        self.g.bay.best = dict.fromkeys(range(1, 21), 3)
        self.g.visit(4, stop=50)
        self.frame()

    def cap(self, key):
        rect, _ = BOOK_KEYS[key]
        self.assertTrue(any(box == rect for box, _ in self.g.c.targets))
        self.click(rect.center, delay=.02)

    def test_tabs_remember_each_page_and_row_until_back_on_the_map(self):
        self.full_map()
        g = self.g
        before = g.world, g.focus, g.map_view.offset
        self.click(COUNTER.center)
        book = g.star_book
        self.click(NEXT.center)
        self.cap(pg.K_DOWN)
        self.cap(pg.K_RIGHT)
        self.key(pg.K_END)
        self.cap(pg.K_RIGHT)
        self.key(pg.K_PAGEDOWN)
        self.cap(pg.K_DOWN)
        self.cap(pg.K_DOWN)
        self.cap(pg.K_LEFT)
        self.assertEqual((book.route, book.index), (1, 4))
        self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
        self.assertEqual((book.route, book.index), (0, 6))
        self.cap(pg.K_RETURN)
        self.assertEqual(g.entry.label, "Level 7")
        self.key(pg.K_ESCAPE)
        self.click(TABS[2].center)
        self.assertEqual((book.route, book.index), (2, 7))
        self.key(pg.K_KP_ENTER)
        self.assertEqual(g.entry.label, "Level 8")
        self.click(CANCEL.center)
        self.click(CLOSE.center)
        self.assertEqual((g.world, g.focus, g.map_view.offset), before)
        self.key(pg.K_s)
        self.assertEqual(g.star_book.index, 0)

    def test_locked_labs_and_single_stop_explain_blocked_actions(self):
        self.key(pg.K_s)
        book = self.g.star_book
        self.cap(pg.K_UP)
        self.assertEqual(book.notice, "Only one level")
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=-1))
        self.assertEqual(book.notice, "Only one page")
        self.cap(pg.K_RIGHT)
        self.key(pg.K_RETURN)
        self.assertEqual(book.notice, "Pier bonus levels locked")
        self.assertFalse(self.g.entry or book.stops)
        self.assertFalse(any(box == BOOK_KEYS[pg.K_RETURN][0] for box, _ in self.g.c.targets))
        self.click((634, 459))
        self.assertEqual((book.stops, book.notice), ([0], ""))
        self.assertFalse(self.g.drafts.boards or self.g.bay.drafts.entries)

    def test_first_and_last_keys_animate_in_place_or_stay_still(self):
        self.full_map()
        self.key(pg.K_s)
        book = self.g.star_book
        for steady in (False, True):
            self.g.c.reduced_motion = self.app.settings["reduced_motion"] = steady
            for key, box, notice in ((pg.K_UP, BOOK_KEYS[pg.K_UP][0], "First level"),
                                     (pg.K_PAGEUP, PREV, "First page"),
                                     (pg.K_DOWN, BOOK_KEYS[pg.K_DOWN][0], "Last level"),
                                     (pg.K_PAGEDOWN, NEXT, "Last page")):
                self.key(pg.K_HOME if notice.startswith("First") else pg.K_END, delay=1.2)
                before = book.index
                def face():
                    return pg.image.tobytes(self.g.c.screen.subsurface(box), "RGB")
                idle = face()
                self.click(box.center, delay=.005)
                self.assertEqual((book.notice, book.pressed), (notice, key))
                frames = {face()}
                for _ in range(7):
                    self.frame(.025)
                    frames.add(face())
                self.assertNotIn(idle, frames)
                self.assertEqual(len(frames) == 1, steady)
                self.assertEqual(book.index, before)
                self.frame(1.1)
                self.assertEqual(face(), idle)

    def test_same_frame_click_only_applies_if_the_visible_row_kept_its_identity(self):
        self.full_map()
        self.key(pg.K_s)
        row = ROWS[1].center
        self.player.meter_key(pg.K_DOWN)
        self.press(row)
        self.release(row)
        self.assertEqual(self.g.entry.label, "Level 2")
        self.key(pg.K_ESCAPE)
        for key in (pg.K_PAGEDOWN, pg.K_RIGHT):
            self.player.meter_key(key)
            self.assertFalse(self.g.c.targets)
            self.press(row)
            self.release(row)
            self.frame()
            self.assertIsNone(self.g.entry)
        self.assertEqual(self.g.star_book.route, 1)

    def test_double_click_over_each_preview_control_keeps_the_saved_circuit(self):
        self.full_map()
        self.begin(4, True)
        g = self.g
        g.show_map()
        self.frame()
        wires, draft = g.wires.copy(), g.drafts.path.read_bytes()
        self.key(pg.K_s)
        self.assertEqual(g.star_book.stops[3], 4)
        for box in (CANCEL, START_OVER, ENTER):
            self.assertTrue(ROWS[3].collidepoint(box.center))
            self.click(box.center, delay=.01)
            entry = g.entry
            self.assertEqual(entry.verb, "Resume")
            self.assertIsNone(g.c.press_point)
            self.click(box.move(2, 1).center, delay=.01)
            self.assertIs(g.entry, entry)
            self.assertEqual(g.mode, "map")
            self.assertEqual(g.drafts.path.read_bytes(), draft)
            self.key(pg.K_ESCAPE)
        self.click(ROWS[3].midleft, delay=.01)
        self.click(START_OVER.center, delay=.01)
        self.assertEqual(g.entry.verb, "Restart")
        self.click(CANCEL.center, delay=.01)
        self.assertIsNone(g.entry)
        self.assertEqual(g.drafts.path.read_bytes(), draft)
        self.cap(pg.K_RETURN)
        self.click(ENTER.center, delay=.02)
        self.assertEqual((g.mode, g.wires), ("play", wires))

    def test_double_click_on_a_map_marker_cannot_press_play(self):
        self.full_map()
        g = self.g
        for world, number in ((0, 4), (1, 29), (3, 6)):
            g.visit(world, stop=number)
            g.map_view.move(0)
            self.frame()
            point = g.map_view.point(number)
            self.assertTrue(ENTER.collidepoint(point), (world, point))
            self.click(point, delay=.03)
            entry = g.entry
            self.assertIsNotNone(entry)
            self.click(point, delay=.03)
            self.assertIs(g.entry, entry)
            self.assertIsNone(entry.elapsed)
            self.click(CANCEL.center, delay=.03)
            self.assertIsNone(g.entry)
        self.assertFalse(g.drafts.boards or g.bay.drafts.entries)
