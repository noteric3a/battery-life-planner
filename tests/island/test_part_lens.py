"""Read a mounted part without claiming a socket or changing the circuit."""

from unittest.mock import patch

from battery_quest.common.wiring import hole
from battery_quest.workbench import dock_tasks, part_lens
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui
from tests.island.test_island import BUILDS, build


class PartCloseUp(BoardWindowFixture):
    def linger(self, index):
        g = self.g
        self.move(self.ui.project(g.view.screen(board.body(g, index).center)))
        self.frame(.03)
        self.assertIsNone(self.ui.diagram)
        self.frame(.27)
        self.assertIsNone(self.ui.diagram)
        self.frame(.32)
        self.assertIsNotNone(self.ui.diagram)
        return self.ui.diagram

    def state(self):
        g = self.g
        return g.snapshot(), g.past[:], g.hints, g.best.copy(), g.drafts.path.read_bytes(), g.view.crop.copy()

    def test_spare_space_only_and_real_pins_still_start_a_wire(self):
        self.begin(1, wired=True)
        g, w = self.g, self.ui
        before = self.state()
        for guide in (False, True):
            if guide:
                self.key(pg.K_F2)
            for i, part in enumerate(g.level.modules):
                with self.subTest(guide=guide, pins=part.pins):
                    box = self.linger(i)
                    frame = w.board_frame()
                    self.assertTrue(frame.contains(box))
                    self.assertGreaterEqual(box.h, 124)
                    self.assertFalse(box.collidepoint(w.cursor))
                    clear = board.guide_clearance(g)
                    for area in (*clear.occupied, *clear.traces):
                        self.assertFalse(ui.board_rect(area, frame).colliderect(box))
                    for pin in part.pins:
                        pos = w.project(board.point(g.pins[pin]))
                        self.assertFalse(box.collidepoint(pos))
                        self.click(pos)
                        self.assertEqual(g.start, g.pins[pin])
                        self.assertIsNone(w.diagram)
                        self.key(pg.K_ESCAPE)
        self.assertEqual(before, self.state())

    def test_covered_click_or_queued_enter_waits_for_the_actual_socket(self):
        self.begin(1)
        w = self.ui
        for guide, key in ((False, pg.K_KP_ENTER), (True, pg.K_RETURN)):
            if guide:
                self.key(pg.K_F2)
            box = self.linger(0)
            h = next(hole(0, x, y) for pos, x, y in board.dots()
                     if box.inflate(-24, -24).collidepoint(w.project(pos)))
            pos = w.project(board.point(h))
            self.move(pos)
            self.press(pos)
            self.release(pos)
            self.assertIsNone(self.g.start)
            self.player.meter_key(pg.K_w)
            self.assertEqual(w.contacts.target, h)
            self.player.meter_key(key)
            self.assertIsNone(self.g.start)
            self.frame()
            self.assertIsNone(w.diagram)
            self.key(key)
            self.assertEqual(self.g.start, h)
            self.key(pg.K_ESCAPE)
            if w.contacts.target:
                self.key(pg.K_w)

    def test_dwell_and_current_across_two_valid_routes_and_faults(self):
        self.begin(1)
        g = self.g
        for plan, alternate, status in (
            (BUILDS[1], False, "Current flowing"),
            ("+ A, K R1, R2 -", True, "Current flowing"),
            ("+ K, A R1, R2 -", True, "Reversed"),
            ("+ K, A R1", False, "Off"),
            ("+ A, K -", False, "Use a resistor"),
            ("+ -", False, "Short"),
        ):
            g.wires = dict.fromkeys(build(g.pins, plan, alternate), "Auto")
            g.update()
            before = self.state()
            with self.subTest(plan=plan), patch.object(part_lens, "lead", wraps=part_lens.lead) as lead:
                box = self.linger(0)
                self.assertEqual(board.lamp_reading(g, g.level.modules[0])[0], status)
                self.assertEqual([call.args[4] for call in lead.call_args_list], [status == "Current flowing"] * 2)
                area = pg.Rect(box.left + 81, box.centery - 1, 70, 12)
                for steady in (False, True):
                    self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                    self.frame(.1)
                    pixels = pg.image.tobytes(g.c.screen.subsurface(area), "RGB")
                    self.frame(.25)
                    changed = pixels != pg.image.tobytes(g.c.screen.subsurface(area), "RGB")
                    self.assertEqual(changed, not steady and status == "Current flowing")
                self.assertEqual(before, self.state())

    def test_dense_circuit_and_proven_logic_reversal_keep_the_signal_badge(self):
        self.begin(8)
        g = self.g
        g.wires = dict.fromkeys(build(g.pins, "A P1, B P2, P K, L R1, R2 -"), "Auto")
        g.update()
        g.bits.update(A=1, B=1)
        lamp = g.circuit.reversed_led
        self.assertEqual(board.lamp_signal(g, lamp), "?")
        self.assertEqual(board.lamp_reading(g, lamp)[0], "Reversed")
        for guide in (False, True):
            if guide:
                self.key(pg.K_F2)
            with patch.object(board, "lamp_badge", wraps=board.lamp_badge) as badge:
                box = self.linger(g.level.modules.index(lamp))
                badge.assert_any_call("?", 2 if guide else 1.5)
            if guide:
                self.assertEqual(box, dock_tasks.CURRENT)
            else:
                self.assertLessEqual(box.bottom, ui.LARGE.top)
                self.assertFalse(box.colliderect(ui.TASKS))
            self.click(box.center)
            self.assertIsNone(self.ui.diagram)
            self.assertIsNone(self.ui.drawer)
            self.assertIsNone(g.start)

    def test_dense_header_keeps_storage_values_and_selector_control(self):
        g = self.g
        for number, area in ((40, (424, 4, 352, 25)), (14, ui.QUICK_EXPLAIN)):
            self.begin(number)
            g.wires = dict.fromkeys(build(g.pins, BUILDS[number]), "Auto")
            g.update()
            self.frame(.8)
            original = pg.image.tobytes(g.c.screen.subsurface(area), "RGB")
            i = next(i for i, p in enumerate(g.level.modules) if p.led)
            box = self.linger(i)
            self.assertLessEqual(box.bottom, ui.LARGE.top)
            self.assertEqual(pg.image.tobytes(g.c.screen.subsurface(area), "RGB"), original)
            if number == 14:
                self.assertFalse(box.colliderect(area))
                self.click(area.center)
                self.assertEqual(g.mode, "selector")

    def test_twin_buoys_keeps_live_warnings_before_check(self):
        self.begin(4)
        g = self.g
        resistor = next(i for i, m in enumerate(g.level.modules) if m.ohms)
        for fault in ("+ -", "+ A1, K1 -"):
            with self.subTest(fault=fault):
                plan = BUILDS[4] + ", " + fault
                g.wires = dict.fromkeys(build(g.pins, plan, alternate=True), "Auto")
                g.update()
                self.assertTrue(g.circuit.short if fault == "+ -" else g.circuit.bare_leds)
                self.assertFalse(g.alert)
                self.move(self.ui.project(board.body(g, resistor).center))
                self.frame(.05)
                warning = g.c.screen.subsurface((128, 29, 648, 35))
                before = pg.image.tobytes(warning, "RGB")
                self.frame(.6)
                self.assertIsNotNone(self.ui.part_lens.target)
                self.assertIsNone(self.ui.diagram)
                self.assertEqual(before, pg.image.tobytes(warning, "RGB"))

    def test_hint_freezes_the_board_without_the_close_up(self):
        self.begin(1)
        box = self.linger(1)
        clean, pos = self.ui.part_lens.backdrop
        self.g.show_hint("Light the pier", ("Look at the lamp.",))
        self.frame()
        visit = self.g.hint_visit
        self.assertEqual(pos, box.topleft)
        self.assertEqual(pg.image.tobytes(visit.board.subsurface(box), "RGB"), pg.image.tobytes(clean, "RGB"))
        self.assertIsNone(self.ui.diagram)

    def test_aim_tools_focus_and_settings_cancel_hover(self):
        self.begin(1)
        self.linger(0)
        self.app.toggle_settings()
        self.frame(1)
        self.move((1000, 600))
        self.app.toggle_settings()
        self.frame(.01)
        self.assertIsNone(self.ui.diagram)
        self.frame(.6)
        self.assertIsNone(self.ui.diagram)
        self.linger(0)
        self.app.event(pg.event.Event(pg.WINDOWLEAVE))
        self.frame(1)
        self.assertIsNone(self.ui.diagram)
        self.linger(1)
        self.key(pg.K_F4)
        self.frame(.8)
        self.assertEqual(self.ui.drawer, "tasks")
        self.assertIsNone(self.ui.diagram)
