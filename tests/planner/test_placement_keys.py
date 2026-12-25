"""Placement holds a chosen pin pattern while the pointer travels to the controls."""

from copy import deepcopy
from unittest.mock import patch
from zlib import crc32

from battery_quest.common.console import GOLD, MINT, RED, TILE
from battery_quest.common.wiring import hole
from battery_quest.workbench.placement import MOVE_KEYS
from tests.planner.test_planner_window import PlannerWindowFixture, pg, window


class PlacementKeyChecks(PlannerWindowFixture):
    def pick(self):
        self.key(pg.K_F2)
        self.key(pg.K_HOME)
        self.key(pg.K_DOWN)
        self.key(pg.K_RETURN)
        self.assertEqual(self.app.bench.armed, "Arduino Nano Classic")
        return self.app.bench

    def touch(self, point, delay=.025):
        self.move(point)
        for kind in pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP:
            self.send(kind, pos=point, button=1)
        self.draw(delay)

    def walk(self, expected):
        for x, y in ((322, 213), (512, 367), (685, 413), (886, 517), (1092, 604)):
            self.move((x, y))
            self.draw(.025)
            self.assertEqual(self.app.bench.placement.spot, expected)

    def test_hold_survives_a_round_trip_to_the_library_and_place_over_a_test(self):
        a = self.app
        original = deepcopy(a.design())
        for docked in (False, True):
            b = self.pick()
            self.key(pg.K_r)
            first = b.placement.spot
            self.click(MOVE_KEYS[pg.K_RIGHT].center)
            self.assertNotEqual(b.placement.spot, first)
            self.walk(b.placement.spot)
            self.click(window.PLACE_SEEK.center)
            spot = b.placement.spot
            self.assertTrue(b.placement.held and b.placement.ready(b, spot))
            self.key(pg.K_F2)
            self.walk(spot)
            if not docked:
                self.key(pg.K_F2)
                self.walk(spot)
            point = (304, 672) if docked else window.TEST.center
            self.touch(point)
            self.touch(point)
            self.assertEqual((b.layout.positions["P1"], b.layout.turns["P1"]), (spot, 2))
            self.assertEqual(a.view, "editor")
            self.assertFalse(a.error or b.pending or b.cursor.target)
            self.key(pg.K_z, pg.KMOD_CTRL)
            self.assertEqual(a.design(), original)
            if docked:
                self.key(pg.K_F2)

    def test_hover_hold_follow_and_direct_click_all_use_the_visible_position(self):
        b = self.pick()
        p = b.placement
        self.move(self.point(hole(0, 5, 1)))
        self.draw()
        first = p.spot
        self.key(pg.K_h)
        self.send(pg.KEYDOWN, key=pg.K_h, mod=0, repeat=True)
        self.assertTrue(p.held)
        self.walk(first)
        self.touch(MOVE_KEYS[pg.K_h].center)
        self.touch(MOVE_KEYS[pg.K_h].center)
        self.assertFalse(p.held)
        self.move(self.point(hole(0, 24, 7)))
        self.draw()
        self.assertNotEqual(first, p.spot)
        self.key(pg.K_LEFT)
        self.walk(p.spot)
        self.click(self.point(hole(0, 5, 1)))
        self.assertEqual(b.layout.positions["P1"], first)
        self.assertFalse(b.armed or p.held)

    def test_queued_old_actions_cannot_run_on_an_empty_hand(self):
        a = self.app
        for docked, places in ((False, (window.TEST.center, window.PLACE_SEEK.center, window.PLACE_TURN.center,
                                         window.PLACE_CANCEL.center)),
                               (True, ((305, 670), (205, 670), (45, 670), (115, 670)))):
            for key in (pg.K_RETURN, pg.K_ESCAPE):
                for point in places:
                    b = self.pick()
                    if docked:
                        self.key(pg.K_F2)
                    self.send(pg.KEYDOWN, key=key, mod=0)
                    before = deepcopy(a.design()), len(a.edits.past), a.notice
                    self.touch(point)
                    self.touch(point)
                    self.assertEqual((a.design(), len(a.edits.past), a.notice), before)
                    self.assertEqual(a.view, "editor")
                    self.assertFalse(b.pending or b.armed or b.cursor.target or a.error)
                    if key == pg.K_RETURN:
                        self.key(pg.K_z, pg.KMOD_CTRL)
                    if docked:
                        self.key(pg.K_F2)
                    self.assertFalse(a.board)

    def test_search_and_menus_hide_the_move_keys_and_preserve_a_held_part(self):
        a = self.app
        b = self.pick()
        self.key(pg.K_RIGHT)
        spot = b.placement.spot
        for key, mod in ((pg.K_c, 0), (pg.K_b, 0), (pg.K_F10, 0), (pg.K_f, pg.KMOD_CTRL)):
            self.key(key, mod)
            self.assertFalse(any(rect in MOVE_KEYS.values() for rect, _ in a.canvas.targets))
            if key == pg.K_f:
                self.send(pg.TEXTINPUT, text="humidity")
                self.draw()
                self.assertEqual(a.search.get_text(), "humidity")
            self.key(pg.K_ESCAPE)
            self.assertTrue(b.placement.held)
            self.assertEqual(b.placement.spot, spot)
            self.assertTrue(any(rect in MOVE_KEYS.values() for rect, _ in a.canvas.targets))
        self.key(pg.K_ESCAPE)
        self.assertFalse(b.armed or a.board)

    def test_board_arrows_carry_the_preview_without_moving_the_mounted_part(self):
        a = self.app
        a.pico_example()
        b = a.bench
        b.add_board()
        b.page_to(0)
        b.select(["P2"])
        self.draw()
        original = deepcopy(a.design())
        self.key(pg.K_m)
        self.key(pg.K_LEFT)
        _, col, row = b.placement.spot
        self.click((132, 717))
        self.assertEqual(b.placement.spot, (1, col, row))
        self.walk((1, col, row))
        self.click((26, 717))
        self.assertEqual(b.placement.spot, (0, col, row))
        self.assertEqual(a.design(), original)
        self.key(pg.K_ESCAPE)
        self.assertEqual(b.selected, "P2")
        self.assertEqual(a.design(), original)

    def test_cross_board_move_history_revisits_the_wired_part_in_both_directions(self):
        a = self.app
        def move(direction):
            self.key(pg.K_m)
            self.key(direction)
            self.key(pg.K_KP_ENTER)

        for direction in (pg.K_PAGEDOWN, pg.K_PAGEUP):
            with self.subTest(direction=direction):
                a.pico_example()
                b = a.bench
                b.add_board()
                b.page_to(0)
                b.select(["P1"])
                b.zoom(2.3)
                self.draw()
                if direction == pg.K_PAGEUP:
                    move(pg.K_PAGEDOWN)
                original = deepcopy(a.design())
                leads = b.layout.wires.copy()
                source = b.page, b.camera.crop.copy(), b.camera.zoom
                move(direction)
                moved = deepcopy(a.design())
                destination = b.page, b.camera.crop.copy(), b.camera.zoom
                self.assertNotEqual(destination[0], source[0])
                self.assertEqual(b.layout.positions["P1"][0], destination[0])
                self.key(pg.K_PAGEUP if direction == pg.K_PAGEDOWN else pg.K_PAGEDOWN)
                self.assertEqual(b.page, source[0])
                self.assertIsNone(b.selected)
                b.zoom(.8)
                self.draw()
                self.key(pg.K_w)
                self.assertIsNotNone(b.cursor.target)
                steps = ((pg.K_z, original, source), (pg.K_y, moved, destination))
                for key, expected, expected_view in steps:
                    self.key(key, pg.KMOD_CTRL)
                    b = a.bench
                    self.assertEqual((b.page, b.camera.crop, b.camera.zoom), expected_view)
                    self.assertEqual(b.selected, "P1")
                    self.assertEqual(a.design(), expected)
                    self.assertEqual(b.layout.wires, leads)
                    self.assertTrue(b.nets.power_led_on("P2"))

    def test_cross_board_move_undo_keeps_the_lift_in_view_after_the_grid_reflows(self):
        a = self.app
        a.pico_example()
        self.draw()
        for _ in range(3):
            self.key(pg.K_EQUALS)
        b = a.bench
        b.page_to(0)
        b.select(["P1"])
        self.draw()
        for key in (pg.K_m, pg.K_PAGEDOWN, pg.K_PAGEDOWN, pg.K_KP_ENTER):
            self.key(key)
        self.assertEqual(b.layout.positions["P1"][0], 2)
        self.move(b.camera.screen(b.rect("P1").center))
        self.send(pg.MOUSEWHEEL, x=0, y=7, precise_y=7)
        self.draw()
        old_panel, old_crop, old_zoom = b.panels[2].copy(), b.camera.crop.copy(), b.camera.zoom
        wires = b.layout.wires.copy()
        self.key(pg.K_m)
        self.key(pg.K_EQUALS)
        self.assertEqual(len(b.panels), 5)
        source = b.panels[2]
        restored = old_crop.move(source.x - old_panel.x, source.y - old_panel.y)
        self.assertNotEqual(restored, old_crop)
        before = deepcopy(a.design())
        self.key(pg.K_PAGEUP)
        self.key(pg.K_KP_ENTER)
        after = deepcopy(a.design())
        destination = b.page, b.camera.crop.copy(), b.camera.zoom
        self.assertEqual(b.layout.positions["P1"][0], 3)
        for key, design, camera in (
            (pg.K_z, before, (2, restored, old_zoom)),
            (pg.K_y, after, destination),
        ):
            self.key(key, pg.KMOD_CTRL)
            b = a.bench
            self.assertEqual((b.page, b.camera.crop, b.camera.zoom), camera)
            self.assertTrue(b.camera.crop.collidepoint(b.rect("P1").center))
            self.assertEqual(a.design(), design)
            self.assertEqual(b.layout.wires, wires)
            self.assertTrue(b.nets.power_led_on("P2"))

    def test_cancel_after_board_reflow_reveals_the_mounted_part_at_the_current_zoom(self):
        a = self.app

        def zoom_at(point, repeats):
            for _ in range(repeats):
                self.move(b.camera.screen(point))
                self.send(pg.MOUSEWHEEL, x=0, y=3, precise_y=3)
                self.draw()

        for repeats in (4, 2, 0):
            with self.subTest(repeats=repeats):
                a.pico_example()
                self.draw()
                for _ in range(3):
                    self.key(pg.K_EQUALS)
                b = a.bench
                for _ in range(3):
                    self.key(pg.K_PAGEUP)
                self.click(b.camera.screen(b.rect("P1").center))
                for key in (pg.K_m, pg.K_PAGEDOWN, pg.K_PAGEDOWN, pg.K_KP_ENTER):
                    self.key(key)
                zoom_at(b.rect("P1").center, 3)
                old_panel, old_crop = b.panels[2].copy(), b.camera.crop.copy()
                pin = next(end for end, pad in b.pad_holes.items() if end[1] == "P1"
                           and old_crop.collidepoint(b.point(pad)))
                self.key(pg.K_m)
                self.key(pg.K_EQUALS)
                self.key(pg.K_PAGEUP)
                self.assertEqual(b.placement.spot[0], 3)
                source = b.panels[2]
                self.assertNotEqual(source.topleft, old_panel.topleft)
                zoom_at(b.panels[3].center, repeats)
                crop, zoom = b.camera.crop.copy(), b.camera.zoom
                before = deepcopy(a.design()), len(a.edits.past)

                self.key(pg.K_ESCAPE)
                self.assertIsNone(b.armed)
                self.assertEqual(b.page, 2)
                self.assertEqual((a.design(), len(a.edits.past)), before)
                self.assertTrue(b.nets.power_led_on("P2"))
                self.assertEqual((b.camera.crop.size, b.camera.zoom), (crop.size, zoom))
                self.assertTrue(b.camera.crop.collidepoint(b.rect("P1").center))
                if repeats == 4:
                    self.assertEqual(b.camera.crop, old_crop.move(source.x - old_panel.x, source.y - old_panel.y))
                    self.click(self.point(b.end_hole(pin)))
                    self.assertEqual(b.pending, pin)
                if repeats == 0:
                    self.assertEqual(b.camera.crop, crop)
                    self.assertTrue(crop.contains(b.area))

    def test_cancelling_a_cross_board_preview_restores_the_origin_at_the_new_zoom(self):
        a = self.app
        for next_board in (False, True):
            with self.subTest(next_board=next_board):
                a.pico_example()
                self.draw()
                self.key(pg.K_EQUALS)
                self.key(pg.K_PAGEUP)
                b = a.bench
                center = b.rect("P1").center
                self.click(b.camera.screen(center))
                self.move(b.camera.screen(center))
                self.send(pg.MOUSEWHEEL, x=0, y=7, precise_y=7)
                self.draw()
                old_size = b.camera.crop.size
                self.key(pg.K_m)
                self.key(pg.K_PAGEDOWN if next_board else pg.K_RIGHT)
                self.assertEqual(b.placement.spot[0], int(next_board))
                self.click(window.ZOOM_OUT.center)
                crop, zoom = b.camera.crop.copy(), b.camera.zoom
                self.assertNotEqual(crop.size, old_size)
                self.assertEqual(crop.collidepoint(center), not next_board)
                before = deepcopy(a.design()), a.edits.past.copy(), a.edits.future.copy()

                if next_board:
                    self.key(pg.K_z, pg.KMOD_CTRL)
                    self.assertIn("Placement cancelled", a.notice)
                else:
                    self.key(pg.K_ESCAPE)
                    self.assertEqual(b.camera.crop, crop)
                self.assertEqual((a.design(), a.edits.past, a.edits.future), before)
                self.assertEqual((b.armed, b.page, b.selected), (None, 0, "P1"))
                self.assertEqual((b.camera.crop.size, b.camera.zoom), (crop.size, zoom))
                self.assertTrue(b.camera.crop.collidepoint(center))
                pin = next(end for end, pad in b.pad_holes.items() if end[1] == "P1"
                           and b.camera.crop.inflate(-24, -24).collidepoint(b.point(pad)))
                self.move(self.point(b.end_hole(pin)))
                self.key(pg.K_w)
                self.key(pg.K_KP_ENTER)
                self.assertEqual(b.pending, pin)
                self.assertTrue(b.nets.power_led_on("P2"))

    def test_step_and_hold_buttons_move_only_when_motion_is_on(self):
        a = self.app
        self.pick()
        for still in (True, False):
            a.canvas.reduced_motion = a.settings["reduced_motion"] = still
            for key in (pg.K_RIGHT, pg.K_h, pg.K_LEFT, pg.K_h):
                self.key(key, dt=.01)
                states = set()
                for dt in (.02, .034, .03, .04, .04, .05, .14):
                    self.draw(dt)
                    states.add(crc32(pg.image.tobytes(self.screen.subsurface(MOVE_KEYS[key]), "RGB")))
                self.assertEqual(len(states) == 1, still)

    def test_blocked_placement_calls_out_free_spot_and_preserves_the_connected_led(self):
        a = self.app
        a.pico_example()
        b = a.bench
        b.select(["P2"])
        self.draw()
        original = deepcopy(a.design())
        self.key(pg.K_m)

        def check(seek, place, blocked):
            with patch.object(a.canvas, "button", wraps=a.canvas.button) as draws:
                self.draw(.24)
            labels = {tuple(call.args[0]): call.args for call in draws.call_args_list}
            action = labels[tuple(place)]
            self.assertEqual(action[1].split()[0], "Blocked" if blocked else "Place")
            self.assertEqual(action[3], RED if blocked else MINT)
            self.assertEqual(labels[tuple(seek)][3], GOLD if blocked else TILE)

        for seek, place in ((window.PLACE_SEEK, window.TEST), (window.ui.PLACE_SEEK, window.ui.PLACE)):
            self.click(b.camera.screen(b.rect("P1").center))
            check(seek, place, True)
            self.click(place.center)
            self.assertIn("Tab", a.notice)
            self.assertEqual(a.design(), original)
            self.click(seek.center)
            check(seek, place, False)
            self.assertTrue(b.placement.held)
            self.key(pg.K_F2)
        self.key(pg.K_ESCAPE)
        self.assertTrue(b.nets.power_led_on("P2"))
        self.assertEqual(a.design(), original)
