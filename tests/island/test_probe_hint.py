"""An open hand probe can ask for a free, isolated experiment at its own hole."""

from unittest.mock import patch

from battery_quest.common.wiring import LOWER_PLUS, TOP_MINUS, TOP_PLUS, hole, normalized_wire
from battery_quest.island import probe_hint as hint, rail_closeup
from battery_quest.island.island_gauges import measurement
from battery_quest.island.island_hint import EXPLAIN, STRIP_ZOOM
from battery_quest.island.island_troubleshooting import explain_label, review_target
from tests.island.test_board_workspace import BUILDS, BoardWindowFixture, board, build, pg


class ProbeGuideChecks(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(pg.display, "get_window_size", return_value=(640, 480)))

    def test_open_badge_never_covers_the_pulsing_socket_on_a_crowded_board(self):
        self.begin(24)
        c = self.g.c
        elapsed = .196  # Largest radius.
        reference = pg.Surface((64, 64))
        with patch.object(c, "screen", reference):
            rail_closeup.marker(c, (32, 32), elapsed)

        def rim(surface):
            return pg.mask.from_threshold(surface, pg.Color("#ff643d"), (1, 1, 1, 255)).count()

        self.assertGreater(rim(reference), 0)
        for size in ((356, 178), (462, 204), (308, 252), (356, 232)):
            for col in (0, 4, 6, 28):
                detail = hint.RowDetail(self.g, hole(0, col, LOWER_PLUS), open_probe=hint.PROBES[1])
                detail.box = pg.Rect((0, 0), size)
                detail.draw(c, elapsed)
                self.assertEqual(rim(c.screen.subsurface(detail.box)), rim(reference), (size, col))

    def state(self, *, allow_pan=False):
        g = self.g
        return (g.snapshot(), tuple(g.tips), g.manual_reading, g.open_tips, g.measured, g.probe_index,
                g.hints, g.shown_hint, g.hint_page, g.past[:], g.future[:], g.best.copy(),
                g.page, g.view.zoom if allow_pan else g.view.crop.copy(), g.drafts.path.read_bytes())

    def zoom_at(self, corner):
        self.move(corner)
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=4))
        self.frame()

    def assert_open_picture(self, visit, target, index):
        picture = visit.illustration.detail
        self.assertEqual(visit.page, 2)
        self.assertEqual((picture.target, picture.open_probe), (target, hint.PROBES[index]))
        self.assertIn(picture.box, visit.pointing_area.traces)
        self.assertFalse(picture.box.collidepoint(visit.focus[0]))
        self.assertLess(picture.box.collidelist(visit.illustration.rings), 0)
        with patch.object(rail_closeup, "center", wraps=rail_closeup.center) as paint:
            self.frame(.55)
        labels = [call.args[1] for call in paint.call_args_list]
        name, _, sign = hint.PROBES[index]
        self.assertIn(f"{name} {sign}", labels)
        self.assertIn("OPEN", labels)
        self.assertNotIn("0.00 V", labels)

    def test_find_black_releases_aim_and_does_not_start_a_new_pair(self):
        self.begin(22, True)
        g = self.g
        self.key(pg.K_m)
        black = hole(0, 29, 8)
        for tip in (g.pins["M"], black):
            self.use(board.point(tip))
        self.zoom_at(self.ui.board_frame().inflate(-46, -46).topleft)
        self.key(pg.K_w)
        self.assertIsNotNone(self.ui.contacts.target)
        self.assertEqual(explain_label(g), "Find black")
        self.assertIsNone(hint.open_contact(g))
        before = self.state(allow_pan=True)
        for key in (pg.K_h, pg.K_RETURN, pg.K_TAB, pg.K_s, pg.K_h):
            self.player.meter_key(key)
        self.frame(.6)
        self.assertIsNone(self.ui.contacts.target)
        self.assertIsNone(g.hint_visit)
        self.assertIsNone(g.moving_tip)
        self.assertEqual((hint.open_contact(g), explain_label(g)), (black, "Explain"))
        self.key(pg.K_h, .86)
        self.assertEqual((g.hint_visit.target, g.hint_visit.illustration.index), (black, 1))
        self.key(pg.K_ESCAPE, .8)
        self.assertEqual(self.state(allow_pan=True), before)
        self.key(pg.K_TAB)
        self.assertEqual(g.moving_tip, 1)
        self.assertIsNone(review_target(g))

    def test_find_red_from_tasks_preserves_the_open_rail_at_current_zoom(self):
        self.begin(5)
        g = self.g
        g.c.reduced_motion = True
        self.key(pg.K_F2)
        self.key(pg.K_m)
        target = hole(0, 8, LOWER_PLUS)
        self.use(board.point(target))
        self.zoom_at(self.ui.board_frame().inflate(-46, -46).topright)
        self.key(pg.K_F4)
        self.assertEqual(explain_label(g), "Find red")
        zoom = g.view.zoom
        self.use(EXPLAIN.center)
        self.assertIsNone(self.ui.drawer)
        self.assertIsNone(g.hint_visit)
        self.assertEqual((hint.open_contact(g), g.view.zoom), (target, zoom))
        self.assertIsNone(g.motion.destination)
        self.use(EXPLAIN.center)
        self.assertEqual((g.hint_visit.target, g.hint_visit.paid), (target, False))
        self.assertEqual((g.tips, g.red_open, g.hints), ([target], True, 0))

    def test_closeup_includes_the_entire_socket_at_the_camera_edge(self):
        self.begin(22)
        g = self.g
        g.wires = dict.fromkeys(build(g.pins, BUILDS[22]), "Auto")
        g.update()
        self.frame()
        self.key(pg.K_m)
        loose = hole(0, 29, 8)
        for tip in (g.pins["M"], loose):
            self.use(board.point(tip))
        x, y = board.point(loose)
        g.view.change(4)
        g.view.crop.bottomright = x + 4, y + 4
        self.frame()
        before = self.state()
        # Include the black probe's outline, most of which is beyond the crop.
        area = pg.Rect(x - 14, y - 14, 29, 29)
        self.assertFalse(g.view.crop.contains(area))
        expected = pg.transform.scale_by(g.hint_board(crop=area), 3)
        self.key(pg.K_h, .85)
        visit = g.hint_visit
        self.assertEqual(visit.target, loose)
        self.key(pg.K_RETURN)
        self.player.meter_key(pg.K_RETURN)
        self.player.meter_key(pg.K_z)
        self.frame(.025)
        self.assertFalse(visit.zoomed)
        self.assertFalse(visit.settled)
        # The Zoom button works as soon as it appears, even as the words slide in.
        self.click(STRIP_ZOOM.center)
        zoom = visit.zoom_view
        self.assertTrue(visit.zoomed)
        actual = zoom.photo.subsurface(expected.get_rect(center=zoom.focus))
        self.assertEqual(pg.image.tobytes(actual, "RGB"), pg.image.tobytes(expected, "RGB"))
        self.click(visit.controls[2].center, .8)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.state(), before)

    def test_two_open_tips_prefer_visible_black_over_hidden_red(self):
        self.begin(5)
        g = self.g
        self.key(pg.K_m)
        red, black = hole(0, 29, 8), hole(0, 1, 1)
        for tip in (red, black):
            self.use(board.point(tip))
        self.assertEqual(g.open_tips, (0, 1))
        self.zoom_at(self.ui.board_frame().inflate(-46, -46).topleft)
        self.assertEqual((review_target(g), explain_label(g)), (black, "Explain"))
        self.key(pg.K_h, .82)
        self.assertEqual(g.hint_visit.target, black)
        self.key(pg.K_ESCAPE, .8)
        g.view.reveal(board.point(hole(0, 15, 9)))
        self.frame()
        self.assertEqual((review_target(g), explain_label(g)), (red, "Find red"))
        self.assertIsNone(hint.open_contact(g))
        self.key(pg.K_h)
        self.assertEqual((hint.open_contact(g), g.tips), (red, [red, black]))

    def test_queued_find_cannot_follow_an_old_color_lifted_or_cleared_tip(self):
        self.begin(22, True)
        g = self.g
        self.key(pg.K_m)
        loose = hole(0, 29, 8)
        for tip in (g.pins["M"], loose):
            self.use(board.point(tip))
        self.zoom_at(self.ui.board_frame().inflate(-46, -46).topleft)
        crop = g.view.crop.copy()
        for command in (pg.K_s, pg.K_TAB, pg.K_BACKSPACE):
            self.assertEqual(review_target(g), loose)
            self.player.meter_key(command)
            self.player.meter_key(pg.K_h)
            self.frame()
            self.assertEqual(g.view.crop, crop)
            self.assertIsNone(g.hint_visit)
            if command == pg.K_s:
                self.assertEqual(explain_label(g), "Find red")
            else:
                self.assertIsNone(review_target(g))
            if command == pg.K_TAB:
                self.key(pg.K_ESCAPE)

    def test_black_tip_practice_is_separate_then_finish_with_two_real_routes(self):
        for alternate in (False, True):
            self.begin(22)
            g = self.g
            g.c.reduced_motion = alternate
            g.wires = dict.fromkeys(build(g.pins, BUILDS[22], alternate=alternate), "Auto")
            g.update()
            self.frame()
            self.assertFalse(g.circuit.error)
            self.key(pg.K_m)
            red, loose = g.pins["M"], hole(0, 29, 8)
            self.use(board.point(red))
            self.use(board.point(loose))
            self.assertEqual(measurement(g)[2], "OPEN")
            before = self.state()
            self.use(EXPLAIN.center, delay=.85)
            visit = g.hint_visit
            demo = visit.illustration
            self.assertIsInstance(demo, hint.ProbeGuide)
            self.assertEqual(visit.target, loose)
            self.assertIn("Black", visit.current_line)
            self.assertIsNone(demo.signal)
            self.player.meter_key(pg.K_RETURN)
            self.player.meter_key(pg.K_2)  # practice is not visible yet
            self.frame(25)
            self.assertEqual((visit.page, demo.choice), (1, 2))
            self.key(pg.K_1, repeat=True)
            self.key(pg.K_2, mod=pg.KMOD_CTRL)
            self.click(hint.CONTROLS[0].center, button=3)
            self.assertIsNone(demo.signal)
            self.click(hint.CONTACTS[0].center, delay=.12)
            self.assertEqual(demo.signal, (-5, 0))
            self.assertEqual(demo.tip(g.c) == hint.socket(hint.ENDS[0]), alternate)
            self.frame(.35)
            self.assertEqual(demo.tip(g.c), hint.socket(hint.ENDS[0]))
            self.assertIn("lower", visit.current_line)
            self.key(pg.K_KP2)
            self.assertEqual(demo.signal, (0, 0))
            self.assertIn("zero", visit.current_line)
            self.click(hint.CONTROLS[2].center)
            self.assertIsNone(demo.signal)
            self.click(visit.controls[2].center)
            self.assertTrue(demo.rings)
            self.assertIn("Move black", visit.current_line)
            self.assertIn("F30 to J30", visit.current_line)
            self.assertEqual((demo.detail.target, demo.detail.open_probe), (loose, hint.PROBES[1]))
            # The example can read zero. The magnified board still has an OPEN black tip.
            self.click(STRIP_ZOOM.center)
            self.assertTrue(visit.zoomed)
            with patch.object(rail_closeup, "center", wraps=rail_closeup.center) as paint:
                self.frame(.6)
            labels = [call.args[1] for call in paint.call_args_list]
            self.assertIn("Black −", labels)
            self.assertIn("OPEN", labels)
            self.assertNotIn("0.00 V", labels)
            self.assertEqual(self.state(), before)
            self.key(pg.K_LEFT)
            self.assertFalse(visit.zoomed)
            self.assertEqual(visit.page, 1)
            self.key(pg.K_ESCAPE, .8)
            self.assertEqual(self.state(), before)
            # On the busy divider, Guide always has room for the cutaway.
            self.key(pg.K_F2)
            self.key(pg.K_h, .86)
            self.key(pg.K_RETURN)
            self.key(pg.K_2)
            self.assertEqual(g.hint_visit.illustration.signal, (0, 0))
            self.key(pg.K_RETURN)
            self.assert_open_picture(g.hint_visit, loose, 1)
            self.key(pg.K_ESCAPE, .8)
            self.key(pg.K_F2)
            self.assertEqual(self.state(), before)
            self.key(pg.K_TAB)
            self.assertIsNone(hint.open_contact(g))
            self.key(pg.K_h)
            self.assertIsNone(g.hint_visit)
            self.assertEqual(g.moving_tip, 1)
            supply = hole(0, 8, TOP_PLUS) if alternate else g.pins["+"]
            self.use(board.point(supply))
            self.assertEqual((g.tips, g.measured, g.hints), ([red, supply], 1, 0))
            self.assertEqual(measurement(g)[2], "-4.00 V")
            self.assertIsNone(self.ui.project(EXPLAIN.center))
            self.key(pg.K_m)

    def test_lone_red_and_same_unpowered_rail_in_docked_half_tide(self):
        self.begin(5)
        g = self.g
        g.hint()
        self.frame(.86)
        self.key(pg.K_ESCAPE, .72)
        self.key(pg.K_F2, .8)
        self.key(pg.K_m)
        first = hole(0, 8, LOWER_PLUS)
        self.use(board.point(first))
        self.assertTrue(g.red_open)
        before = self.state()
        self.use(EXPLAIN.center, delay=.86)
        visit = g.hint_visit
        self.assertEqual(visit.target, first)
        self.assertIn("bottom +", visit.current_line)
        self.key(pg.K_RETURN)
        self.key(pg.K_1)
        self.assertEqual(visit.illustration.signal, (5, 0))
        self.assertIn("higher", visit.current_line)
        self.key(pg.K_RETURN)
        self.assertIn("Clear tips", visit.current_line)
        self.assert_open_picture(visit, first, 0)
        self.key(pg.K_RETURN, .75)
        self.assertEqual(self.state(), before)
        self.use(board.point(hole(0, 7, LOWER_PLUS)))
        self.assertEqual(g.open_tips, (0, 1))
        self.key(pg.K_h, .86)
        self.assertIn("share a strip", g.hint_visit.current_line)
        self.key(pg.K_RETURN)
        self.key(pg.K_2)
        self.key(pg.K_RETURN)
        self.assert_open_picture(g.hint_visit, first, 0)
        self.key(pg.K_ESCAPE, .8)
        self.assertEqual((g.hints, g.shown_hint), (1, 1))

    def test_drawer_waits_for_paint_and_radio_help_names_the_open_tip(self):
        self.begin(23, True)
        g = self.g
        self.key(pg.K_m)
        self.use(board.point(g.pins["M"]))
        self.use(board.point(hole(0, 29, 9)))
        self.assertIn("Black", g.meter_instruction().text)
        self.assertIn("Return to lab meter", g.meter_instruction().text)
        for steady in (False, True):
            g.c.reduced_motion = steady
            self.player.meter_key(pg.K_F4)
            self.player.meter_key(pg.K_h)
            self.assertEqual(self.ui.drawer, "tasks")
            for _ in range(8):
                if self.ui.menu_keys.focus == EXPLAIN:
                    break
                self.player.meter_key(pg.K_TAB)
            self.assertEqual(self.ui.menu_keys.focus, EXPLAIN)
            self.player.meter_key(pg.K_RETURN)
            self.assertIsNone(g.hint_visit)
            self.frame(.6)
            if steady:
                self.key(pg.K_RETURN, .82)
            else:
                self.use(EXPLAIN.center, delay=.82)
            self.assertIn("wave", g.hint_visit.lines[-1])
            self.key(pg.K_ESCAPE, .78)
            self.assertEqual(g.measured, 0)
        self.key(pg.K_m)
        self.key(pg.K_UP)
        self.assertEqual(g.measured, 1)

    def test_swap_before_paint_cannot_explain_the_wrong_color(self):
        self.begin(22, True)
        g = self.g
        self.key(pg.K_m)
        self.use(board.point(g.pins["M"]))
        loose = hole(0, 29, 9)
        self.use(board.point(loose))
        self.player.meter_key(pg.K_s)
        self.player.meter_key(pg.K_h)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(hint.open_contact(g), loose)
        self.frame(.55)
        self.key(pg.K_h, .73)
        self.assertEqual(g.hint_visit.target, loose)
        self.assertIn("Red", g.hint_visit.current_line)

    def test_switch_board_before_paint_cannot_point_into_the_previous_board(self):
        self.begin(22, True)
        g = self.g
        g.pages = 2
        self.key(pg.K_m)
        first, second = hole(0, 29, 8), hole(1, 4, TOP_MINUS)
        g.touch_meter(first)
        g.touch_meter(second)
        self.frame()
        self.assertEqual(hint.open_contact(g), first)
        self.player.meter_key(pg.K_PAGEDOWN)
        self.assertEqual(hint.open_contact(g), second)
        self.player.meter_key(pg.K_h)
        self.assertIsNone(g.hint_visit)
        self.frame(.65)
        self.key(pg.K_h, .75)
        self.assertEqual(g.hint_visit.target, second)
        self.assertEqual(g.hint_visit.illustration.index, 1)

    def test_hidden_probes_zero_and_short_do_not_offer_open_help(self):
        self.begin(24, True)
        g = self.g
        g.pages = 2
        self.key(pg.K_m)
        red = hole(1, 2, TOP_MINUS)
        g.touch_meter(red)
        g.touch_meter(g.pins["-"])
        self.frame()
        self.assertEqual(g.open_tips, (0,))
        self.assertIsNone(hint.open_contact(g))
        self.assertIsNone(review_target(g))
        g.set_page(1)
        self.frame()
        self.key(pg.K_h, .82)
        self.assertEqual(g.hint_visit.target, red)
        self.key(pg.K_ESCAPE, .8)
        g.view.change(4, board.BOARD.bottomright)
        self.frame()
        self.assertFalse(g.view.crop.collidepoint(board.point(red)))
        self.assertIsNone(hint.open_contact(g))
        g.set_page(0)
        g.touch_meter(g.pins["F2"])
        g.touch_meter(g.pins["F1"])
        self.frame()
        self.assertEqual(measurement(g)[2], "0.00 V")
        self.assertTrue(g.ready)
        self.assertIsNone(hint.open_contact(g))
        self.assertIsNone(review_target(g))
        g.touch_meter(hole(0, 29, 9))
        g.touch_meter(g.pins["-"])
        self.frame()
        self.assertEqual(hint.open_contact(g), g.tips[0])
        g.wires[normalized_wire(g.pins["+"], g.pins["-"])] = "Auto"
        g.update()
        self.frame()
        self.assertTrue(g.circuit.short)
        self.assertIsNone(hint.open_contact(g))
        self.assertIsNone(review_target(g))
