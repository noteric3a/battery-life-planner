"""Free short coaching uses the real sources and an isolated jumper."""

from unittest import TestCase

from battery_quest.common.console import INK
from battery_quest.common.wiring import (
    LOWER_MINUS, LOWER_PLUS, TOP_MINUS, TOP_PLUS, WIRE_COLORS, hole, normalized_wire, strip,
)
from battery_quest.island import board_pages, island_hint, rail_practice, short_hint as hint
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_drafts import valid_slots
from battery_quest.island.island_troubleshooting import checked_contact
from battery_quest.island.strip_guide import ContactPhoto
from tests.island.test_board_workspace import ALL_LEVELS, BUILDS, BoardWindowFixture, board, build, pg


class ShortSources(TestCase):
    def test_capture_the_pair_that_caused_the_conflict(self):
        for n, plan, pair in (
            (1, "+ -", ("+", "-")),
            (3, "+ S1, S2 -", ("+", "-")),
            (8, "A B", ("A", "B")),
            (8, "+ A B", ("+", "A")),
            (14, BUILDS[14] + ", P T", ("P", "T")),
            (25, "- Z", ("-", "Z")),
            (25, "6 Z", ("Z", "6")),
            (44, "Q0 Q1", ("Q1", "Q0")),
        ):
            level = ALL_LEVELS[n]
            pins = pin_holes(level, range(len(level.modules)))
            for spare in (False, True):
                with self.subTest(n=n, plan=plan, spare=spare):
                    wires = build(pins, plan, alternate=spare)
                    circuit = Circuit(level, pins, wires)
                    self.assertTrue(circuit.short)
                    self.assertEqual(circuit.short_drivers, pair)
                    if n == 3:
                        self.assertIsNone(Circuit(level, pins, wires, switch_open=True).short_drivers)
                    valid = build(pins, BUILDS[n], alternate=spare)
                    self.assertIsNone(Circuit(level, pins, valid).short_drivers)

    def test_unpowered_pins_are_not_sources(self):
        level = ALL_LEVELS[8]
        pins = pin_holes(level, range(len(level.modules)))
        wires = build(pins, "A B P", power_buttons=False, power_gates=False)
        circuit = Circuit(level, pins, wires)
        self.assertTrue(circuit.error)
        self.assertFalse(circuit.short)
        self.assertIsNone(circuit.short_drivers)


