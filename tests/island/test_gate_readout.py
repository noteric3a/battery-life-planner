"""Follow the pins while all breadboard contacts stay available."""

from unittest.mock import patch

from battery_quest.common.wiring import hole
from battery_quest.island import gate_display
from battery_quest.island.island_parts import ENABLED
from battery_quest.workbench import gate_readout
from tests.island.test_board_workspace import BoardWindowFixture, board, build, pg, ui


class GateReadoutChecks(BoardWindowFixture):
    def inspect(self, pin):
        g, w = self.g, self.ui
        self.move(w.project(g.view.screen(board.point(g.pins[pin]))))
        self.frame(.03)
        self.frame(.48)
        self.assertEqual(g.inspect_pin, pin)
        self.assertLessEqual(w.diagram.bottom, ui.LARGE.top)
        self.assertFalse(any(w.diagram.colliderect(r.window) for r in w.regions))

    def tags(self):
        with patch.object(gate_readout, "show", wraps=gate_readout.show) as labels:
            self.frame(.02)
        boxes = []
        result = {}
        for call in labels.call_args_list:
            canvas, box, label = call.args[:3]
            self.assertTrue(self.ui.diagram.contains(box))
            self.assertEqual(box.collidelist(boxes), -1)
            boxes.append(box)
            result[label] = canvas.screen.get_at(box.topleft)
        return result

    def test_green_not_stays_lit_at_output_zero_and_allows_first_click(self):
        self.begin(7, True)
        g, w = self.g, self.ui
        self.inspect("N1")
        labels = self.tags()
        self.assertEqual(labels["NOT"], pg.Color(ENABLED))
        self.assertTrue({"N1=0", "N=1", "EN=0"} <= labels.keys())
        self.key(pg.K_1)
        labels = self.tags()
        self.assertEqual(labels["NOT"], pg.Color(ENABLED))
        self.assertTrue({"N1=1", "N=0", "EN=0"} <= labels.keys())
        self.assertFalse(g.is_lit("L"))
        before = g.snapshot(), g.bits.copy(), g.past[:], g.drafts.path.read_bytes()
        socket = hole(0, 0, 9)
        pos = w.project(board.point(socket))
        self.move(pos)
        self.press(pos)
        self.release(pos)
        self.assertEqual(g.start, socket)
        self.frame()
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.bits, g.past, g.drafts.path.read_bytes()), before)

    def test_enable_high_then_low_on_a_real_button(self):
        self.begin(7)
        g = self.g
        for wire in build(g.pins, "A N1 N-, N R1, R2 L, K -", alternate=True):
            for h in wire:
                self.use(board.point(h))
        self.inspect("N-")
        for on, expected in ((1, "?"), (0, "1")):
            self.key(pg.K_1, delay=.2)
            with patch.object(gate_readout, "moving_bit", wraps=gate_readout.moving_bit) as pulse:
                labels = self.tags()
            self.assertIn(f"EN={on}", labels)
            self.assertIn(f"N={expected}", labels)
            self.assertEqual(labels["NOT"] == pg.Color(ENABLED), not on)
            self.assertEqual(pulse.called, not on)
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        with patch.object(gate_readout, "moving_bit") as pulse:
            self.assertIn("N=1", self.tags())
        pulse.assert_not_called()

    def test_reversed_inputs_and_resistor_first_follow_the_actual_pin_labels(self):
        self.begin(8)
        g = self.g
        for wire in build(g.pins, "B P1, A P2, P R2, R1 L, K -", alternate=True):
            for h in wire:
                self.use(board.point(h))
        self.inspect("P2")
        for key, expected in ((pg.K_1, (0, 1, 0)), (pg.K_2, (1, 1, 1)),
                              (pg.K_1, (1, 0, 0)), (pg.K_2, (0, 0, 0))):
            self.key(key)
            with patch.object(gate_readout, "switches", wraps=gate_readout.switches) as diagram:
                labels = self.tags()
            self.assertEqual(diagram.call_args.args[2], expected)
            for pin, bit in zip(("P1", "P2", "P"), expected, strict=True):
                self.assertIn(f"{pin}={bit}", labels)
            self.assertEqual(g.is_lit("L"), bool(expected[-1]))
        self.key(pg.K_F2)
        self.assertTrue(self.ui.panels)
        self.assertEqual(g.inspect_pin, "P2")

    def test_missing_supply_and_input_are_distinct_from_low(self):
        self.begin(8)
        g = self.g
        for wire in build(g.pins, "A P1, P L, K R1, R2 -, - P-", power_gates=False):
            for h in wire:
                self.use(board.point(h))
        self.inspect("P+")
        self.assertTrue({"P1=0", "P2=?", "P=?", "P+ to 5 V"} <= self.tags().keys())
        for pin in ("+", "P+"):
            self.use(board.point(g.pins[pin]))
        self.inspect("P2")
        self.assertTrue({"P1=0", "P2=?", "P=?", "Power"} <= self.tags().keys())

    def test_missing_return_suggests_the_rail_but_existing_wrong_feed_does_not(self):
        self.begin(8, True)
        g, w = self.g, self.ui
        terminal = g.pins["P-"]
        correct = next(wire for wire in g.wires if terminal in wire)
        g.remove(correct)
        for rail, expected, guide in (
                (None, "P− to 0 V", "P− to 0 V"),
                ("+", "Wrong feed", "Wrong feed at P−"),
                ("-", "Power", "P− connected to 0 V")):
            with self.subTest(rail=rail):
                if rail:
                    for end in (g.pins[rail], terminal):
                        self.use(board.point(end))
                self.inspect("P-")
                labels = self.tags()
                self.assertIn(expected, labels)
                self.assertIn("P=0" if rail == "-" else "P=?", labels)
                self.key(pg.K_F2)
                self.assertTrue(w.panels)
                self.move(w.project(board.point(terminal)))
                self.frame(.53)
                with patch.object(gate_display, "show", wraps=gate_display.show) as labels:
                    self.frame()
                self.assertIn(guide, [call.args[2] for call in labels.call_args_list])
                self.key(pg.K_F2)
                if rail == "+":
                    g.remove(next(wire for wire in g.wires if terminal in wire))

    def test_not_supply_and_active_low_enable_read_independently(self):
        self.begin(7, True)
        g = self.g
        for pin, expected in (("N+", {"N+ to 5 V", "EN=0"}), ("N-", {"N+ to 5 V", "EN=?"})):
            g.remove(next(wire for wire in g.wires if g.pins[pin] in wire))
            self.inspect("N")
            labels = self.tags()
            self.assertTrue(expected | {"N=?"} <= labels.keys())
            self.assertNotEqual(labels["NOT"], pg.Color(ENABLED))
        for pin in ("+", "N+"):
            self.use(board.point(g.pins[pin]))
        self.inspect("N")
        labels = self.tags()
        self.assertTrue({"Power", "EN=?", "N=?"} <= labels.keys())
        self.assertNotEqual(labels["NOT"], pg.Color(ENABLED))

    def test_open_supply_caption_checks_dormant_faults_before_inviting_power(self):
        for plan in ("A P1, B P2, P L, K R1, R2 -, - P-, + P",
                     "A P1, B P2, P L, K -, - P-"):
            with self.subTest(plan=plan):
                self.begin(8)
                g = self.g
                for wire in build(g.pins, plan, power_gates=False):
                    for h in wire:
                        self.use(board.point(h))
                self.assertFalse(g.circuit.short or g.circuit.bare_leds)
                self.inspect("P+")
                before = g.snapshot(), g.drafts.path.read_bytes(), len(g.past)
                labels = self.tags()
                self.assertIn("Check wires", labels)
                self.assertNotIn("P+ to 5 V", labels)
                self.assertEqual(before, (g.snapshot(), g.drafts.path.read_bytes(), len(g.past)))

    def test_selector_and_clock_shortcuts_remain_clear(self):
        for number, pin, control in ((14, "N", ui.QUICK_EXPLAIN), (50, "P", ui.FORECAST)):
            with self.subTest(number=number):
                self.begin(number, True)
                self.inspect(pin)
                self.assertTrue(any(r.window == control for r in self.ui.regions))
                self.assertFalse(self.ui.diagram.colliderect(control))
                self.assertIn(pin + "=" + str(self.g.live.levels[pin]), self.tags())
