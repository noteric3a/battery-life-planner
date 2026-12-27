"""Exercise the real Check, the power trainer, and return to the player's board."""

from itertools import product
from unittest.mock import patch

from battery_quest.common.logic import OPERATIONS
from battery_quest.common.wiring import LOWER_PLUS, hole, normalized_wire, strip
from battery_quest.island import gate_display, island_table, power_hint, rail_hint
from battery_quest.island.island_editor import mounted_tip
from tests.island.test_board_workspace import BoardWindowFixture, BUILDS, board, build, pg, ui


class PowerHintPlay(BoardWindowFixture):
    def setup_fault(self, number, *pins, alternate=False):
        self.begin(number)
        g = self.g
        missing = {strip(g.pins[p]) for p in pins}
        g.wires = {wire: "Auto" for wire in build(g.pins, BUILDS[number], alternate=alternate)
                   if missing.isdisjoint(map(strip, wire))}
        g.update()
        self.frame()
        self.assertTrue(g.circuit.error)
        self.assertFalse(g.circuit.short or g.circuit.bare_leds)

    def check_and_open(self):
        self.key(pg.K_RETURN)
        self.frame(12)
        g = self.g
        self.assertTrue(g.alert and g.checked_hole)
        self.key(pg.K_h, delay=.9)
        return g.hint_visit

    def state(self):
        g = self.g
        return (g.snapshot(), g.bits.copy(), g.stage, g.hints, g.indication, g.view.crop.copy(),
                g.past.copy(), g.future.copy(), g.drafts.path.read_bytes())

    def test_zoom_tells_enable_from_power_and_return(self):
        for number, pin, role in ((7, "N-", "EN"), (7, "N+", "+"), (8, "P-", "-")):
            with self.subTest(pin=pin):
                self.setup_fault(number, pin)
                visit = self.check_and_open()
                before = self.state()
                self.key(pg.K_RETURN)
                self.key(pg.K_1)
                self.key(pg.K_RETURN)
                self.assertTrue(visit.can_zoom)
                self.key(pg.K_z)
                self.assertTrue(visit.zoomed)
                pins = visit.gate_map
                self.assertEqual((pins.pin, pins.roles[pin], pins.readings[pin]), (pin, role, None))
                self.assertIsNone(pins.readings[visit.illustration.gate.pins[-1]])
                self.key(pg.K_z)
                self.assertFalse(visit.zoomed)
                self.key(pg.K_RETURN, delay=.8)
                self.assertIsNone(self.g.hint_visit)
                self.assertEqual(self.state(), before)

    def test_zoom_reads_wrong_rail_and_external_output_even_while_gate_cannot_drive(self):
        for number, missing, lead, other, bit in (
            (8, ("P+", "P-"), "+ P-", "P-", 1),
            (7, ("N+",), "+ N", "N", 1),
            (7, ("N+",), "A N", "N", 0),
        ):
            with self.subTest(lead=lead):
                self.setup_fault(number, *missing, alternate=True)
                g = self.g
                extra = build(g.pins, lead, power_buttons=False, power_gates=False)
                g.wires.update(dict.fromkeys(extra, "Auto"))
                g.update()
                self.frame()
                self.assertEqual(g.live.levels[other], bit)
                visit = self.check_and_open()
                self.assertEqual(visit.gate_map.pin, missing[0])
                self.assertEqual(visit.gate_map.readings[other], bit)
                self.assertIsNone(visit.illustration.output)
                self.assertEqual(visit.gate_map.external, other == "N")
                self.key(pg.K_ESCAPE, delay=.8)

    def test_each_operation_matches_the_board_with_both_paths_closed(self):
        seen = set()
        for n in (7, 8, 9, 10, 29, 30):
            with self.subTest(level=n):
                self.begin(n)
                g = self.g
                gate = g.circuit.blocks[0]
                seen.add(gate.op)
                g.wires = dict.fromkeys(build(g.pins, BUILDS[n], alternate=n % 2 == 1), "Auto")
                g.update()
                self.assertFalse(g.circuit.error)
                expected = {tuple(row.levels[p] for p in gate.pins[:-1]): row.levels[gate.pins[-1]]
                            for row in g.circuit.rows}
                omitted = gate.power if n % 2 else gate.ground
                g.remove(next(w for w in g.wires if strip(g.pins[omitted]) in map(strip, w)))
                self.frame()
                visit = self.check_and_open()
                practice = visit.illustration
                self.assertEqual((practice.gate, visit.target), (gate, g.pins[omitted]))
                self.assertEqual(visit.gate_map.pin, omitted)
                self.assertIsNone(visit.gate_map.readings[omitted])
                self.assertNotIn("top ", g.message + g.indication[2])
                self.assertIsNone(practice.output)
                self.key(pg.K_RETURN)
                self.click(power_hint.SWITCHES[int(omitted == gate.ground)].center)
                before = self.state()
                cases = {}
                for _ in range(2 ** len(practice.bits)):
                    cases[practice.bits] = practice.output
                    self.key(pg.K_KP3)
                self.assertEqual(cases, expected)
                self.assertEqual(set(cases), set(product((0, 1), repeat=len(practice.bits))))
                self.assertEqual(self.state(), before)
                self.key(pg.K_ESCAPE, delay=.8)
        self.assertEqual(seen, set(OPERATIONS))

    def test_two_missing_paths_and_unknown_inputs_do_not_modify_memory_or_charge(self):
        for steady in (False, True):
            self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
            self.setup_fault(44, "X+", "X-", "X1", alternate=True)
            g = self.g
            visit = self.check_and_open()
            p = visit.illustration
            self.assertEqual(p.links, [False, False])
            self.assertIsNone(g.live.levels.get("D0"))
            before = self.state()
            self.player.meter_key(pg.K_RETURN)
            self.player.meter_key(pg.K_1)
            self.frame()
            self.assertEqual(p.links, [False, False], "Wait for the switches to appear")
            self.key(pg.K_1, repeat=True)
            self.key(pg.K_2, mod=pg.KMOD_CTRL)
            self.assertEqual(p.links, [False, False])
            self.key(pg.K_1)
            self.assertIsNone(p.output)
            self.assertEqual(visit.reaction.mark, "?")
            self.click(power_hint.BUTTONS[1].center)
            self.assertEqual(p.output, 0)
            self.assertIn("real signal", visit.current_line)
            self.click(power_hint.SWITCHES[2].center)
            self.assertEqual(p.output, 1)
            self.key(pg.K_1)
            self.assertIsNone(p.output)
            self.key(pg.K_RETURN)
            self.assertEqual(visit.page, 2)
            self.key(pg.K_LEFT)
            self.assertEqual((p.bits, p.links), ((0, 1), [False, True]))
            self.key(pg.K_ESCAPE, delay=.8)
            self.assertEqual(before, self.state())
            self.assertIsNone(g.live.levels.get("D0"))
            self.assertEqual(g.hints, 0)

    def test_gate_plus_and_enable_have_distinct_roles(self):
        self.setup_fault(7, "N+")
        g = self.g
        v = self.check_and_open()
        p = v.illustration
        self.key(pg.K_RETURN)
        self.assertEqual((p.links, p.output), ([False, True], None))
        self.key(pg.K_1)
        self.assertEqual(p.output, 1)
        self.key(pg.K_2)
        self.assertIsNone(p.output)
        self.assertIn("EN", v.current_line)
        self.key(pg.K_3)
        self.assertIsNone(p.output)
        self.key(pg.K_2)
        self.assertEqual(p.output, 0)
        self.key(pg.K_ESCAPE, delay=.8)
        for name in ("N+", "+"):
            self.use(board.point(g.pins[name]))
        self.assertIsNone(g.power_clue)
        self.assertFalse(g.circuit.error)
        self.assertEqual(g.live.levels["N"], 1)
        self.assertEqual(g.hints, 0)

    def test_priority_and_unpowered_rail_preserve_the_correct_free_experiment(self):
        self.setup_fault(14, "N+", "PWR")
        g = self.g
        self.assertEqual(g.power_clue.pin, "PWR")
        self.assertIsNone(power_hint.power_at(g, g.pins["N+"]))
        leak = g.circuit.supply_step("PWR", "+")
        bank = g.circuit.unpowered_buttons[0]
        self.assertNotIn(leak, g.task_line + g.pin_readout("C") + mounted_tip(g, bank))
        self.assertNotIn("Try A", g.speech())
        self.use(board.point(g.pins["PWR"]))
        self.use(board.point(g.pins["+"]))
        self.assertEqual(g.power_clue.pin, "N+")
        for contact in (g.pins["N+"], hole(0, 6, LOWER_PLUS)):
            self.use(board.point(contact))
        self.assertIn("OPEN", g.speech())
        v = self.check_and_open()
        self.assertIsInstance(v.illustration, rail_hint.RailPractice)
        self.key(pg.K_ESCAPE, delay=.8)
        self.setup_fault(14, "N+")
        for name in ("N+", "-"):
            self.use(board.point(g.pins[name]))
        self.assertIn("Don't add", g.speech())
        self.assertIsNone(power_hint.power_at(g, g.circuit.fault_hole))

    def test_selector_inspector_does_not_offer_an_unpowered_button_as_a_test(self):
        self.setup_fault(14, "PWR")
        g = self.g
        gate = next(part for part in g.circuit.blocks if part.enable)

        def legend():
            with patch.object(g.c, "text", wraps=g.c.text) as drawn:
                gate_display.inverter_view(g, gate)
            return next(args[0] for args, _ in drawn.call_args_list if args[1:3] == (956, 239))

        self.assertIn("Check PWR", legend())
        with patch.object(g.c, "wire_keys", True):
            self.assertIn("wire color", legend())
        for name in ("PWR", "+"):
            self.use(board.point(g.pins[name]))
        self.assertFalse(g.circuit.error)
        self.assertIn("press a key", legend())

    def test_first_clue_does_not_move_a_camera_away_from_a_held_lead(self):
        self.setup_fault(7, "N+")
        g = self.g
        for _ in range(4):
            g.view.change(1, board.point(g.pins["A"]))
        self.frame()
        self.assertFalse(g.view.crop.collidepoint(board.point(g.pins["N+"])))
        self.use(g.view.screen(board.point(g.pins["A"])))
        self.assertEqual(g.start, g.pins["A"])
        before = g.snapshot(), g.view.crop.copy(), g.start, g.past.copy()
        self.key(pg.K_F4)
        self.use(ui.HELP_BUTTON.center, delay=.85)
        self.assertIsNone(g.hint_visit.spot)
        self.assertIsNone(g.hint_visit.focus)
        self.assertIn("N+", g.hint_visit.current_line)
        self.key(pg.K_ESCAPE, delay=.8)
        self.assertEqual((g.snapshot(), g.view.crop, g.start, g.past), before)
        self.assertEqual(g.hints, 1)

    def test_first_paid_clue_points_to_the_missing_return_and_follows_real_repairs(self):
        self.setup_fault(14, "P-", alternate=True)
        g = self.g
        self.assertEqual(g.power_clue.pin, "P-")
        self.assertIn("P-", g.task_line)
        self.key(pg.K_F4)
        with patch.object(island_table, "wrap", wraps=island_table.wrap) as words:
            self.use(island_table.TABLE_BUTTON.center)
        self.assertIn(g.power_clue.question, words.call_args.args[1])
        self.key(pg.K_ESCAPE)
        if self.ui.panels:
            self.key(pg.K_F2, delay=.7)
        if not self.ui.drawer:
            self.key(pg.K_F4)
        self.use(ui.HELP_BUTTON.center, delay=.85)
        v = g.hint_visit
        self.assertTrue(v.paid and v.wide and not v.manual)
        self.assertEqual(v.focus[0], ui.convert(board.point(g.pins["P-"]), board.BOARD, v.board_bounds))
        self.assertEqual(v.lines, (g.power_clue.question, g.power_clue.follow_up))
        self.assertNotIn("Try A", " ".join(v.lines))
        self.key(pg.K_p)
        self.frame(20)
        self.assertEqual(v.page, 0)
        self.key(pg.K_RETURN)
        self.assertIn("return", v.current_line)
        self.key(pg.K_ESCAPE, delay=.8)
        self.assertEqual((g.hints, g.speech()), (1, v.lines[-1]))
        for name in ("P-", "-"):
            self.use(board.point(g.pins[name]))
        self.assertFalse(g.circuit.error)
        self.assertEqual((g.power_clue, g.hints), (None, 1))
        g.review(1)
        self.assertEqual(g.speech(), g.level.hints[0])
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.power_clue.pin, g.hints), ("P-", 1))
