"""Exercise the optional Controls repair through the same events as the mounted board."""

from itertools import product
from zlib import crc32

from battery_quest.common.console import font
from battery_quest.common.wiring import hole, valid_hole
from battery_quest.island import spare_holes as spare, wire_practice as demo
from tests.island.test_board_workspace import BoardWindowFixture, pg


class SpareHoleChecks(BoardWindowFixture):
    def enter_repair(self):
        board = self.ui.active
        self.key(pg.K_F1)
        self.click(demo.point(demo.A))
        self.click(demo.point(demo.R2))
        self.click(demo.MIDDLE.center)
        return board.practice.repair

    def test_only_offer_after_lighting_and_wait_for_a_fresh_choice(self):
        self.begin(0)
        self.key(pg.K_F1)
        sample = self.g.practice
        self.key(pg.K_t)
        self.assertIsNone(sample.repair)
        for _ in range(4):
            self.click(demo.ACTION.center, .01)
        self.assertTrue(sample.end)
        self.click(demo.MIDDLE.center, .01)  # A second tap in the old Connect button.
        self.assertIsNone(sample.repair)
        self.frame(.3)
        self.key(pg.K_t, mod=pg.KMOD_SHIFT)
        self.key(pg.K_t, repeat=True)
        self.assertIsNone(sample.repair)
        self.click(demo.RIGHT.center)
        self.assertFalse(sample.end)
        for key in (pg.K_w, pg.K_RETURN, pg.K_TAB, pg.K_RETURN):
            self.key(key)
        old = demo.point(demo.A)
        self.move(old)
        self.player.meter_key(pg.K_t)
        self.move(old)
        p = sample.repair
        self.assertFalse(sample.aim or p.aim or p.hover or p.start)
        self.press(demo.LEFT.center)  # Retired Back click before the redraw.
        self.release(demo.LEFT.center)
        self.frame()
        self.assertEqual(self.g.mode, "controls")
        self.assertFalse(sample.aim or p.aim or p.hover or p.start)
        self.move(demo.point(demo.R2))
        self.assertEqual(p.hover, demo.R2)
        for key in (pg.K_w, pg.K_RETURN, pg.K_TAB, pg.K_RETURN):
            self.key(key)
        self.assertEqual((p.start, p.end), (hole(0, 7, 2), hole(0, 7, 7)))
        self.assertFalse(p.lit)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(p.start and not p.end)
        self.key(pg.K_z)
        self.assertIsNone(p.start)

    def test_each_exposed_pair_in_both_orders_with_mouse_and_arrows(self):
        self.begin(7)
        p = self.enter_repair()
        self.assertEqual(p.lamp.pins, ("L", "K"))
        top = [hole(0, 5, row) for row in (0, 1, 3, 4)]
        bottom = [hole(0, 9, row) for row in (5, 6, 8, 9)]
        press = self.player.meter_key
        for a, b in product(top, bottom):
            for first, last in ((a, b), (b, a)):
                for keyboard in (False, True):
                    with self.subTest(first=first, last=last, keyboard=keyboard):
                        press(pg.K_r)
                        for pad in (first, last):
                            if keyboard:
                                press(pg.K_w)
                                for i, neg, pos in ((2, pg.K_LEFT, pg.K_RIGHT), (3, pg.K_UP, pg.K_DOWN)):
                                    delta = pad[i] - p.aim[i]
                                    for _ in range(abs(delta)):
                                        press(neg if delta < 0 else pos)
                                press(pg.K_KP_ENTER)
                            else:
                                self.player.click(demo.point(pad))
                        self.assertEqual((p.start, p.end, p.lit), (first, last, True))
                        self.assertEqual(self.g.mode, "controls")

    def test_fixed_plugs_are_separate_and_a_blocked_choice_keeps_the_first_end(self):
        self.begin(1)
        p = self.enter_repair()
        fixed = [h for wire in spare.FIXED for h in wire]
        self.assertTrue(all(map(valid_hole, fixed)))
        self.assertEqual(len(set(fixed + [spare.R1, spare.R2, spare.A, spare.K])), 8)
        first = hole(0, 5, 1)
        self.click(demo.point(first))
        for h in spare.OCCUPIED.intersection(spare.PADS):
            self.click(demo.point(h))
            self.assertIn("occupied", p.note())
            self.assertEqual((p.start, p.end), (first, None))
        self.click(demo.point(hole(0, 5, 8)))  # Across the gap, but the wrong column.
        self.assertFalse(p.lit)
        self.assertIn("dark", p.note())
        self.click(demo.MIDDLE.center)
        self.click(demo.point(hole(0, 9, 9)))
        self.assertTrue(p.lit)
        self.click(demo.point(first))
        self.assertEqual((p.start, p.end, p.outcome), (hole(0, 9, 9), None, None))
        self.click(demo.MIDDLE.center)
        self.assertIsNone(p.start)

    def test_real_faults_and_same_strip_do_not_light_the_lamp(self):
        self.begin(1)
        p = self.enter_repair()
        for a, b, message in (
            ((1, 1), (13, 6), "Short circuit"),
            ((9, 6), (1, 1), "No protection"),
            ((5, 0), (5, 3), "Already joined"),
        ):
            self.key(pg.K_r)
            for x, y in (a, b):
                self.click(demo.point(hole(0, x, y)))
            self.assertFalse(p.lit)
            self.assertIn(message, p.note())
            self.assertLessEqual(font(17).size(p.note())[0], demo.PANEL.w - 26)
            self.click(demo.point(p.end), button=3)
            self.assertTrue(p.start and not p.end)

    def test_motion_and_back_keep_the_live_campaign_jumper_parked(self):
        self.begin(7)
        g = self.g
        for key in (pg.K_w, pg.K_TAB, pg.K_RETURN, pg.K_TAB):
            self.key(key)

        def state():
            return g.start, self.ui.contacts.target, g.snapshot(), len(g.past), g.hints, g.view.crop.copy()

        before = state()
        for still in (True, False):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = still
            p = self.enter_repair()
            for h in (hole(0, 9, 8), hole(0, 5, 3)):
                self.click(demo.point(h), .01)
            self.assertTrue(p.lit)
            frames = set()
            for dt in (.02, .12, .23, .38):
                self.frame(dt)
                frames.add(crc32(pg.image.tobytes(g.c.screen.subsurface(demo.PANEL), "RGB")))
            self.assertEqual(len(frames) == 1, still)
            if still:
                self.click(demo.LEFT.center)
            else:
                self.key(pg.K_RETURN)
            self.assertEqual(g.mode, "play")
            self.assertEqual(state(), before)

    def test_esc_preserves_the_sandbox_file_and_unfinished_wire(self):
        self.g.open_logic_board()
        self.frame()
        s = self.g.sandbox
        for key in (pg.K_n, pg.K_m, pg.K_w, pg.K_RETURN):
            self.key(key)

        def state():
            return s.start, s.snapshot(), self.ui.contacts.target, len(s.past), s.path.read_bytes()

        before = state()
        self.assertTrue(s.start)
        p = self.enter_repair()
        self.click(demo.point(hole(0, 14, 9)))
        self.assertTrue(p.start)
        self.key(pg.K_ESCAPE)
        self.assertEqual(s.mode, "play")
        self.assertEqual(state(), before)
