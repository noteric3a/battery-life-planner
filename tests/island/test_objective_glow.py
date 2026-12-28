"""Check the refreshed stage fixtures against actual pins and clock state."""

from battery_quest.common.wiring import strip
from battery_quest.island import fixtures, island_board as board
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_parts import icon_state, pixel_part
from tests.island.test_board_workspace import BoardWindowFixture, pg


class ObjectiveGlow(BoardWindowFixture):
    def test_fixture_animation_and_unknown_pixels_stay_inside_the_housing(self):
        art = [part for stop in (16, 39, 40, 44) for part in ALL_LEVELS[stop].modules
               if part.fixture in fixtures.SIGNAL_ART]
        self.assertEqual({part.fixture for part in art}, fixtures.SIGNAL_ART)
        housing = pg.Rect(fixtures.FIXTURE_SPRITE)
        marker = pg.Rect(housing.x + 20, 0, 7, 8)
        for part in art:
            with self.subTest(fixture=part.fixture):
                off = pixel_part(part)
                unresolved = pixel_part(part, (False, 0, None, True))
                frames = [pixel_part(part, (True, frame)) for frame in range(7)]
                self.assertGreaterEqual(len({pg.image.tobytes(frame, "RGBA") for frame in frames}), 3)
                self.assertNotEqual(pg.image.tobytes(off, "RGBA"), pg.image.tobytes(frames[0], "RGBA"))
                changed = [(x, y) for x in range(off.get_width()) for y in range(off.get_height())
                           if off.get_at((x, y)) != unresolved.get_at((x, y))]
                self.assertTrue(changed)
                self.assertTrue(all(marker.collidepoint(point) for point in changed))
                self.assertTrue(all(housing.contains(sprite.get_bounding_rect())
                                    for sprite in (off, unresolved, *frames)))

    def test_camera_stays_dark_until_tick_and_an_open_lamp_keeps_the_saved_bit(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
                self.begin(40, wired=True)
                g = self.g
                camera = next(part for part in g.level.modules if part.fixture == "camera")
                self.assertEqual(icon_state(g, camera), (False,))
                self.key(pg.K_1)
                self.assertEqual(icon_state(g, camera), (False,))
                self.key(pg.K_t, delay=.03)
                self.assertEqual(icon_state(g, camera), (True,) if steady else (True, 1))
                self.frame(.75)
                self.assertEqual(icon_state(g, camera), (True,))

                terminal = g.pins[camera.pins[0]]
                lead, = (w for w in g.wires if any(strip(h) == strip(terminal) for h in w))
                for h in lead:
                    self.use(board.point(h))
                self.assertEqual(g.selected, lead)
                self.key(pg.K_DELETE)
                self.assertEqual(g.live.actual, "?1")
                self.assertEqual(g.bits["Q0"], 1)
                self.assertEqual(icon_state(g, camera), (False, 0, None, True))
                for pin in camera.pins:
                    contact = g.pins[pin]
                    self.use(board.point(contact))
                    self.assertEqual(g.start, contact)
                    self.key(pg.K_ESCAPE)
