"""Exercise board zoom through the same Pygame events as wiring and probing."""

import unittest

import pygame as pg

from battery_quest.common.wiring import hole, strip
from battery_quest.island import island_board as board
from battery_quest.island.island_board import BOARD, block, body, point, target_at, wire_path
from battery_quest.island.island_editor import ROTATE_RESISTOR
from battery_quest.island.island_monitor import AMP_CELLS, STATION_ROWS, divider_cells
from battery_quest.island.island_parts import SHINE, nano_pad
from battery_quest.island.island_view import BoardView
from battery_quest.sandbox.sandbox_library import card
from tests.island import test_campaign as play


class CloseUpTests(unittest.TestCase):
    """Check that zooming preserves the intended board contact."""

    @classmethod
    def setUpClass(cls):
        """Reuse the campaign display for mouse and viewport checks."""
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        """Open a fresh test campaign and reuse its board click helper."""
        self.t = play.CampaignChecks()
        self.addCleanup(self.t.doCleanups)
        self.t.setUp()
        self.click = self.t.click

    def send(self, kind, **attrs):
        """Deliver a synthetic input event through the application dispatcher."""
        self.t.app.event(pg.event.Event(kind, **attrs))

    def move(self, pos, buttons=(0, 0, 0)):
        """Position the pointer with the selected mouse buttons held."""
        self.send(pg.MOUSEMOTION, pos=pos, buttons=buttons, rel=(0, 0))

    def zoom(self, anchor, amount):
        """Scroll over a chosen board position to exercise cursor anchoring."""
        self.move(anchor)
        self.send(pg.MOUSEWHEEL, x=0, y=amount)

    def frame(self, pos, **kwargs):
        """Ask for a close-up at a visible socket, part or campaign card."""
        self.move(pos)
        self.t.app.draw()
        self.send(pg.KEYDOWN, key=pg.K_f, mod=kwargs.pop("mod", 0), **kwargs)
        self.send(pg.KEYUP, key=pg.K_f, mod=0)
        self.t.app.draw()

    def test_echo_readouts_keep_both_sides_of_the_chip_and_the_selected_strip_in_view(self):
        g = self.t.g
        g.begin(25)
        g.place_all()
        self.click(point(g.pins["Z"]))
        for pin, rect in zip(("7", "4", "6", "3", "6"), AMP_CELLS + STATION_ROWS):
            self.frame(rect.center)
            self.assertEqual(board.station_at(g, rect.center).hole, g.pins[pin])
            self.assertTrue(g.view.crop.contains(board.mounted_area(g, g.view.framed)))
            self.assertEqual(g.start, g.pins["Z"])
            _, page, col, row = g.pins[pin]
            for j in range(5):
                h = hole(page, col, row // 5 * 5 + j)
                self.assertTrue(g.view.crop.contains(pg.Rect(point(h), (1, 1)).inflate(14, 14)))
        self.click(AMP_CELLS[1].center)
        self.click(g.view.screen(point(g.pins["4"])))
        self.assertEqual(g.amplifier.negative, "Z")

    def test_resistor_readings_locate_both_ends_and_ignore_the_goal(self):
        g = self.t.g
        for n in (5, 22):
            g.begin(n)
            self.t.place_wires(n)
            cells = divider_cells(g, board.library_bottom(g))
            self.assertEqual(len(cells), 2 if n == 5 else 4)
            for pins, area in cells:
                for pin, dx in zip(pins, (-12, 12)):
                    pos = area.centerx + dx, area.centery
                    self.assertEqual(board.station_at(g, pos).hole, g.pins[pin])
                    self.click(pos)
                    self.assertIn(pin, g.level.modules[g.view.framed].terminals)
            self.assertIsNone(board.station_at(g, STATION_ROWS[1].center))
            self.assertEqual((g.measured, g.hints), (0, 0))

    def test_bridge_readouts_follow_actual_probe_holes_even_if_one_is_open(self):
        g = self.t.g
        g.begin(24)
        self.assertIsNone(board.station_at(g, STATION_ROWS[1].center))
        self.t.place_wires(24)
        self.click((903, 640))
        self.t.meter_key(pg.K_m)
        loose = hole(1, 17, 2)
        self.click(point(loose))
        self.frame((987, 332))
        self.assertEqual((g.page, g.tips), (0, [loose]))
        self.click(g.view.screen(point(g.pins["F1"])))
        self.assertEqual(g.open_tips, (0,))
        self.click(STATION_ROWS[0].center)
        self.assertEqual(g.page, 1)
        self.assertTrue(g.view.crop.collidepoint(point(loose)))
        self.t.meter_key(pg.K_s)
        self.t.meter_key(pg.K_TAB)
        self.frame(STATION_ROWS[0].center)
        self.assertEqual((g.page, g.moving_tip, g.measured), (0, 1, 0))
        self.click((1049, 332))
        self.click(g.view.screen(point(g.pins["F2"])))
        self.assertEqual(g.measured, 1)
        self.assertEqual(g.tips, [g.pins["F1"], g.pins["F2"]])

    def test_mid_wire_close_up_includes_spare_holes_on_either_bank(self):
        g = self.t.g
        g.begin(43)
        g.place_all()
        for chip, rect in board.memory_columns(g, 1):
            pin = g.level.modules[chip].pins[0]
            _, page, col, row = g.pins[pin]
            source = g.pins["A" if pin == "D0" else "B"]
            self.click(point(source))
            self.click((rect.centerx, rect.centery - 9))
            self.assertEqual((g.start, g.view.framed), (source, chip))
            self.assertGreater(g.view.zoom, 2)
            self.assertTrue(g.view.crop.contains(board.mounted_area(g, chip)))
            for slot in range(5):
                h = hole(page, col, row // 5 * 5 + slot)
                self.assertTrue(g.view.crop.contains(pg.Rect(point(h), (1, 1)).inflate(14, 14)))
            spare = hole(page, col, 0 if row < 5 else 9)
            self.click(g.view.screen(point(spare)))
            self.assertIn(play.normalized_wire(source, spare), g.wires)
            self.click((830, 694))

    def test_find_both_inverters_mid_wire_across_boards(self):
        """Cycle between two mounted copies without losing the first end or moving a part."""
        g = self.t.g
        g.begin(31)
        g.place_all()
        self.click(body(g, 2).center)
        self.click((902, 642))
        self.click(block(14).center)
        self.assertEqual(g.slots[2], 14)
        self.click((752, 642))
        old = g.slots.copy(), len(g.past)
        self.click(point(g.pins["A"]))
        card_pos = board.card(g, 1).center
        for i in (1, 2, 1, 2):
            self.click(card_pos)
            self.assertEqual((g.view.framed, g.page), (i, i - 1))
            self.assertTrue(g.view.crop.contains(board.mounted_area(g, i)))
            self.assertEqual((g.start, g.moving), (g.pins["A"], None))
            self.assertEqual((g.slots, len(g.past)), old)
        wire = play.normalized_wire(g.pins["A"], g.pins["F1"])
        dest = g.view.screen(point(g.pins["F1"]))
        self.move(dest)
        self.t.app.draw()
        tip = board.wire_paths(g.level.modules, g.slots, g.page, [wire])[wire][-1]
        rim = g.view.screen((tip[0] + 7, tip[1]))
        self.assertEqual(self.t.surface.get_at(rim), pg.Color(play.GOLD))
        self.assertFalse(g.wires)
        self.click(dest)
        self.assertEqual(board.paths(g)[wire][-1], tip)
        self.click((831, 695))
        self.assertEqual(g.view.crop, BOARD)
        self.assertIsNone(g.view.framed)
        self.click((54, 641))
        self.assertFalse(g.wires)
        self.assertEqual(g.slots, old[0])

    def test_find_meter_preserves_parked_tip_and_pending_move(self):
        """A placed card navigates without lifting a tip or starting a component drag."""
        g = self.t.g
        g.begin(24)
        self.t.place_wires(24)
        old = g.snapshot(), len(g.past)
        self.click((840, 34))
        self.click(point(g.pins["F1"]))
        self.zoom((63, 575), 5)
        self.click(board.card(g, 5).center)
        self.assertTrue(g.view.crop.contains(board.mounted_area(g, 5)))
        self.assertEqual(g.tips, [g.pins["F1"]])
        self.click(g.view.screen(point(g.pins["M"])))
        self.click((662, 641))
        self.click(board.card(g, 4).center)
        self.assertEqual((g.moving_tip, g.tips), (1, [g.pins["F1"], g.pins["M"]]))
        self.click(g.view.screen(point(g.pins["F2"])))
        self.assertEqual(g.tips, [g.pins["F1"], g.pins["F2"]])
        self.assertEqual((g.snapshot(), len(g.past)), old)

    def test_frame_all_four_contacts_from_enable_or_card_and_ignore_modified_shortcuts(self):
        """Include the outside enable pad even when starting at a clipped lower edge."""
        g = self.t.g
        g.begin(50)
        g.c.reduced_motion = True
        g.place_all()
        i = next(i for i, part in enumerate(g.level.modules) if part.enable)
        enable = point(g.pins[g.level.modules[i].enable])
        original = g.snapshot()
        self.frame(enable, mod=pg.KMOD_CTRL)
        self.frame(enable, repeat=True)
        self.assertEqual(g.view.crop, BOARD)
        for pos in (enable, body(g, i).center, board.card(g, i).center):
            self.frame(pos)
            self.assertGreater(g.view.zoom, 2)
            self.assertTrue(g.view.crop.contains(board.mounted_area(g, i)))
            self.assertEqual(g.view.framed, i)
            self.click((831, 695))
        self.assertEqual(g.snapshot(), original)

    def test_sandbox_close_up_leaves_probes_and_a_placement_alone(self):
        """Magnify a mounted resistor and ignore F while holding a library part."""
        s = self.t.open_sandbox()
        self.click((800, 109))
        tips = s.tips.copy()
        self.frame(body(s, 0).center)
        self.assertTrue(s.view.crop.contains(board.mounted_area(s, 0)))
        self.assertGreater(s.view.zoom, 2)
        self.assertEqual(s.tips, tips)
        self.click(card("r680").center)
        crop = s.view.crop.copy()
        self.frame(s.view.screen(body(s, 0).center))
        self.assertEqual(s.view.crop, crop)
        self.assertEqual(s.pending, "r680")
        self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
        self.assertEqual(s.tips, tips)

    def test_cursor_anchor_and_outermost_pixels_stay_inside_board(self):
        """Keep the anchor stable and every sampled edge pixel inside the breadboard."""
        view = BoardView()
        for pos in (BOARD.center, BOARD.topleft, (BOARD.right - 1, BOARD.bottom - 1), point(hole(0, 3, 3))):
            view.cursor = pos
            for steps in (1, 2, 5, 3, -1, -5, -5):
                view.change(steps, pos)
                self.assertTrue(BOARD.contains(view.crop))
                self.assertTrue(view.crop.collidepoint(view.pointer()))
                self.assertLessEqual(pg.Vector2(view.pointer()).distance_to(pos), 2)
            self.assertEqual(view.crop, BOARD)

    def test_chip_legs_land_on_the_labeled_holes_on_both_banks(self):
        """Align chip pins and bodies with physical socket centers across both banks."""
        columns = [point(hole(0, col, 3))[0] for col in range(30)]
        self.assertEqual(columns, [columns[0] + 25 * i for i in range(30)])
        g = self.t.g
        for level in (7, 15, 20, 25):
            g.begin(level)
            g.place_all()
            self.t.app.draw()
            for i, part in enumerate(g.level.modules):
                if not part.is_chip:
                    continue
                rect = body(g, i)
                for pin in part.pins:
                    h = g.pins[pin]
                    x, y = point(h)
                    self.assertEqual(target_at(g, (x, y)), (h, None))
                    self.assertTrue(rect.left < x < rect.right)
                    if part.is_controller:
                        self.assertLessEqual(pg.Vector2((x, y)).distance_to(nano_pad(rect, pin)), 2)
                        self.assertTrue(rect.collidepoint(x, y))
                        continue
                    # Sample the exposed metal between the pin badge and package.
                    lead = y + (15 if y < rect.top else -15)
                    self.assertEqual(self.t.surface.get_at((x, lead)), pg.Color(SHINE), (level, pin))
                if part.label == "Op-amp":
                    self.assertEqual(
                        rect.centery, round((point(g.pins["1"])[1] + point(g.pins["8"])[1]) / 2)
                    )

    def test_zoomed_gate_preview_matches_placement_and_pin_clicks(self):
        """Match a magnified gate preview to its final footprint and clickable pins."""
        s = self.t.open_sandbox()
        for slot, row, key in ((1, 3, "and"), (7, 6, "nand")):
            self.zoom(block(slot).center, 5)
            self.zoom(block(slot).center, 2)
            self.click(card(key).center)
            drop = s.view.screen(block(slot).center)
            self.move(drop)
            self.t.app.draw()
            pins = [hole(0, col, row) for col in (5, 7, 9)]
            direction = 1 if row == 3 else -1
            legs = [s.view.screen((x, y + 15 * direction)) for x, y in map(point, pins)]
            for pos in legs:
                self.assertEqual(self.t.surface.get_at(pos), pg.Color(SHINE))
            self.click(drop)
            self.move((10, 10))
            self.t.app.draw()
            for pos, h in zip(legs, pins):
                self.assertEqual(self.t.surface.get_at(pos), pg.Color(SHINE))
                self.click(s.view.screen(point(h)))
                self.assertEqual(s.start, h)
                self.click(s.view.screen(point(h)), 3)
            self.click((830, 695))

    def test_rotation_reveals_both_resistor_leads_when_zoomed_into_the_rail(self):
        """Keep the rotated preview usable without committing the part or changing undo."""
        s = self.t.open_sandbox()
        anchor = (BOARD.centerx, BOARD.top + 8)
        self.zoom(anchor, 5)
        self.zoom(anchor, 2)
        self.click(card("r330").center)
        part = s.placement_part(s.moving)
        candidates = tuple(board.positions(part, s.page, vertical=True))
        self.assertFalse(any(s.view.crop.collidepoint(block(slot).center) for slot in candidates))
        before = s.snapshot(), len(s.past)

        self.click(ROTATE_RESISTOR.center)
        self.assertTrue(s.vertical_placement)
        self.assertEqual((s.snapshot(), len(s.past)), before)
        visible = []
        for slot in candidates:
            a, b = board.module_holes(part, slot)
            if (
                strip(a) != strip(b)
                and s.view.crop.contains(block(slot))
                and all(s.view.crop.collidepoint(point(h)) for h in (a, b))
            ):
                visible.append(slot)
        self.assertTrue(visible)
        drop = visible[0]
        self.click(s.view.screen(block(drop).center))
        self.assertEqual(s.slots, [drop])

    def test_pan_with_a_loose_wire_and_fit_to_finish(self):
        """Pan with a jumper in progress and complete it after fitting the board."""
        g = self.t.g
        g.begin(1)
        g.place_all()
        p = point(g.pins["A"])
        self.zoom(p, 3)
        self.click(p)
        self.assertEqual(g.start, g.pins["A"])
        before = g.snapshot(), len(g.past)
        for button in (2, 1):
            if button == 1:
                self.send(pg.KEYDOWN, key=pg.K_SPACE, mod=0)
            old = g.view.crop.copy()
            self.send(pg.MOUSEBUTTONDOWN, pos=BOARD.center, button=button)
            self.move((430, 350), (button == 1, button == 2, 0))
            self.send(pg.MOUSEBUTTONUP, pos=(430, 350), button=button)
            self.send(pg.KEYUP, key=pg.K_SPACE, mod=0)
            self.assertNotEqual(old, g.view.crop)
            self.assertEqual((g.snapshot(), len(g.past)), before)
            self.assertEqual(g.start, g.pins["A"])
        self.click((830, 695))
        self.assertEqual(g.view.crop, BOARD)
        self.click(point(g.pins["R2"]))
        self.assertEqual(len(g.wires), 1)

    def test_find_the_tutorial_rail_without_canceling_the_first_end(self):
        """Reveal the guided supply contact without losing the first lead or a star."""
        g = self.t.g
        g.begin(0)
        g.dock.skip_setup()
        p = point(g.pins["R1"])
        self.zoom(p, 5)
        self.click(p)
        rail = point(g.pins["+"])
        self.assertFalse(g.view.crop.collidepoint(rail))
        self.click((840, 111))
        self.assertTrue(g.view.crop.collidepoint(rail))
        self.click(g.view.screen(rail))
        self.assertEqual(len(g.wires), 1)
        self.assertEqual(g.hints, 0)

    def test_zoomed_rail_labels_keep_their_holes_and_recover_from_a_miss(self):
        """Tap through a gap, then click a rail shortcut to finish the first wire."""
        g = self.t.g
        g.begin(0)
        g.dock.skip_setup()
        self.click(point(g.pins["R1"]))
        first = g.start
        self.click(point(hole(0, 5, -2)))
        self.assertEqual(g.start, first)
        self.assertIn("No hole", g.message)
        self.assertTrue(g.indication and not g.wires)
        for row, pad in board.RAIL_PADS.items():
            self.zoom(pad.center, 5)
            h = hole(0, 28, row)
            self.assertTrue(g.view.crop.contains(pad))
            self.assertTrue(g.view.crop.collidepoint(point(h)))
            self.move(g.view.screen(pad.center))
            self.assertEqual(target_at(g, g.pointer), (h, None))
            self.assertFalse(g.alert)
            self.click((830, 695))
        self.click(board.RAIL_PADS[-2].center)
        self.assertIn(play.normalized_wire(first, hole(0, 28, -2)), g.wires)
        self.assertFalse(g.indication)

    def test_scaled_drop_and_reading_survive_zoom_and_focus_loss(self):
        """Retain dropped parts and probe readings across zoom and interrupted gestures."""
        s = self.t.open_sandbox()
        self.click((800, 109))
        self.zoom(block(2).center, 4)
        self.t.app.draw()
        self.send(pg.MOUSEBUTTONDOWN, pos=card("r680").center, button=1)
        self.send(pg.MOUSEBUTTONUP, pos=s.view.screen(block(2).center), button=1)
        self.assertEqual(s.manual_reading, "1.63 V")
        before = s.snapshot(), s.path.read_bytes()
        self.send(pg.MOUSEBUTTONDOWN, pos=BOARD.center, button=2)
        self.send(pg.WINDOWFOCUSLOST)
        self.send(pg.WINDOWFOCUSGAINED)
        old = s.view.crop.copy()
        self.zoom((975, 32), -3)
        self.assertEqual(old, s.view.crop)
        self.click((830, 695))
        for pin in ("T1", "-"):
            anchor = point(s.pins[pin])
            self.zoom(anchor, 4)
            self.click(s.view.screen(anchor))
            self.click((830, 695))
        self.assertEqual(s.manual_reading, "1.63 V")
        self.assertEqual((s.snapshot(), s.path.read_bytes()), before)

    def test_cross_board_badge_and_mouse_only_removal(self):
        """Follow a jumper between boards and exercise mouse-only removal and recovery."""
        s = self.t.open_sandbox()
        self.click((900, 694))
        self.assertGreater(s.view.zoom, 1)
        self.click(s.view.screen(point(hole(0, 14, 2))))
        self.click((903, 641))
        self.assertEqual(s.view.crop, BOARD)
        self.click(point(hole(1, 8, 3)))
        wire = next(iter(s.wires))
        badge = wire_path(wire, 1)[-1]
        self.zoom(badge, 4)
        self.click(s.view.screen(badge))
        self.assertEqual((s.page, s.selected), (0, wire))
        self.click((820, 695))
        self.assertFalse(s.wires)
        self.click((52, 642))
        self.assertIn(wire, s.wires)

    def test_short_outside_the_close_up_is_visible_and_repairable(self):
        """Reveal a fault outside the zoomed region so its jumper can be removed."""
        s = self.t.open_sandbox()
        for pin in ("+", "-"):
            self.click(point(s.pins[pin]))
        self.zoom((870, 514), 5)
        self.assertFalse(s.view.crop.collidepoint(point(s.pins["-"])))
        self.click(play.sandbox_library.RUN.center)
        self.t.app.advance(10)
        self.assertTrue(s.view.crop.collidepoint(s.indication[0]))
        self.assertIn(s.wire_marker, s.wires)
        self.click((820, 695))
        self.assertFalse(s.wires)
        self.assertFalse(s.circuit.short)
