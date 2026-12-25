"""Exercise the live 2× circuit with native mouse events, keys and window controls."""

from unittest.mock import patch

from battery_quest.island import lesson_zoom as zoom, pier_practice
from battery_quest.island.island_binary import ONES_BIT, TWOS_BIT
from battery_quest.island.island_route import STORY
from battery_quest.island.island_signals import NANO_SUPPLY, NOT_INPUT, NOT_POWER, SIGNAL_LATCH, practice_button
from battery_quest.island.island_table import PRACTICE_ROWS
from tests.island.test_board_workspace import BoardWindowFixture, pg


class LessonZoom(BoardWindowFixture):
    def lesson(self, n):
        self.g.begin(n)
        self.g.teach()
        self.frame()
        d = self.g.example
        self.assertIs(d.controls, zoom.GUIDE)
        self.click(d.controls.zoom.center, delay=.01)
        self.assertIs(d.controls, zoom.LARGE)
        return d

    def pixels(self, rect):
        return pg.image.tobytes(self.g.c.screen.subsurface(rect), "RGB")

    def test_all_live_targets_cover_their_original_pixels_at_twice_the_size(self):
        c = self.g.c
        c.reduced_motion = True
        with patch("pygame.mouse.get_pos", return_value=(-1, -1)):
            for n in STORY:
                with self.subTest(level=n):
                    self.g.begin(n)
                    self.g.teach()
                    self.frame()
                    area = zoom.INVERTER if n == 7 else zoom.DIAGRAM
                    expected = pg.transform.scale_by(c.screen.subsurface(area), 2)
                    buttons = [r.copy() for r, _ in c.targets if area.contains(r)]
                    self.key(pg.K_z, delay=.01)
                    d = self.g.example
                    rect = expected.get_rect(topleft=zoom.point(d, area.topleft))
                    self.assertEqual(self.pixels(rect), pg.image.tobytes(expected, "RGB"))
                    scaled = [pg.Rect(zoom.point(d, r.topleft), (r.w * 2, r.h * 2)) for r in buttons]
                    self.assertEqual(scaled, [r for r, _ in c.targets if rect.colliderect(r)])
                    self.assertIsNone(c.pointer_override)
                    self.assertIsNone(c.press_point)

    def test_keyboard_can_enable_immediately_then_pick_a_row_in_the_larger_view(self):
        self.g.begin(7)
        self.g.teach()
        self.frame()
        d = self.g.example
        self.player.meter_key(pg.K_z)
        self.key(pg.K_e, delay=.01)
        self.assertTrue(d.powered)
        self.assertEqual(d.result["L"], 1)
        self.assertEqual(self.g.c.press_point, zoom.point(d, NOT_POWER.center))
        self.key(pg.K_RIGHT)
        self.assertEqual(d.result["L"], 0)
        self.click(zoom.point(d, NOT_INPUT.center))
        self.assertEqual(d.result["L"], 1)
        self.key(pg.K_z, repeat=True)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertIs(d.controls, zoom.LARGE)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.g.mode, "lesson")
        self.assertIs(d.controls, zoom.GUIDE)
        self.assertEqual(d.result["L"], 1)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.g.mode, "play")

    def test_last_pixel_of_each_switch_and_the_space_between_are_separate(self):
        d = self.lesson(4)
        for i, rect in enumerate(pier_practice.SWITCHES[4]):
            x, y = zoom.point(d, rect.bottomright)
            self.click((x, y - 1))
            self.assertEqual((d.alternate, d.second_open), (bool(i), False))
            self.click((x - 1, y - 1))
            self.assertEqual((d.alternate, d.second_open), (True, bool(i)))

    def test_big_strip_responds_to_every_hole_and_keeps_the_jumper_on_return(self):
        d = self.lesson(0)
        for col in pier_practice.COLUMNS:
            for row in range(10):
                pos = zoom.point(d, pier_practice.point(col, row))
                self.click(pos, delay=.005)
                self.assertEqual(d.contact[2:], (col, row))
        self.click(zoom.point(d, pier_practice.ACTION.center))
        self.key(pg.K_LEFT, delay=.01)
        self.assertEqual(self.g.c.press_point, zoom.point(d, pier_practice.point(7, 9)))
        self.key(pg.K_z)
        self.assertEqual((d.bridge_column, d.contact[2:]), (8, (7, 9)))

    def test_keyboard_magnification_drops_stale_mouse_targets(self):
        self.g.begin(26)
        self.g.teach()
        self.frame()
        self.player.meter_key(pg.K_z)
        self.assertFalse(self.g.c.targets)
        self.player.click(SIGNAL_LATCH.center)
        self.frame()
        d = self.g.example
        self.assertEqual(d.bits["A"], 0)
        self.click(zoom.point(d, SIGNAL_LATCH.center))
        self.assertEqual(d.bits["A"], 1)
        self.click(zoom.LARGE.zoom.center, delay=.02)
        self.click(zoom.LARGE.zoom.center, delay=.02)
        self.assertIs(d.controls, zoom.GUIDE)
        self.assertEqual(d.bits["A"], 1)

    def test_hover_follows_the_enlarged_truth_rows(self):
        d = self.lesson(8)
        self.g.c.reduced_motion = True
        for i, rect in enumerate(PRACTICE_ROWS):
            pos = zoom.point(d, rect.center)
            if i:
                with patch("pygame.mouse.get_pos", return_value=pos):
                    self.frame()
                    self.assertEqual(self.g.c.screen.get_at(zoom.point(d, rect.topleft)), pg.Color("#edf3e9"))
            self.click(pos)
            self.assertEqual(d.result["L"], int(i == 3))
        self.assertFalse(any(self.g.bits.values()))

    def test_another_lesson_can_reuse_a_just_dismissed_control_location(self):
        self.g.begin(28)
        self.g.teach()
        self.g.lesson_step(self.g.example.last_step)
        self.click(zoom.GUIDE.next.center, delay=.01)
        self.assertEqual(self.g.mode, "play")
        self.g.begin(30)
        self.g.teach()
        self.click(zoom.GUIDE.next.center, delay=.01)
        self.assertEqual(self.g.example.step, 1)

    def test_magnification_does_not_advance_clock_or_commit_inputs(self):
        d = self.lesson(44)
        before = self.g.snapshot(), self.g.bits.copy(), len(self.g.past)
        self.key(pg.K_1)
        self.click(zoom.point(d, practice_button(d.buttons, "Tick").center))
        self.assertEqual(d.stored, "01")
        self.click(zoom.LARGE.next.center)
        self.assertEqual(d.step, 1)
        for key in (pg.K_d, pg.K_ESCAPE, pg.K_F10, pg.K_ESCAPE, pg.K_z, pg.K_z):
            self.key(key)
        self.assertIs(d.controls, zoom.LARGE)
        self.assertEqual((d.step, d.stored), (1, "01"))
        self.click(zoom.LARGE.retry.center)
        self.assertEqual((d.step, d.stored), (1, "01"))
        self.click(zoom.LARGE.skip.center)
        self.assertEqual(self.g.mode, "play")
        self.assertEqual((self.g.snapshot(), self.g.bits, len(self.g.past)), before)

    def test_counting_cards_and_back_button_retain_the_solution(self):
        d = self.lesson(13)
        for _ in range(4):
            self.click(zoom.LARGE.next.center)
        self.click(zoom.point(d, ONES_BIT.center))
        self.click(zoom.LARGE.next.center)
        self.assertFalse(d.counting.solved)
        self.key(pg.K_RIGHT)
        self.click(zoom.point(d, TWOS_BIT.center))
        self.click(zoom.LARGE.next.center)
        self.assertTrue(d.counting.solved)
        self.key(pg.K_RETURN)
        self.assertFalse(d.counting_active)
        self.click(zoom.LARGE.back.center)
        self.assertTrue(d.counting.solved and d.counting_active)
        self.assertIs(d.controls, zoom.LARGE)

    def test_enter_on_the_nano_uses_the_visible_power_control(self):
        d = self.lesson(15)
        self.assertFalse(d.powered)
        self.key(pg.K_RETURN, delay=.02)
        self.assertTrue(d.powered)
        self.assertEqual(self.g.c.press_point, zoom.point(d, NANO_SUPPLY.center))

    def test_shortcuts_leave_the_entire_enlarged_control_face_clear(self):
        for n in (0, 4, 7, 8, 26, 44):
            d = self.lesson(n)
            for step in range(d.last_step + 1):
                d.go_to(step)
                with patch.object(zoom, "shortcuts", wraps=zoom.shortcuts) as draw:
                    self.frame()
                options = draw.call_args.args[2]
                stacked = n == 7
                pairs = [zoom.shortcut(name, label, stacked) for name, label in options]
                width = sum(p.get_width() for p in pairs) + (len(pairs) - 1) * (10 if stacked else 30)
                limit = zoom.LARGE.back.left - zoom.LARGE.sheet.right if stacked else 1156
                self.assertLessEqual(width, limit - 8, (n, step, options))
                self.assertTrue(all(p.get_height() >= 42 for p in pairs))

    def test_moving_frame_never_moves_controls_and_reduced_motion_keeps_the_rim_steady(self):
        for steady in (False, True):
            self.g.c.reduced_motion = steady
            self.lesson(0)
            targets = [r.copy() for r, _ in self.g.c.targets]
            frames = set()
            for _ in range(10):
                self.frame(.03)
                frames.add(self.pixels((50, 104, 48, 12)))
                self.assertEqual([r for r, _ in self.g.c.targets], targets)
            if steady:
                self.assertEqual(len(frames), 1)
            else:
                self.assertGreater(len(frames), 2)
