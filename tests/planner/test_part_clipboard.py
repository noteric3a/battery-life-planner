"""Clipboard, camera and early input in the playable Sandbox window."""

from copy import deepcopy

from tests.planner.test_planner_window import PlannerWindowFixture, pg, window
from battery_quest.common.wiring import TOP_PLUS, hole, normalized_wire, pin_end, strip
from battery_quest.workbench.bench_view import SHELL


class PartClipboardChecks(PlannerWindowFixture):
    def ready(self):
        return any(rect == window.PASTE for rect, _ in self.app.canvas.targets)

    def view(self):
        b = self.app.bench
        return b.page, b.camera.crop.copy(), b.camera.zoom, set(b.refs())

    def check_visible(self):
        b = self.app.bench
        for ref in b.refs():
            self.assertTrue(b.camera.crop.contains(b.rect(ref)))
        for end, pad in b.pad_holes.items():
            if end[1] in b.refs():
                self.assertTrue(b.camera.crop.contains(pg.Rect(b.point(pad), (1, 1)).inflate(14, 14)))
        for wire, path in b.routes.items():
            if all(e[0] == "pin" and e[1] in b.refs() for e in wire):
                for pt in path:
                    self.assertTrue(b.camera.crop.collidepoint(pt))

    def pico_pair(self):
        a = self.app
        a.pico_example()
        b = a.bench
        b.layout.paint(normalized_wire(pin_end("P1", "left19"), pin_end("P2", "A")), "Violet")
        b.select(["P1", "P2"])
        self.draw()
        b.zoom(3.5, b.camera.screen(b.rect("P2").center))
        self.draw()
        return b

    def test_paste_button_reveals_both_parts_and_undo_redo_restore_each_view(self):
        a = self.app
        b = self.pico_pair()
        old, before = deepcopy(a.design()), self.view()
        self.assertFalse(self.ready())
        self.key(pg.K_c, pg.KMOD_CTRL)
        self.assertTrue(self.ready())
        self.assertEqual(a.edits.clipboard.summary, "2 parts + 1 wire")
        self.click(window.PASTE.center)
        self.assertEqual(b.page, 1)
        self.assertGreater(b.camera.zoom, 1)
        self.assertLess(b.camera.zoom, 3.5)
        self.check_visible()
        new, after = deepcopy(a.design()), self.view()
        self.assertEqual(b.layout.colors[normalized_wire(pin_end("P3", "left19"), pin_end("P4", "A"))], "Violet")
        self.assertEqual(b.refs(), {"P3", "P4"})
        self.assertFalse(b.refs() & b.nets.powered)
        self.click(window.HISTORY[0].center)
        self.assertEqual((a.design(), self.view()), (old, before))
        self.click(window.HISTORY[1].center)
        self.assertEqual((a.design(), self.view()), (new, after))
        self.check_visible()

    def test_single_led_preserves_zoom_and_avoids_energized_and_free_jumper_strips(self):
        a, b = self.app, self.app.bench
        b.layout.positions[a.place_part("Kingbright WP7113ID")] = (0, 3, 2)
        b.layout.wires.add(normalized_wire(pin_end("P1", "A"), hole(0, 3, TOP_PLUS)))
        b.layout.wires.add(normalized_wire(hole(0, 2, 4), hole(0, 5, 1)))
        b.select(["P1"])
        b.refresh()
        b.zoom(3.5, b.camera.screen(b.rect("P1").center))
        self.draw()
        initial = self.view()
        self.key(pg.K_c, pg.KMOD_CTRL)
        self.key(pg.K_v, pg.KMOD_CTRL, .04)
        self.assertTrue(window.PASTE.collidepoint(a.canvas.press_point))
        self.assertEqual(b.motion.pasted, ("P2",))
        self.assertEqual(b.camera.zoom, 3.5)
        self.assertEqual(b.page, 0)
        occupied = {strip(hole(0, i, 0)) for i in (2, 3, 4, 5)}
        self.assertTrue(occupied.isdisjoint(strip(p) for e, p in b.pad_holes.items() if e[1] == "P2"))
        self.assertFalse(b.hover_end)
        self.check_visible()
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(self.view(), initial)
        self.assertFalse(a.bench.motion.pasted)

    def test_wide_copy_on_an_extended_page_and_repeated_paste_keep_the_rotated_group(self):
        a, b = self.app, self.app.bench
        b.layout.widths[0] = 90
        b.layout.positions[a.place_part("Raspberry Pi Pico")] = (0, 2, 2)
        b.layout.positions[a.place_part("330 Ω resistor")] = (0, 84, 1)
        b.layout.turns["P2"] = 1
        b.layout.wires.add(normalized_wire(pin_end("P1", "left19"), pin_end("P2", "1")))
        b.select(["P1", "P2"])
        b.refresh()
        b.zoom(3.5)
        self.draw()
        self.key(pg.K_c, pg.KMOD_CTRL)
        for i in (1, 2):
            self.key(pg.K_v, pg.KMOD_CTRL)
            self.assertEqual(b.page, i)
            self.assertEqual(b.layout.columns(i), 90)
            first, last = sorted(b.refs())
            self.assertEqual(b.layout.turns[last], 1)
            self.assertEqual(b.layout.positions[last][1] - b.layout.positions[first][1], 82)
            self.check_visible()
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(len(a.bench.panels), 2)
        self.check_visible()

    def test_paste_keeps_a_shared_strip_together_across_the_center_gap(self):
        a, b = self.app, self.app.bench
        for row in (0, 4):
            b.layout.positions[a.place_part("Kingbright WP7113ID")] = (0, 7, row)
        b.select(["P1", "P2"])
        b.refresh()
        self.draw()
        self.key(pg.K_c, pg.KMOD_CTRL)
        clip = a.edits.clipboard
        self.assertIsNone(clip.shifted(3))
        self.assertIsNotNone(clip.shifted(7))
        self.key(pg.K_v, pg.KMOD_CTRL)
        for pin in ("A", "K"):
            src, copied, last = (b.nets.root(pin_end(ref, pin)) for ref in ("P1", "P3", "P4"))
            self.assertEqual(copied, last)
            self.assertNotEqual(src, copied)

    def test_wired_branch_has_a_clear_lane_and_the_box_does_not_leave_a_tooltip(self):
        a, b = self.app, self.app.bench
        for col, label in ((3, "Kingbright WP7113ID"), (14, "Green LED · WP7113GD")):
            b.layout.positions[a.place_part(label)] = (0, col, 2)
        for pin in ("A", "K"):
            b.layout.wires.add(normalized_wire(pin_end("P1", pin), pin_end("P2", pin)))
        b.refresh()
        self.draw()
        start, stop = (self.point(h) for h in (hole(0, 1, 1), hole(0, 17, 3)))
        self.send(pg.MOUSEBUTTONDOWN, pos=start, button=1)
        self.move(stop)
        self.draw()
        self.assertFalse(b.hover_end)
        self.send(pg.MOUSEBUTTONUP, pos=stop, button=1)
        self.key(pg.K_c, pg.KMOD_CTRL)
        self.assertEqual(b.refs(), {"P1", "P2"})
        self.assertFalse(b.contact_label)
        self.click(window.PASTE.center)
        self.assertEqual(b.refs(), {"P3", "P4"})
        first = b.rect("P1").union(b.rect("P2"))
        copy = b.rect("P3").union(b.rect("P4"))
        self.assertFalse(first.inflate(20, 20).colliderect(copy))
        self.assertEqual(first.centerx, copy.centerx)
        for wire, path in b.routes.items():
            if wire[0][0] != "pin":
                continue
            other = first if wire[0][1] in b.refs() else copy
            for p, q in zip(path, path[1:]):
                self.assertFalse(other.clipline(p, q))

    def test_no_clipboard_button_over_aim_or_wire_and_no_paste_through_the_toolbar(self):
        a = self.app
        b = self.pico_pair()
        self.key(pg.K_c, pg.KMOD_CTRL)
        self.key(pg.K_w)
        self.assertFalse(self.ready())
        self.key(pg.K_ESCAPE)
        self.assertTrue(self.ready())
        self.key(pg.K_F2)
        self.assertFalse(self.ready())
        self.click(self.point(b.end_hole(pin_end("P2", "K"))))
        pending = b.pending
        self.assertIsNotNone(pending)
        depth = len(a.edits.past)
        original = deepcopy(a.design())
        self.click(window.ui.edit_rect(5).center)
        self.assertEqual((a.design(), len(a.edits.past), b.pending), (original, depth, pending))
        self.assertIn("Esc", a.notice)
        self.key(pg.K_ESCAPE)
        self.click(window.ui.edit_rect(5).center)
        self.assertEqual(len(a.board), 4)
        self.check_visible()

    def test_first_visible_card_accepts_click_and_drag_during_docking(self):
        a, b = self.app, self.app.bench
        self.key(pg.K_F2, dt=.012)
        pos = window.ui.card_rect(0).center
        self.assertTrue(b.camera.frame.collidepoint(pos))
        self.assertEqual(b.viewport, SHELL)
        self.click(pos)
        self.assertEqual(b.armed, "Raspberry Pi Pico")
        self.assertFalse(b.pending)
        self.assertFalse(a.planner.panels)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_F2, dt=.006)
        pos = window.ui.card_rect(4).center
        self.move(pos)
        self.send(pg.MOUSEBUTTONDOWN, pos=pos, button=1)
        self.draw(.012)
        self.assertEqual(b.camera.frame, SHELL)
        self.assertTrue(b.drag)
        x, y = self.point(hole(0, 8, 2))
        self.move((x + 10, y))
        self.send(pg.MOUSEBUTTONUP, pos=(x + 10, y), button=1)
        self.draw()
        self.assertEqual(b.layout.positions, {"P1": (0, 8, 2)})
        self.assertFalse(b.drag or b.pending or b.armed)

    def test_clipboard_and_landing_are_animated_or_steady_without_delaying_paste(self):
        for still in (False, True):
            a = self.app
            a.create_board()
            a.canvas.reduced_motion = a.settings["reduced_motion"] = still
            b = self.pico_pair()
            for key in (pg.K_c, pg.K_v):
                self.send(pg.KEYDOWN, key=key, mod=pg.KMOD_CTRL)
                if key == pg.K_v:
                    self.assertEqual(b.refs(), {"P3", "P4"})
                    x, y = b.camera.screen(b.rect("P3").midtop)
                    region = pg.Rect(x - 30, y - 52, 60, 50)
                else:
                    region = window.CLIP
                seen = set()
                for _ in range(18):
                    self.draw(.025)
                    seen.add(pg.image.tobytes(self.screen.subsurface(region), "RGB"))
                self.assertEqual(len(seen) == 1, still)
            self.assertFalse(b.motion.pasted)
            self.check_visible()
