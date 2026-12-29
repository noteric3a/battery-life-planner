"""Use the map legend with a pointer as well as the corresponding keyboard keys."""

from battery_quest.island.island_map import TRAIL_KEYS, VIEWPORT, WHEEL_STEP
from tests.island.test_board_workspace import BoardWindowFixture, pg


def cap(key):
    x, width, _, _ = TRAIL_KEYS[key]
    return pg.Rect(x, VIEWPORT.bottom + 1, width, 28)


class TrailChecks(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.frame()

    def press_cap(self, key):
        rect = cap(key)
        self.assertFalse(rect.colliderect(VIEWPORT))
        self.assertTrue(any(r == rect for r, _ in self.g.c.targets))
        self.click(rect.center, delay=.025)

    def test_click_scroll_and_direction_keys_follow_all_five_routes(self):
        for world in range(5):
            g = self.g
            g.visit(world)
            view = g.map_view
            stops = tuple(view.stops)
            g.visit(world, stop=stops[0])
            self.frame()
            self.press_cap(pg.K_DOWN)
            self.assertEqual(view.offset, WHEEL_STEP)
            self.press_cap(pg.K_UP)
            self.assertEqual(view.offset, 0)
            self.press_cap(pg.K_RIGHT)
            self.assertEqual(g.bay.focus if world == 3 else g.focus, stops[1])
            self.press_cap(pg.K_LEFT)
            self.assertEqual(g.bay.focus if world == 3 else g.focus, stops[0])
            self.assertIsNone(g.entry)
        self.assertFalse(g.best or g.bay.best)

    def test_locked_stop_finds_tutorial_and_second_press_only_opens_preview(self):
        self.press_cap(pg.K_RIGHT)
        self.assertEqual(self.g.focus, 1)
        self.press_cap(pg.K_RETURN)
        self.assertEqual(self.g.focus, 0)
        self.assertIsNone(self.g.entry)
        self.press_cap(pg.K_RETURN)
        self.assertEqual(self.g.entry.label, "Tutorial")
        self.assertFalse(any(r == cap(pg.K_RIGHT) for r, _ in self.g.c.targets))
        self.key(pg.K_ESCAPE)
        self.assertIsNone(self.g.entry)
        self.press_cap(pg.K_TAB)
        self.assertEqual(self.g.world, 1)
        self.press_cap(pg.K_ESCAPE)
        self.assertEqual(self.app.view, "home")

    def test_input_before_a_scroll_redraw_cannot_open_a_wrong_stop(self):
        g = self.g
        old = g.map_view.point(g.focus)
        self.press(cap(pg.K_DOWN).center)
        self.release(cap(pg.K_DOWN).center)
        self.assertFalse(g.c.targets)
        self.press(old)
        self.release(old)
        self.frame()
        self.assertEqual(g.mode, "map")
        self.assertIsNone(g.entry)

    def test_every_limit_has_a_static_cue_and_an_optional_press_animation(self):
        g = self.g
        view = g.map_view
        for steady in (False, True):
            g.c.reduced_motion = self.app.settings["reduced_motion"] = steady
            for key, edge, first in ((pg.K_UP, "Top", True), (pg.K_LEFT, "First level", True),
                                     (pg.K_DOWN, "Bottom", False), (pg.K_RIGHT, "Last level", False)):
                g.visit(0, stop=tuple(view.stops)[0 if first else -1])
                view.move(0 if first else view.limit)
                before = g.focus, view.offset
                self.frame(1)
                def picture():
                    return pg.image.tobytes(g.c.screen.subsurface(cap(key)), "RGB")
                idle = picture()
                self.key(key, delay=.005)
                self.assertEqual((view.pressed, view.edge), (key, edge))
                frames = set()
                for delay in (.01, .032, .03, .044, .12):
                    self.frame(delay)
                    self.assertEqual((g.focus, view.offset), before)
                    frames.add(picture())
                self.assertNotIn(idle, frames)
                self.assertEqual(len(frames) == 1, steady)
                self.frame(1)
                self.assertEqual(picture(), idle)