class ShortWalk(BoardWindowFixture):
    def state(self):
        g = self.g
        return (g.snapshot(), g.bits.copy(), g.stage, g.hints, g.best.copy(), g.past[:], g.future[:],
                g.page, g.view.crop.copy(), g.marked_wire, g.indication, g.drafts.path.read_bytes())

    def link(self, a, b):
        for h in (a, b):
            self.use(board.point(h), delay=.06)
        self.assertIn(normalized_wire(a, b), self.g.wires)

    def explain(self):
        g = self.g
        target = checked_contact(g)
        self.assertIsNotNone(target)
        before = self.state()
        self.key(pg.K_h, .85)
        visit = g.hint_visit
        self.assertEqual(visit.target, target)
        self.assertFalse(visit.paid)
        self.assertIsInstance(visit.illustration, hint.ShortPractice)
        return visit, before

    def test_lens_matches_the_chosen_color_and_either_end_of_a_direct_wire(self):
        self.begin(1, wired=True)
        g = self.g
        self.key(pg.K_c)
        self.key(pg.K_6)
        # Leftmost first in the saved pair, positive first in the picture.
        positive, negative = hole(0, 27, TOP_PLUS), hole(0, 3, TOP_MINUS)
        self.link(positive, negative)
        self.key(pg.K_RETURN)
        seen = set()
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            visit, before = self.explain()
            self.key(pg.K_RETURN)
            self.key(pg.K_3)
            self.key(pg.K_RETURN)
            detail = visit.illustration.closeup
            self.assertEqual(detail.ends, (positive, negative))
            self.assertEqual(detail.ends[detail.focus], visit.target)
            self.assertEqual(detail.marks[detail.focus], visit.focus[0])
            self.assertEqual(detail.color, WIRE_COLORS["Violet"])
            seen.add(visit.target)
            self.assertIn(detail.box, visit.pointing_area.traces)
            self.assertFalse(detail.box.colliderect(visit.bubble))
            self.assertLess(detail.box.collidelist(visit.pointing_area.occupied), 0)
            a, b = detail.contacts()
            self.assertGreater(a[0], b[0])
            self.assertLess(a[1], b[1])
            frames = set()
            for _ in range(6):
                self.frame(.09)
                screen = g.c.screen
                frames.add(pg.image.tobytes(screen.subsurface(detail.box), "RGB"))
                for x, y in (a, b):
                    self.assertEqual(screen.get_at((x + 8, y)), pg.Color(detail.color))
            self.assertEqual(len(frames) == 1, steady)
            self.click(a)
            self.assertEqual(visit.page, 2)
            self.key(pg.K_z)
            self.assertTrue(visit.zoomed)
            large = visit.zoom_view
            self.assertEqual((large.detail.color, large.detail.focus), (detail.color, detail.focus))
            self.assertEqual(large.detail.ends[large.detail.focus], visit.target)
            self.assertIn(detail.box, visit.pointing_area.traces)
            first = pg.image.tobytes(large.diagram, "RGB")
            self.frame(.25)
            self.assertEqual(first == pg.image.tobytes(large.diagram, "RGB"), steady)
            self.key(pg.K_TAB)
            self.assertEqual(large.detail.color, detail.color)
            self.assertEqual(large.detail.focus, 1 - detail.focus)
            self.assertIn("Which two rows", visit.current_line)
            self.assertEqual(detail.ends[detail.focus], visit.target)
            self.click(island_hint.STRIP_ZOOM.center)
            self.assertFalse(visit.zoomed)
            self.assertEqual(visit.current_line, visit.lines[-1])
            self.key(pg.K_LEFT)
            self.assertEqual(visit.illustration.found, {2})
            self.key(pg.K_ESCAPE, .8)
            self.assertEqual(self.state(), before)
            self.key(pg.K_TAB)
        self.assertEqual(seen, {positive, negative})
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(g.is_lit("A"))

    def test_power_row_practice_uses_the_real_gap_and_an_isolated_pair_of_markers(self):
        self.begin(1, wired=True)
        g = self.g
        self.link(hole(0, 3, TOP_MINUS), hole(0, 8, TOP_PLUS))
        self.key(pg.K_RETURN)
        visit, before = self.explain()
        practice = visit.illustration
        self.player.meter_key(pg.K_RETURN)
        self.player.meter_key(pg.K_2)
        self.frame()
        self.assertEqual((visit.page, practice.choice, practice.found), (1, 0, set()))
        self.assertEqual(practice.fixed, hole(0, 4, TOP_PLUS))
        self.assertIn("star", visit.current_line)
        gap = hole(0, 5, TOP_PLUS)
        self.assertNotIn(gap, board.CONTACTS)
        level = ALL_LEVELS[1]
        pins = pin_holes(level, (None, None))
        for i, row in ((1, TOP_MINUS), (0, TOP_PLUS), (2, 0)):
            h = hole(0, 6, row)
            self.assertIn(h, board.CONTACTS)
            self.assertEqual(practice.ends[i], h)
            rect = practice.contacts[i]
            self.assertEqual(rect.center, rail_practice.socket(h))
            self.assertFalse(any(rect.colliderect(other) for other in practice.contacts if other is not rect))
            if i == 1:
                self.click(rect.center, delay=.12)
                self.assertNotIn(practice.tip(g.c), [r.center for r in practice.contacts])
                self.frame()
                self.click(rail_practice.socket(gap))
            elif i == 0:
                self.key(pg.K_KP1)
                self.assertEqual(practice.found, {1})
                self.assertIn("blank", visit.reaction.line)
            else:
                self.app.settings["reduced_motion"] = g.c.reduced_motion = True
                self.click(rect.center, delay=.02)
            self.assertEqual((practice.choice, practice.tip(g.c)), (i, rect.center))
            trial = Circuit(level, pins, [(pins["+"], practice.fixed), (pins["-"], h)])
            self.assertEqual(practice.joined, bool(trial.short))
        self.assertEqual(practice.found, {1, 2})
        self.assertEqual(visit.reaction.mark, "bulb")
        self.key(pg.K_RETURN)
        self.key(pg.K_LEFT)
        self.assertEqual((practice.choice, practice.found), (2, {1, 2}))
        self.key(pg.K_ESCAPE, .8)
        self.assertEqual(before, self.state())
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(g.is_lit("A"))

    def test_other_connected_rails_do_not_claim_a_single_wire_joins_the_sources(self):
        self.begin(1)
        g = self.g
        plus, minus = hole(0, 8, LOWER_PLUS), hole(0, 12, LOWER_MINUS)
        self.link(g.pins["+"], plus)
        self.link(g.pins["-"], minus)
        self.link(plus, minus)
        self.key(pg.K_RETURN)
        visit, _ = self.explain()
        self.assertEqual(g.circuit.short_drivers, ("+", "-"))
        self.assertEqual(g.circuit.nodes["+"], g.circuit.nodes["-"])
        self.assertIsNone(visit.illustration.closeup)
        model = visit.illustration
        self.assertTrue(model.power_rows)
        self.assertEqual(model.fixed, hole(0, 4, LOWER_PLUS))
        self.assertEqual([end[3] for end in model.ends], [LOWER_PLUS, LOWER_MINUS, 9])
        self.key(pg.K_RETURN)
        self.assertIn("star", visit.current_line)
        for i in (1, 0, 2):
            self.assertEqual(model.contacts[i].center, rail_practice.socket(model.ends[i]))
            self.click(model.contacts[i].center)
            self.assertEqual((model.choice, model.joined), (i, i == 0))
        self.assertEqual(model.found, {1, 2})
        self.key(pg.K_RETURN)
        self.assertIn("long row", visit.current_line)
        self.assertEqual(model.row_detail.target, visit.target)
        self.assertIn(model.row_detail.box, visit.pointing_area.traces)

    def test_same_wire_has_a_row_at_one_end_and_a_column_at_the_other(self):
        self.begin(1, wired=True)
        g = self.g
        rail = hole(0, 27, TOP_MINUS)
        column = hole(0, 10, 4)
        self.link(hole(0, 2, TOP_PLUS), hole(0, 10, 0))
        self.link(column, rail)
        self.key(pg.K_RETURN)
        seen = set()
        for n in range(2):
            visit, before = self.explain()
            seen.add(visit.target)
            model = visit.illustration
            self.assertIsNone(model.closeup)
            self.assertEqual(model.power_rows, visit.target == rail)
            self.key(pg.K_RETURN)
            self.key(pg.K_KP3)
            self.assertEqual(model.choice, 2)
            self.key(pg.K_RETURN)
            if visit.target == rail:
                self.assertIsNone(model.column_detail)
                self.assertEqual(model.ends[2][3], 0)
                self.assertEqual(tuple(model.row_detail.columns), (24, 25, 26, 27, 28))
                self.assertIn("long row", visit.current_line)
            else:
                self.assertIsNone(model.row_detail)
                self.assertIn("A11 to E11", visit.current_line)
                detail = model.column_detail
                self.assertEqual(detail.target, column)
                self.assertEqual(tuple(detail.rows), (0, 1, 2, 3, 4))
                self.assertIn(detail.box, visit.pointing_area.traces)
                self.assertFalse(detail.box.colliderect(visit.bubble))
                self.assertFalse(detail.box.collidepoint(visit.focus[0]))
                self.assertEqual(detail.box.collidelist(model.rings), -1)
                self.assertEqual(model.ends, hint.ENDS)
                self.assertNotIn("long row", visit.current_line)
            self.key(pg.K_ESCAPE, .8)
            self.assertEqual(self.state(), before)
            if not n:
                self.key(pg.K_TAB)
        self.assertEqual(seen, {column, rail})
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(g.is_lit("A") and not g.circuit.short)

    def test_column_detail_stops_at_the_center_gap_on_either_side(self):
        self.begin(1)
        for col in (0, 10, 29):
            for row in range(10):
                target = hole(0, col, row)
                detail = hint.ColumnDetail(self.g, target)
                expected = [r for r in range(10) if strip(hole(0, col, r)) == strip(target)]
                self.assertEqual(list(detail.rows), expected)

    def test_lower_column_reveals_metal_together_and_stays_still_with_reduced_motion(self):
        self.begin(1, wired=True)
        g = self.g
        self.link(hole(0, 2, TOP_PLUS), hole(0, 10, 5))
        target = hole(0, 10, 9)
        self.link(target, hole(0, 27, TOP_MINUS))
        self.key(pg.K_RETURN)
        if checked_contact(g) != target:
            self.key(pg.K_TAB)
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            if steady:
                self.key(pg.K_F2)
            visit, before = self.explain()
            self.key(pg.K_RETURN)
            self.key(pg.K_RETURN)
            detail = visit.illustration.column_detail
            self.assertEqual(detail.target, target)
            self.assertIn("F11 to J11", visit.current_line)
            self.assertIn(detail.box, visit.pointing_area.traces)
            self.assertLess(detail.box.collidelist(visit.focus[1].traces), 0)
            self.assertLess(detail.box.collidelist(visit.pointing_area.occupied), 0)

            def brass():
                card = g.c.screen.subsurface(detail.box)
                return pg.mask.from_threshold(card, pg.Color("#efc47c"), (1, 1, 1, 255)).count()

            start = brass()
            self.frame(.21)
            middle = brass()
            self.frame(.4)
            end = brass()
            self.assertGreater(end, 0)
            if steady:
                self.assertEqual((start, middle), (end, end))
            else:
                self.assertLess(start, middle)
                self.assertLess(middle, end)
            self.key(pg.K_LEFT)
            self.key(pg.K_RETURN)
            self.assertEqual(brass(), start)
            self.key(pg.K_ESCAPE, .8)
            self.assertEqual(self.state(), before)

    def test_packed_board_names_the_strip_when_a_closeup_would_hide_wires(self):
        self.begin(50)
        g = self.g
        # Both resistors on the input side of the lamps. Keep the busy layout
        # and add two jumpers to the same physical strip.
        plan = ("+ V, - G, A I, B J, E P2 T2, Q1 N1 U2, U1 L1, N P1, P D0, "
                "Q0 T1 R2, R1 L0, T D1, K0 K1 -")
        g.wires = dict.fromkeys(build(g.pins, plan, alternate=True), "Auto")
        g.update()
        self.frame()
        self.assertFalse(g.circuit.error)
        self.assertTrue(all(row.passed for row in g.circuit.rows))
        working = g.snapshot()
        target = hole(0, 16, 3)
        self.link(hole(0, 28, TOP_PLUS), hole(0, 16, 1))
        self.link(hole(0, 24, TOP_MINUS), target)
        self.key(pg.K_RETURN)
        if checked_contact(g) != target:
            self.key(pg.K_TAB)
        visit, before = self.explain()
        self.assertEqual(visit.target, target)
        self.key(pg.K_RETURN)
        self.key(pg.K_2)
        self.key(pg.K_RETURN)
        self.assertIsNone(visit.illustration.column_detail.box)
        self.assertIn("A17 to E17", visit.current_line)
        clue = visit.current_line
        zoom = island_hint.STRIP_ZOOM
        self.assertIn(zoom, [r for r, _ in g.c.targets])
        self.assertFalse(visit.controls[2].colliderect(zoom))
        # Do not accept a second toggle, Done or a step change before paint.
        self.player.click(zoom.center)
        self.player.meter_key(pg.K_z)
        self.player.meter_key(pg.K_RETURN)
        self.player.meter_key(pg.K_LEFT)
        self.frame()
        self.assertTrue(visit.zoomed)
        self.assertEqual((visit.page, visit.current_line), (2, clue))
        self.assertIsNone(visit.illustration.column_detail.box)
        self.click(island_hint.OTHER_END.center)
        self.assertEqual(visit.zoom_view.address, "B1 / Top −")
        self.assertEqual(visit.zoom_view.detail.target, hole(0, 24, TOP_MINUS))
        self.key(pg.K_TAB)
        self.assertEqual(visit.zoom_view.detail.span, "A17 to E17")
        self.assertEqual(visit.current_line, clue)
        self.assertEqual(self.state(), before)
        self.key(pg.K_z)
        self.assertFalse(visit.zoomed)
        self.assertEqual(visit.current_line, clue)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertFalse(visit.zoomed)
        self.key(pg.K_z)
        self.assertTrue(visit.zoomed)
        self.key(pg.K_LEFT)
        self.assertFalse(visit.zoomed)
        self.assertEqual(visit.page, 1)
        self.assertNotIn(zoom, [r for r, _ in g.c.targets])
        self.key(pg.K_RETURN)
        self.key(pg.K_ESCAPE, .9)
        self.assertEqual(self.state(), before)
        self.key(pg.K_F2)
        docked, _ = self.explain()
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.assertEqual(docked.current_line, clue)
        self.assertIsNotNone(docked.illustration.column_detail.box)
        self.key(pg.K_ESCAPE, .9)
        self.assertEqual(self.state(), before)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertFalse(g.circuit.short)
        self.assertTrue(g.circuit.bare_leds)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.snapshot(), working)
        self.assertFalse(g.circuit.error)

    def test_local_rail_detail_keeps_missing_and_end_sockets_in_place(self):
        self.begin(1)
        g = self.g
        for row in (TOP_MINUS, TOP_PLUS, LOWER_MINUS, LOWER_PLUS):
            for col in board.RAIL_COLUMNS:
                target = hole(0, col, row)
                detail = hint.RowDetail(g, target)
                self.assertFalse(detail.sockets.pins)
                self.assertFalse(detail.sockets.plugs)
                self.assertIn(col, detail.columns)
                self.assertEqual(len(detail.columns), 5)
                self.assertGreaterEqual(detail.columns[0], 0)
                self.assertLessEqual(detail.columns[-1], board.RAIL_COLUMNS[-1])
                if col == 4:
                    self.assertIn(5, detail.columns)
                    self.assertNotIn(5, board.RAIL_COLUMNS)

    def test_power_row_overview_shows_every_hole_and_four_gaps_at_half_size(self):
        self.begin(1)
        c = self.g.c
        for size in ((308, 252), (356, 178), (462, 204), (370, 216), (462, 230), (356, 232), (552, 250)):
            for col in board.RAIL_COLUMNS:
                row = hint.RowDetail(self.g, hole(0, col, TOP_MINUS))
                row.box = pg.Rect((0, 0), size)
                row.opened = 0
                row.draw(c, 1)
                small = pg.transform.scale_by(c.screen.subsurface(row.box), .5)
                y = (32 if size[1] == 178 else 77) // 2
                # Count distinct dark runs as a student sees them. The focus
                # brackets must not fuse two holes, or look like extra ones.
                dark = [small.get_at((x, y)).r < 80 for x in range(13, small.get_width() - 13)]
                holes = [i for i, on in enumerate(dark) if on and (not i or not dark[i - 1])]
                self.assertEqual(len(holes), 25, (size, col))
                pitch = (holes[-1] - holes[0]) / 28
                gaps = [i for i, (a, b) in enumerate(zip(holes, holes[1:]), 1) if b - a > 1.5 * pitch]
                self.assertEqual(gaps, [5, 10, 15, 20])

    def test_long_row_opens_all_groups_together_and_keeps_the_marked_section(self):
        self.begin(1, wired=True)
        g = self.g
        self.link(hole(0, 2, TOP_PLUS), hole(0, 10, 0))
        target = hole(0, 4, TOP_MINUS)
        self.link(hole(0, 10, 4), target)
        self.key(pg.K_RETURN)
        if checked_contact(g) != target:
            self.key(pg.K_TAB)
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            if steady:
                self.key(pg.K_F2)
            visit, before = self.explain()
            self.key(pg.K_RETURN)
            self.key(pg.K_RETURN)
            row = visit.illustration.row_detail
            self.assertEqual(row.target, target)
            self.assertIn(5, row.columns)
            self.assertNotIn(5, board.RAIL_COLUMNS)
            self.assertIn(row.box, visit.pointing_area.traces)
            self.assertLess(row.box.collidelist(visit.pointing_area.occupied), 0)

            def strip_pixels():
                image = g.c.screen.subsurface(row.box)
                return pg.mask.from_threshold(image, pg.Color("#efc47c"), (1, 1, 1, 255)).count()

            first = strip_pixels()
            self.frame(.21)
            half = strip_pixels()
            self.frame(.4)
            full = strip_pixels()
            self.assertGreater(full, 0)
            if steady:
                self.assertEqual((first, half), (full, full))
            else:
                self.assertLess(first, half)
                self.assertLess(half, full)
            self.key(pg.K_z)
            self.frame(.6)
            self.assertTrue(visit.zoomed)
            self.assertEqual(visit.zoom_view.detail.columns, row.columns)
            self.assertEqual(visit.zoom_view.detail.target, target)
            self.key(pg.K_LEFT)
            self.key(pg.K_RETURN)
            self.assertEqual(strip_pixels(), first)
            self.key(pg.K_ESCAPE, .8)
            self.assertEqual(self.state(), before)

    def test_wire_crossing_c11_does_not_plug_into_it(self):
        self.begin(1)
        g = self.g
        g.slots = [2, 1]
        g.update()
        self.frame()
        crossing = (hole(0, 9, 2), hole(0, 11, 2))
        self.link(*crossing)
        a, c, e = (hole(0, 10, row) for row in (0, 2, 4))
        self.link(hole(0, 2, TOP_PLUS), a)
        self.key(pg.K_c)
        self.key(pg.K_6)
        end = hole(0, 1, TOP_MINUS)
        self.link(e, end)
        self.key(pg.K_RETURN)
        if checked_contact(g) != end:
            self.key(pg.K_TAB)
        x, y = board.point(c)
        path = board.paths(g)[crossing]
        self.assertTrue(any(p[0] < x < q[0] and p[1] == y == q[1] for p, q in zip(path, path[1:])))
        self.assertNotEqual(g.circuit.net(c), g.circuit.net(crossing[0]))
        visit, before = self.explain()
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.key(pg.K_z)
        view = visit.zoom_view
        self.assertFalse(visit.illustration.detail.zoomed)
        self.assertEqual(view.detail.sockets.pins, set())
        self.assertEqual(view.detail.sockets.plugs, {end: WIRE_COLORS["Violet"]})
        self.key(pg.K_TAB)
        self.assertTrue(view.detail.zoomed)
        self.assertEqual(view.detail.sockets.plugs, {a: WIRE_COLORS["Red"], e: WIRE_COLORS["Violet"]})
        # Inspect the actual enlarged artwork. A and E have round plugs, C is a dark square.
        image = view.diagram
        for row, color in ((87, "Red"), (265, "Violet")):
            self.assertEqual(image.get_at((100, row)), pg.Color(WIRE_COLORS[color]))
        self.assertEqual(image.get_at((92, 176)), pg.Color(INK))
        self.key(pg.K_ESCAPE, .9)
        self.assertEqual(before, self.state())

    def test_remote_number_fits_beside_all_five_holes_on_a_packed_strip(self):
        self.begin(50)
        g = self.g
        self.use(board_pages.ADD.center)
        self.key(pg.K_PAGEUP)
        for near in (hole(0, 0, 9), hole(0, 16, 2)):
            # One jumper must go beyond the usual crop. The other used to
            # land on a part that took the click instead of changing boards.
            far = hole(1, 10, 2)
            g.connect(near)
            g.connect(far)
            wire = (near, far)
            g.alert = True
            g.indicate(near, "Follow the wire.", wire=wire)
            photo = ContactPhoto(g, near)
            pos = board.paths(g)[wire][-1]
            self.assertEqual(board.target_at(g, pos), (None, wire))
            self.assertTrue(photo.crop.contains(board.wire_badge_face().get_rect(center=pos).inflate(4, 4)))
            for h in board.CONTACTS:
                if strip(h) == strip(near):
                    self.assertTrue(photo.crop.contains(pg.Rect(board.point(h), (1, 1)).inflate(26, 26)))

    def test_other_end_reveals_the_remote_column_without_moving_the_board_or_the_mark(self):
        self.begin(1, wired=True)
        g = self.g
        self.use(board_pages.ADD.center)
        self.key(pg.K_PAGEUP)
        top, end = hole(0, 1, TOP_MINUS), hole(1, 10, 4)
        self.use(board.point(hole(0, 2, TOP_PLUS)))
        self.key(pg.K_PAGEDOWN)
        self.use(board.point(hole(1, 10, 0)))
        self.use(board.point(end))
        self.key(pg.K_PAGEUP)
        self.use(board.point(top))
        self.key(pg.K_RETURN)
        if checked_contact(g) != top:
            self.key(pg.K_TAB)
        visit, before = self.explain()
        self.assertEqual(visit.target, top)
        self.key(pg.K_RETURN)
        self.key(pg.K_2)
        self.key(pg.K_3)
        self.key(pg.K_RETURN)
        self.assertNotIn(island_hint.OTHER_END, [r for r, _ in g.c.targets])
        self.key(pg.K_z)
        closeup = visit.zoom_view
        self.assertIn(island_hint.OTHER_END, [r for r, _ in g.c.targets])
        self.key(pg.K_TAB, repeat=True)
        self.key(pg.K_TAB, mod=pg.KMOD_CTRL)
        self.assertFalse(closeup.swapped)
        # A double press before the new picture is visible must not flip it straight back.
        self.player.click(island_hint.OTHER_END.center)
        for key in (pg.K_TAB, pg.K_z, pg.K_LEFT, pg.K_RETURN):
            self.player.meter_key(key)
        self.frame()
        self.assertIs(visit.zoom_view, closeup)
        self.assertEqual((closeup.address, closeup.detail.span), ("B2 / E11", "A11 to E11"))
        self.assertEqual((visit.target, closeup.detail.target), (top, end))
        self.assertEqual(set(closeup.detail.sockets.plugs), {hole(1, 10, 0), end})
        for wire, path in board.paths(g, page=1).items():
            if wire[0][1] != wire[1][1]:
                self.assertTrue(closeup.other_end.crop.contains(board.wire_badge_face().get_rect(center=path[-1])))
        for row in range(5):
            contact = pg.Rect(board.point(hole(1, 10, row)), (1, 1)).inflate(26, 26)
            self.assertTrue(closeup.other_end.crop.contains(contact))
        self.assertEqual(visit.current_line, visit.drawn_line)
        self.assertNotEqual(visit.current_line, visit.lines[-1])
        self.assertEqual(self.state(), before)
        self.key(pg.K_TAB)
        self.assertEqual((closeup.address, closeup.detail.target), ("B1 / Top −", top))
        self.assertEqual(visit.current_line, visit.lines[-1])
        self.key(pg.K_TAB)
        self.key(pg.K_LEFT)
        self.assertFalse(visit.zoomed)
        self.assertEqual(visit.illustration.found, {1, 2})
        self.assertNotIn(island_hint.OTHER_END, [r for r, _ in g.c.targets])
        self.key(pg.K_ESCAPE, .9)
        self.assertEqual(self.state(), before)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(g.is_lit("A") and not g.circuit.short)

    def test_compare_all_holes_against_real_strips_and_repair_without_a_star(self):
        self.begin(4, wired=True)
        g = self.g
        self.link(g.pins["+"], hole(0, 10, 0))
        self.link(g.pins["-"], hole(0, 10, 4))
        self.key(pg.K_RETURN)
        visit, before = self.explain()
        model = visit.illustration
        self.assertEqual(model.labels, ("+", "−"))
        self.assertEqual(visit.target, hole(0, 10, 4))
        self.assertIsNone(model.closeup)
        self.assertEqual(len(model.neighbors), 4)
        self.player.meter_key(pg.K_RETURN)
        self.player.meter_key(pg.K_2)
        self.frame()
        self.key(pg.K_2, repeat=True)
        self.key(pg.K_3, mod=pg.KMOD_CTRL)
        self.assertEqual((visit.page, model.choice, model.found), (1, 0, set()))

        level = ALL_LEVELS[1]
        pins = pin_holes(level, (None, None))
        for i in (1, 0, 2):
            if i == 1:
                self.click(hint.CONTACTS[i].center, delay=.12)
                self.assertNotIn(model.tip(g.c), [hint.socket(h) for h in hint.ENDS])
                self.frame()
            elif i == 0:
                self.click(hint.CONTROLS[i].center)
            else:
                self.app.settings["reduced_motion"] = g.c.reduced_motion = True
                self.key(pg.K_KP3, delay=.02)
            self.assertEqual(model.tip(g.c), hint.socket(hint.ENDS[i]))
            trial = Circuit(level, pins, [(pins["+"], hint.FIXED), (pins["-"], hint.ENDS[i])])
            self.assertEqual(model.joined, bool(trial.short))
        self.assertEqual(model.found, {1, 2})
        self.assertEqual(visit.reaction.mark, "bulb")
        self.key(pg.K_RETURN)
        self.assertEqual(visit.page, 2)
        self.key(pg.K_LEFT)
        self.assertEqual((model.choice, model.found), (2, {1, 2}))
        self.key(pg.K_ESCAPE, .8)
        self.assertEqual(before, self.state())
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertFalse(g.circuit.short)
        self.assertEqual(g.hints, 0)
        self.assertTrue(g.is_lit("A1") and g.is_lit("A2"))

    def test_marker_can_be_a_verified_common_feed_instead_of_the_first_collision(self):
        self.begin(25, wired=True)
        g = self.g
        common = hole(0, 27, 5)
        self.link(g.pins["+"], common)
        for row, other in ((7, 0), (9, 1)):
            self.link(hole(0, 27, row), hole(0, g.pins["Z"][2], other))
        self.key(pg.K_RETURN)
        self.assertNotEqual(g.circuit.fault_wire, g.marked_wire)
        for expected in (common, g.pins["+"]):
            visit, before = self.explain()
            self.assertEqual(visit.target, expected)
            self.assertEqual(visit.illustration.labels, ("+", "Z"))
            self.assertEqual({expected, visit.illustration.other_end.target}, set(g.marked_wire))
            self.key(pg.K_ESCAPE, .9)
            self.assertEqual(before, self.state())
            self.key(pg.K_TAB)

    def test_guide_keeps_the_highlighted_holes_clear_by_the_upper_rail(self):
        self.begin(1)
        g = self.g
        g.slots = [(0, 7, 6) if m.led else (0, 22, 4) for m in g.level.modules]
        self.assertTrue(valid_slots(g.level, g.slots, 1))
        g.update()
        self.frame()
        self.link(g.pins["R2"], g.pins["A"])
        self.link(g.pins["R1"], hole(0, 21, -2))
        self.link(hole(0, 9, -1), hole(0, 20, 0))
        self.key(pg.K_RETURN)
        visit, _ = self.explain()
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.assertEqual(visit.page, 2)
        rings = visit.illustration.rings
        self.assertTrue(rings)
        self.assertTrue(all(ring in visit.pointing_area.traces for ring in rings))
        if visit.pin_badge:
            self.assertEqual(visit.pin_badge[0].collidelist(rings), -1)

    def test_two_flip_flops_can_share_a_strip_without_a_jumper(self):
        self.begin(49)
        g = self.g
        g.slots = [(0, 7, 0), (0, 7, 3), 2, 3, 4, 5, 6]
        self.assertTrue(valid_slots(g.level, g.slots, 1))
        g.update()
        self.frame()
        self.key(pg.K_RETURN)
        visit, before = self.explain()
        self.assertEqual(visit.illustration.labels, ("Q1", "Q0"))
        self.assertIsNone(g.marked_wire)
        self.assertIn("A9 to E9", visit.lines[2])
        self.assertIn("without a wire", visit.lines[2])
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.key(pg.K_z)
        self.assertTrue(visit.zoomed)
        self.assertNotIn(island_hint.OTHER_END, [r for r, _ in g.c.targets])
        self.key(pg.K_TAB)
        self.assertFalse(visit.zoom_view.swapped)
        sockets = visit.zoom_view.detail.sockets
        self.assertFalse(sockets.plugs)
        self.assertTrue({g.pins["Q1"], g.pins["Q0"]} <= sockets.pins)
        self.key(pg.K_ESCAPE, .9)
        self.assertEqual(before, self.state())

    def test_closed_switch_and_output_conflicts_with_no_supply_claim(self):
        for n, plan, labels in ((3, "+ S1, S2 -", ("+", "−")), (8, "A B", ("A", "B"))):
            self.begin(n)
            g = self.g
            for a, b in build(g.pins, plan):
                self.link(a, b)
            self.key(pg.K_RETURN)
            visit, before = self.explain()
            self.assertEqual(visit.illustration.labels, labels)
            self.assertIsNone(visit.illustration.closeup)
            if n == 3:
                self.assertIn("closed switch", visit.lines[2])
                self.assertIsNone(g.marked_wire)
            else:
                self.assertIn("A and B", visit.lines[0])
                self.assertNotIn("−", visit.lines[0])
            self.key(pg.K_RETURN)
            self.key(pg.K_3)
            if n == 3:
                self.key(pg.K_RETURN)
                self.key(pg.K_z)
                sockets = visit.zoom_view.detail.sockets
                self.assertIn(visit.target, sockets.pins)
                self.assertIn(visit.target, sockets.plugs)
            self.key(pg.K_ESCAPE, .9)
            self.assertEqual(before, self.state())
