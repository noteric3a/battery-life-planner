"""A blocked Tick can expose the free explanation while inspecting real memory."""

from battery_quest.common.wiring import strip
from battery_quest.island import capture_hint, island_board as board
from battery_quest.island.island_pulse import along, arc_lengths
from battery_quest.island.island_troubleshooting import checked_contact
from tests.island.test_board_workspace import BoardWindowFixture, pg


class ClockInspectionHelp(BoardWindowFixture):
    def lift_data_wire(self, pin):
        g = self.g
        wire, = (w for w in g.wires if any(strip(h) == strip(g.pins[pin]) for h in w))
        path = board.paths(g)[wire]
        lengths = arc_lengths(path)
        for distance in range(9, int(lengths[-1]) - 8, 3):
            _, point = along(path, lengths, distance)
            if board.part_at(g, point) is None and board.wire_at(g, point) == wire:
                self.use(g.view.screen(point), button=3)
                break
        self.assertNotIn(wire, g.wires)
        self.assertIsNone(g.next_memory)

    def hover_memory(self, pin):
        g = self.g
        part = next(i for i, member in enumerate(g.level.modules) if pin in member.pins)
        target = self.ui.project(g.view.screen(board.body(g, part).center))
        self.move(target)
        self.frame(.06)
        self.frame(.42)
        self.assertEqual(g.inspected_gate, part)
        self.assertIsNotNone(g.paused_clock)

    def circuit_state(self):
        g = self.g
        return g.snapshot(), g.bits.copy(), g.stage, g.hints, g.past[:], g.view.crop.copy(), g.view.zoom

    def test_hovered_open_d0_tick_points_to_free_practice_and_keeps_the_zoom(self):
        g = self.g
        self.begin(40, wired=True)
        self.use(g.input_rect(0).center)
        self.key(pg.K_t)
        self.assertEqual(g.bits["Q0"], 1)
        self.lift_data_wire("D0")
        i = next(i for i, m in enumerate(g.level.modules) if m.pins == ("D0", "Q0"))
        g.frame_part(i)
        self.hover_memory("D0")
        self.assertGreater(g.view.zoom, 1)
        self.assertTrue(g.view.crop.collidepoint(board.point(g.pins["D0"])))
        self.assertIsNone(checked_contact(g))
        before = self.circuit_state()

        self.key(pg.K_t)
        self.assertEqual(checked_contact(g), g.pins["D0"])
        self.assertIn("Q0 still holds 1", g.message)
        self.assertEqual(self.circuit_state(), before)
        marker = g.indication
        previous = g.blocked_tick_at
        self.use(g.paused_clock)
        self.assertEqual(g.indication, marker)
        self.assertGreater(g.blocked_tick_at, previous)

        self.key(pg.K_h, delay=1.2)
        visit = g.hint_visit
        self.assertFalse(visit.paid)
        self.assertIsInstance(visit.illustration, capture_hint.CapturePractice)
        self.assertEqual((visit.illustration.d, visit.illustration.saved), ("D0", 1))
        self.key(pg.K_RETURN)
        self.key(pg.K_t)
        self.assertEqual(visit.illustration.history[-1], ("Paused", None, 1))
        self.key(pg.K_KP2)
        self.key(pg.K_t)
        self.assertEqual(visit.illustration.history[-1], ("Tick", 0, 0))
        self.key(pg.K_ESCAPE, delay=1.1)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.circuit_state(), before)

    def test_paired_open_d1_supports_visible_tick_without_diagnosing_the_other_chip(self):
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        self.begin(43, wired=True)
        self.lift_data_wire("D1")
        before = self.circuit_state()
        self.hover_memory("D0")
        self.key(pg.K_t)
        self.assertIsNone(checked_contact(g))
        self.assertIsNotNone(g.blocked_tick_at)
        self.assertEqual(self.circuit_state(), before)

        self.hover_memory("D1")
        self.use(g.paused_clock)
        self.assertEqual(checked_contact(g), g.pins["D1"])
        self.assertIn("Q1 still holds 0", g.message)
        self.assertEqual(self.circuit_state(), before)
        self.key(pg.K_h)
        practice = g.hint_visit.illustration
        self.assertEqual((practice.d, practice.q), ("D1", "Q1"))

    def test_inspection_follows_either_disconnected_input_and_keeps_the_actual_bits(self):
        g = self.g
        self.begin(43, wired=True)
        self.use(g.input_rect(0).center)
        self.key(pg.K_t)
        self.assertEqual(g.memory_value(g.bits), 1)
        self.lift_data_wire("D0")
        self.lift_data_wire("D1")
        self.assertEqual(g.circuit.floating_input, "D0")
        initial = self.circuit_state()
        for pin in ("D1", "D0", "D1"):
            if g.indication:
                self.key(pg.K_ESCAPE)  # Dismiss the previous repair before inspecting another chip.
                self.assertIsNone(checked_contact(g))
            self.hover_memory(pin)
            self.key(pg.K_t)
            target = g.pins[pin]
            self.assertEqual((g.marked_hole, checked_contact(g), g.repair_socket), (target,) * 3)
            self.assertIn("Saved pair stays 01", g.message)
            self.assertIn(f"marked {pin}", g.indication[2])
            self.key(pg.K_h, delay=.75)
            visit = g.hint_visit
            self.assertEqual((visit.target, visit.illustration.d), (target, pin))
            self.key(pg.K_ESCAPE, delay=.8)
            self.assertEqual(self.circuit_state(), initial)
        g.start_at_fault(target)
        self.assertEqual(g.start, target)
        self.frame()
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.start)
        self.assertEqual(checked_contact(g), target)
        self.assertEqual(self.circuit_state(), initial)
