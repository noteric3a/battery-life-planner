"""Follow a live wire or hand probe across boards using the visible controls."""

from battery_quest.common.wiring import strip
from battery_quest.island import board_pages as pages
from battery_quest.island.island_editor import MOVE_TIP
from battery_quest.island.island_gauges import measurement
from tests.island.test_board_workspace import BoardWindowFixture, board, hole, normalized_wire, pg


class BoardPageChecks(BoardWindowFixture):
    def logic(self):
        self.g.open_logic_board()
        self.frame()
        self.key(pg.K_n)
        return self.g.sandbox

    def tap(self, rect):
        pos = self.ui.project(rect.center)
        self.move(pos)
        self.frame(.01)
        self.click(pos, .013)

    def aim(self, h):
        self.move(self.ui.project(board.point(h)))
        self.key(pg.K_w, delay=.016)
        self.assertEqual(self.ui.contacts.target, h)

    def test_arrows_and_page_keys_keep_the_lifted_probe_aimed_through_practice(self):
        g = self.logic()
        self.tap(pages.ADD)
        parked = g.tips.copy()
        other = hole(1, *parked[1][2:])
        for guide in False, True:
            if guide != self.ui.panels:
                self.key(pg.K_F2)
            for mouse in False, True:
                with self.subTest(guide=guide, mouse=mouse):
                    self.tap(pages.PREVIOUS)
                    self.tap(MOVE_TIP[1])
                    self.aim(parked[1])
                    if mouse:
                        self.tap(pages.NEXT)
                    else:
                        self.key(pg.K_PAGEDOWN, delay=.01)
                    self.key(pg.K_F1)
                    self.key(pg.K_ESCAPE)
                    self.assertEqual((self.ui.contacts.target, g.moving_tip), (other, 1))
                    self.assertEqual((g.tips, g.manual_reading), (parked, "5.00 V"))
                    self.tap(g.c.contact_buttons[pg.K_RETURN])
                    self.assertEqual(g.tips, [parked[0], other])
                    self.assertIn("Floating black", g.manual_reading)
                    self.key(pg.K_ESCAPE)
                    self.tap(MOVE_TIP[1])
                    self.aim(other)
                    self.tap(pages.PREVIOUS)
                    self.key(pg.K_RETURN, delay=.01)
                    self.key(pg.K_ESCAPE)
                    self.assertEqual((g.tips, g.manual_reading), (parked, "5.00 V"))
                    self.tap(pages.NEXT)

    def test_crossing_the_board_to_reach_the_keys_preserves_aim_until_a_direct_click(self):
        g = self.logic()
        self.tap(pages.ADD)
        self.tap(pages.PREVIOUS)
        self.tap(MOVE_TIP[1])
        self.aim(g.pins["-"])
        start = pg.Vector2(self.ui.project(board.point(g.pins["-"])))
        end = self.ui.project(pages.NEXT.center)
        for i in range(1, 16):
            self.move(tuple(round(q) for q in start.lerp(end, i / 15)))
            self.frame(.016)
            self.assertEqual(self.ui.contacts.target, g.pins["-"])
        self.tap(pages.NEXT)
        self.assertEqual(self.ui.contacts.target, hole(1, 1, -1))
        destination = hole(1, 6, 2)
        self.use(board.point(destination))
        self.assertIsNone(self.ui.contacts.target)
        self.assertEqual(g.tips, [g.pins["O1"], destination])

    def test_toolbar_hover_follows_the_mouse_even_with_a_probe_aimed(self):
        g = self.logic()
        self.tap(pages.ADD)
        self.tap(pages.PREVIOUS)
        self.tap(MOVE_TIP[1])
        self.aim(g.pins["-"])
        before = g.snapshot(), g.tips.copy(), g.manual_reading
        for guide in False, True:
            if self.ui.panels != guide:
                self.key(pg.K_F2)
            for box in (pages.NEXT, pages.ADD, MOVE_TIP[1], pages.NEXT):
                self.move(self.ui.project(box.center))
                self.frame(.02)
                self.assertEqual(g.c.menu.slides["key", box.topleft].target, 1)
                self.assertEqual((self.ui.contacts.target, g.moving_tip), (g.pins["-"], 1))
                self.assertEqual((g.snapshot(), g.tips, g.manual_reading), before)

    def test_w_can_pick_a_new_target_after_hover_and_toggle_off_without_a_new_target(self):
        self.begin(7)
        g = self.g
        self.aim(g.pins["A"])
        self.move(self.ui.project(board.point(g.pins["N1"])))
        self.frame(.15)
        self.assertEqual(self.ui.contacts.target, g.pins["A"])
        self.key(pg.K_w)
        self.assertEqual(self.ui.contacts.target, g.pins["N1"])
        self.key(pg.K_w)
        self.assertIsNone(self.ui.contacts.target)
        self.assertFalse(g.start or g.wires)

    def test_wheel_leaves_aim_and_zooms_at_the_pointer(self):
        self.begin(7)
        g = self.g
        self.aim(g.pins["PWR"])
        h = hole(0, 24, 6)
        at = self.ui.project(board.point(h))
        self.move(at)
        self.frame(.02)
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=1))
        self.frame(.24)
        self.assertIsNone(self.ui.contacts.target)
        self.assertLess(g.view.crop.width, board.BOARD.width)
        self.assertLess(pg.Vector2(self.ui.project(g.view.screen(board.point(h)))).distance_to(at), 4)

    def test_live_rail_must_be_wired_and_probes_must_land_before_the_reading_changes(self):
        self.begin(22, True)
        g = self.g
        extra = hole(1, 1, -2)
        self.aim(g.pins["+"])
        self.key(pg.K_RETURN)
        self.tap(pages.ADD)
        self.assertEqual((g.start, self.ui.contacts.target), (g.pins["+"], extra))
        self.key(pg.K_RETURN, delay=.01)
        self.assertIn(normalized_wire(g.pins["+"], extra), g.wires)
        self.assertEqual(g.circuit.rail_label(extra), "5 V")
        self.key(pg.K_ESCAPE)
        self.key(pg.K_PAGEUP)
        self.key(pg.K_m)
        for name in ("M", "-"):
            self.use(board.point(g.pins[name]))
        self.assertEqual(measurement(g)[2], "1.00 V")
        self.tap(MOVE_TIP[1])
        self.aim(g.pins["+"])
        self.tap(pages.NEXT)
        self.assertEqual(measurement(g)[2], "1.00 V")
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.tips, [g.pins["M"], g.pins["-"]])
        self.key(pg.K_PAGEUP)
        self.tap(MOVE_TIP[1])
        self.aim(g.pins["+"])
        # Enter can arrive in the same event batch as the page button.
        self.player.click(self.ui.project(pages.NEXT.center))
        self.key(pg.K_RETURN, delay=.01)
        self.assertEqual(g.tips, [g.pins["M"], extra])
        self.assertEqual(measurement(g)[2], "-4.00 V")
        self.assertTrue(g.ready)

    def test_hidden_destination_uses_the_nearest_exposed_hole_in_the_same_strip(self):
        g = self.logic()
        covered = next(h for h in board.CONTACTS if board.part_at(g, board.point(h)) is not None)
        adjacent = [h for h in board.CONTACTS if strip(h) == strip(covered)
                    and board.part_at(g, board.point(h)) is None]
        self.tap(pages.ADD)
        self.aim(hole(1, *covered[2:]))
        self.tap(pages.PREVIOUS)
        self.assertEqual(self.ui.contacts.target, min(adjacent, key=lambda h: abs(covered[3] - h[3])))
        self.assertEqual(g.manual_reading, "5.00 V")

    def test_numbered_wire_rim_follows_its_board_and_leaves_adjacent_hole_available(self):
        self.begin(7)
        g = self.g
        near, far = g.pins["A"], hole(1, 8, 4)
        self.use(board.point(near))
        self.tap(pages.ADD)
        self.use(board.point(far))
        wire = normalized_wire(near, far)
        before = g.snapshot(), len(g.past), g.bits.copy(), g.hints

        for steady in (False, True):
            with self.subTest(reduced_motion=steady):
                g.c.reduced_motion = steady
                tail, center = board.paths(g)[wire][-2:]
                self.move(self.ui.project(center))
                self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=3))
                self.frame(.08)
                self.assertGreater(g.view.zoom, 1.5)
                x, y = center
                dx, dy = (pg.Vector2(center) - tail).normalize() * 10
                self.use(g.view.screen((x + round(dx), y + round(dy))))
                self.assertEqual((g.page, g.selected, g.start), (0, wire, None))
                self.use(board.paths(g)[wire][-1])
                self.assertEqual((g.page, g.selected, g.start), (1, wire, None))
                self.use(board.point(far))
                self.assertEqual((g.page, g.start), (1, far))
                self.key(pg.K_ESCAPE)
                self.assertEqual((g.snapshot(), len(g.past), g.bits, g.hints), before)

    def test_first_and_last_arrows_give_feedback_without_creating_or_recording_an_edit(self):
        g = self.logic()
        self.tap(pages.ADD)
        before = len(g.past)
        self.key(pg.K_PAGEUP)
        self.assertEqual((g.page, g.pages), (0, 2))
        self.key(pg.K_PAGEDOWN, repeat=True)
        self.tap(pages.PREVIOUS)
        self.assertEqual(g.page_edge[:3], (0, 2, -1))
        self.tap(pages.NEXT)
        self.assertIsNone(g.page_edge)
        self.key(pg.K_PAGEDOWN)
        self.assertEqual(g.page_edge[:3], (1, 2, 1))
        self.frame(.65)
        self.frame(.65)
        self.assertIsNone(g.page_edge)
        self.assertEqual((g.page, g.pages, len(g.past)), (1, 2, before))

    def test_marker_moves_independently_of_the_live_board_and_respects_steady_mode(self):
        g = self.logic()
        self.tap(pages.ADD)
        for steady in False, True:
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            self.tap(pages.PREVIOUS)
            self.frame(.045)
            self.assertEqual(g.page, 0)
            marker = g.c.menu.slides["breadboard page"]
            self.assertEqual(marker.target, 0)
            self.assertEqual(marker.value(g.c.animation_time) == 0, steady)
            self.frame(.32)
            self.assertEqual(marker.value(g.c.animation_time), 0)
            self.tap(pages.NEXT)
            self.frame(.32)

    def check_recent(self, disabled):
        g = self.logic()
        self.tap(pages.ADD)
        self.tap(pages.PREVIOUS)
        if disabled:
            self.key(pg.K_2, .015)
        expected = g.snapshot(), g.tips.copy(), g.manual_reading
        self.key(pg.K_b, .015)
        self.use((918, 112), delay=.018)
        self.assertEqual(g.previews[0].reading, "FLOAT" if disabled else "5.00 V")
        self.assertEqual(g.copies[0].probes, tuple(g.tips))
        for key in (pg.K_ESCAPE, pg.K_e, pg.K_RETURN):
            self.key(key, .015)
        replacement = g.snapshot()
        self.assertEqual(g.pages, 1)
        self.key(pg.K_b, .015)
        self.key(pg.K_RETURN, .015)
        self.assertEqual((g.snapshot(), g.tips, g.manual_reading), expected)
        self.key(pg.K_z, .015, mod=pg.KMOD_CTRL)
        self.assertEqual(g.snapshot(), replacement)
        self.key(pg.K_y, .015, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), g.tips, g.manual_reading), expected)
        self.assertEqual("O1" in g.circuit.disabled, disabled)
        self.assertEqual(len(next(m for m in g.level.modules if m.enable).terminals), 4)

    def test_enabled_not_copy_round_trip(self):
        self.check_recent(False)

    def test_disabled_not_copy_round_trip(self):
        self.check_recent(True)
