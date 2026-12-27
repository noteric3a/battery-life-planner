"""Teach from checked Nano pins without editing the player's circuit."""

from unittest.mock import patch

from battery_quest.common.wiring import LOWER_MINUS, hole, normalized_wire
from battery_quest.island import gate_display, island_monitor, island_sheet, nano_hint
from battery_quest.island.campaign import board_text
from battery_quest.island.island_editor import part_tip
from battery_quest.island.island_hint import STRIP_ZOOM
from battery_quest.island.island_parts import nano_face, nano_pad
from battery_quest.island.island_troubleshooting import checked_contact
from tests.island.test_board_workspace import BUILDS, BoardWindowFixture, board, build, pg


class NanoHintPlay(BoardWindowFixture):
    def install(self, level, plan, *, spare=False, steady=False):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
        self.begin(level)
        for wire in build(self.g.pins, plan, alternate=spare):
            if wire not in self.g.wires:
                self.link(*wire)

    def link(self, a, b):
        for end in (a, b):
            self.use(board.point(end), delay=.07)
        self.assertIn(normalized_wire(a, b), self.g.wires)

    def check(self):
        self.key(pg.K_RETURN, delay=.25)
        if self.g.mode == "flow":
            self.key(pg.K_SPACE)
        self.assertEqual(self.g.mode, "play")
        self.assertTrue(self.g.alert and self.g.indication)

    def state(self):
        g = self.g
        return (g.snapshot(), g.bits.copy(), g.stage, g.past[:], g.future[:], g.hints,
                g.best.copy(), g.view.crop.copy(), g.checked_hole, g.marked_case,
                g.indication, g.message, g.drafts.path.read_bytes())

    def explain(self, pin, choices, spoiler):
        g = self.g
        self.check()
        self.assertEqual(checked_contact(g), g.pins[pin])
        self.assertEqual(g.indication[0], board.point(g.pins[pin]))
        self.assertNotIn(spoiler, g.message)
        self.assertNotIn(spoiler, g.indication[2])
        before = self.state()
        self.key(pg.K_h, delay=.84)
        visit = g.hint_visit
        self.assertIsNotNone(visit)
        self.assertEqual((visit.target, visit.page), (g.pins[pin], 0))
        practice = visit.illustration
        self.assertIsInstance(practice, nano_hint.NanoPractice)
        self.assertEqual((practice.pin, practice.pins, practice.choice), (pin, choices, None))
        self.assertEqual(len(practice.controls), len(choices))
        self.assertEqual(len(practice.contacts), len(choices))
        return visit, practice, before

    def finish(self, before):
        self.key(pg.K_ESCAPE, delay=.84)
        self.assertIsNone(self.g.hint_visit)
        self.assertEqual(self.state(), before)

    def test_detail_uses_the_real_holes_and_letters_without_joining_adjacent_targets(self):
        for n, pin, remove, names in ((15, "G", "- G, ", ("V", "G")),
                                      (15, "I", "A I, ", ("E", "I")),
                                      (16, "J", "B J, ", ("E", "J", "I"))):
            with self.subTest(pin=pin):
                self.install(n, BUILDS[n].replace(remove, ""), spare=True, steady=True)
                visit, practice, before = self.explain(pin, names, "Wire A to I")
                self.key(pg.K_RETURN)
                header = practice.header
                original = nano_face(not practice.power)
                self.assertTrue(original.get_rect().contains(header.crop))
                if len(names) == 2:
                    first, last = header.contacts
                    self.click(((first.centerx + last.centerx) // 2, first.centery))
                    self.assertIsNone(practice.choice)
                for i, alias in enumerate(names):
                    pad = header.contacts[i]
                    self.assertGreaterEqual(min(pad.size) // 2, 44)
                    self.assertGreaterEqual(header.controls[i].h // 2, 36)
                    self.assertEqual(header.targets[i].collidelistall(header.targets), [i])
                    self.assertTrue(header.view.contains(header.targets[i]))
                    self.click(header.tags[i].center)
                    self.assertEqual(practice.choice, i)
                    self.assertEqual(visit.reaction.mark, "bulb" if alias == pin else "?")
                    # A leader line or highlight must leave the actual hole visible.
                    x, y = nano_pad(original.get_rect(), alias)
                    source = original.subsurface((x - 3, y - 3, 7, 7))
                    expected = pg.transform.scale_by(source, 6)
                    seen = self.g.c.screen.subsurface(expected.get_rect(center=pad.center))
                    self.assertEqual(pg.image.tobytes(seen, "RGB"), pg.image.tobytes(expected, "RGB"))
                self.finish(before)

    def test_missing_each_power_pin_keeps_the_other_rail_and_runs_an_isolated_comparison(self):
        for pin, remove, steady in (("G", "- G, ", False), ("V", "+ V, ", True)):
            with self.subTest(pin=pin):
                self.install(15, BUILDS[15].replace(remove, ""), spare=not steady, steady=steady)
                g = self.g
                self.assertEqual(g.circuit.controller_fault, (pin, "-" if pin == "G" else "+"))
                self.assertIsNone(g.live.levels.get("E"))
                with (patch.object(board_text, "show", wraps=board_text.show) as small,
                      patch.object(g.c, "text", wraps=g.c.text) as regular,
                      patch.object(gate_display, "center", wraps=gate_display.center) as chip):
                    self.frame(.2)
                captions = [call.args[2] for call in small.call_args_list]
                captions.extend(call.args[0] for call in regular.call_args_list)
                self.assertIn(f"Where does {pin} lead?", captions)
                self.assertNotIn(g.circuit.supply_step(*g.circuit.controller_fault), captions)
                module = next(m for m in g.level.modules if m.is_controller)
                labels = [call.args[1] for call in chip.call_args_list]
                self.assertIn(f"Check {pin}", labels)
                self.assertIn("?", labels)
                self.assertEqual(island_monitor.nano_reading(g, module, pin)[0], "Open")
                for text in (*labels, part_tip(module, g.circuit)):
                    self.assertNotRegex(str(text), r"to [−+]")
                self.key(pg.K_h)
                self.assertIsNone(g.hint_visit)
                visit, practice, before = self.explain(pin, ("V", "G"), f"Connect {pin} to")
                self.assertEqual(g.message, g.circuit.error)
                self.assertIn(f"power missing at {pin}", g.message)
                correct = practice.pins.index(pin)
                wrong = 1 - correct
                self.player.meter_key(pg.K_RETURN)
                self.player.meter_key(pg.K_1 + correct)
                self.press(practice.contacts[correct].center)
                self.release(practice.contacts[correct].center)
                self.assertEqual(visit.page, 1)
                self.assertIsNone(practice.choice)
                self.frame(.04)
                self.key(pg.K_1 + correct, repeat=True)
                self.key(pg.K_1 + correct, mod=pg.KMOD_CTRL)
                self.assertIsNone(practice.choice)
                self.click(practice.contacts[wrong].center)
                self.assertEqual((practice.choice, visit.reaction.mark), (wrong, "?"))
                self.key((pg.K_KP1, pg.K_KP2)[correct])
                self.assertEqual((practice.choice, practice.reply().mark), (correct, "bulb"))
                self.assertEqual(self.state(), before)
                self.finish(before)
                rail = "-" if pin == "G" else "+"
                self.link(g.pins[rail], g.pins[pin])
                self.assertFalse(g.circuit.error)
                self.key(pg.K_1)
                self.assertEqual(g.live.levels["E"], 1)

    def test_wrong_ground_beats_open_power_until_the_wire_is_removed(self):
        g = self.g
        self.install(16, BUILDS[16].replace("+ V, - G, ", ""), spare=True)
        module = next(m for m in g.level.modules if m.is_controller)
        self.link(g.pins["+"], g.pins["G"])
        self.assertFalse(g.circuit.short)
        self.assertEqual(g.circuit.controller_fault, ("G", "-"))
        self.assertEqual(g.circuit.fault_wire, normalized_wire(g.pins["+"], g.pins["G"]))
        self.assertEqual([island_monitor.nano_reading(g, module, p)[0] for p in "VGE"],
                         ["Open", "Wrong", "Check G"])
        for note in (g.circuit.error, part_tip(module, g.circuit),
                     island_sheet.nano_path(g, module, *gate_display.gate_values(g, module))):
            self.assertIn("Separate G", note)
            self.assertNotIn("Connect", note)
        before = self.state()
        g.datasheet(module)
        self.frame()
        self.key(pg.K_n)
        self.assertEqual(g.nano_lab.focus, "G")
        self.assertIn("wrong source", g.nano_lab.line(g, g.nano_lab.readings(g)))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.state(), before)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.circuit.controller_fault, ("V", "+"))
        self.link(g.pins["-"], g.pins["G"])
        self.link(g.pins["+"], g.pins["V"])
        self.assertFalse(g.circuit.error)
        self.assertTrue(all(row.passed for row in g.circuit.rows))
        self.key(pg.K_1)
        self.assertTrue(g.is_lit("L"))

    def test_wrong_ground_and_unknown_output_stay_readable_with_mouse_and_socket_cursor(self):
        g = self.g
        self.install(16, BUILDS[16].replace("+ V, - G, ", "+ G, "))
        module = next(m for m in g.level.modules if m.is_controller)

        def footer():
            with (patch.object(board_text, "show", wraps=board_text.show) as rows,
                  patch.object(g.c, "text", wraps=g.c.text) as lines):
                self.frame(.62)
            items = [c.args[2] for c in rows.call_args_list if c.args[1][1] >= 675]
            items.extend(c.args[0] for c in lines.call_args_list if c.args[2] >= 675)
            return " ".join(items)

        for pin, note in (("G", "Wrong source"), ("E", "? Check G")):
            before = self.state()
            self.move(self.ui.project(board.point(g.pins[pin])))
            self.frame(.12)
            mouse = footer()
            self.assertIn(note, mouse)
            self.assertNotIn("0 V return", mouse)
            self.key(pg.K_w)
            self.assertEqual(self.ui.contacts.target, g.pins[pin])
            aimed = footer()
            self.assertIn("Start wire", aimed)
            self.assertIn(note, aimed)
            self.key(pg.K_d)
            self.assertIs(g.sheet_module, module)
            self.key(pg.K_ESCAPE)
            if self.ui.contacts.target:
                self.key(pg.K_ESCAPE)
            self.assertIsNone(g.start)
            self.assertEqual(self.state(), before)
            self.key(pg.K_F2, .72)

    def test_free_row_loses_its_question_only_when_powered_and_conflict_overrides_both(self):
        g = self.g
        self.install(15, BUILDS[15].replace("- G, ", ""), steady=True)
        module = next(m for m in g.level.modules if m.is_controller)
        lower = hole(0, 1, LOWER_MINUS)
        self.link(g.pins["G"], lower)

        def readings():
            return [island_monitor.nano_reading(g, module, p)[0] for p in "VGE"]

        self.assertEqual(readings(), ["5 V", "Row off", "Need G"])
        self.assertEqual(g.pin_readout("G"), "Row off")
        self.assertEqual(g.circuit.fault_hole, lower)
        self.assertNotIn("top", g.circuit.error)
        self.link(g.pins["-"], lower)
        self.assertEqual(readings(), ["5 V", "0 V", "Out = 0"])
        self.assertEqual(g.pin_readout("G"), "0 V")
        self.assertFalse(g.circuit.error)
        self.link(g.pins["+"], lower)
        self.assertTrue(g.circuit.short)
        self.assertEqual(readings(), ["Conflict"] * 3)
        self.assertEqual([g.pin_readout(p) for p in "VGE"], ["Conflict"] * 3)
        with patch.object(gate_display, "center", wraps=gate_display.center) as chip:
            self.frame()
        labels = [call.args[1] for call in chip.call_args_list]
        self.assertIn("Conflict", labels)
        self.assertEqual(labels.count("!"), 2)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(readings(), ["5 V", "0 V", "Out = 0"])

    def test_open_d2_and_d3_choices_follow_only_the_actual_input(self):
        for level, pin, remove, choices in ((15, "I", "A I, ", ("E", "I")),
                                            (16, "J", "B J, ", ("E", "J", "I"))):
            with self.subTest(pin=pin):
                self.install(level, BUILDS[level].replace(remove, ""), spare=True)
                g = self.g
                self.assertEqual(g.circuit.floating_input, pin)
                self.assertIsNone(g.live.levels.get(pin))
                _, practice, before = self.explain(pin, choices, "Wire A to I" if pin == "I" else "Wire B to J")
                self.key(pg.K_RETURN)
                self.click(practice.controls[0].center)
                self.assertEqual((practice.choice, practice.reply().mark), (0, "?"))
                self.click(practice.contacts[1].center)
                self.assertEqual((practice.choice, practice.reply().mark), (1, "bulb"))
                self.finish(before)
                self.link(g.pins["A" if pin == "I" else "B"], g.pins[pin])
                self.assertFalse(g.circuit.error)

    def test_zoom_follows_the_checked_pin_and_distinguishes_unknown_from_zero(self):
        for n, pin, remove, expected in (
                (15, "V", "+ V, ", {"V": None, "G": 0}),
                (15, "G", "- G, ", {"V": 1, "G": None}),
                (15, "I", "A I, ", {"E": None, "I": None}),
                (16, "J", "B J, ", {"E": None, "J": None, "I": 0})):
            with self.subTest(pin=pin):
                self.install(n, BUILDS[n].replace(remove, ""), spare=True, steady=pin in ("V", "J"))
                visit, practice, before = self.explain(pin, tuple(expected), "Wire A to I")
                self.key(pg.K_RETURN)
                wrong = next(i for i, name in enumerate(practice.pins) if name != pin)
                self.click(practice.contacts[wrong].center)
                self.assertEqual(visit.reaction.mark, "?")
                self.player.meter_key(pg.K_RETURN)
                self.player.meter_key(pg.K_z)
                self.assertFalse(visit.zoomed)
                self.frame(.3)
                self.click(STRIP_ZOOM.center)
                self.assertTrue(visit.zoomed)
                view = visit.zoom_view.part_map
                self.assertEqual((view.pin, view.pins, view.readings), (pin, tuple(expected), expected))
                self.assertTrue(board.BOARD.contains(view.crop))
                for name in expected:
                    self.assertTrue(view.crop.collidepoint(board.point(self.g.pins[name])))
                self.key(pg.K_z)
                self.assertFalse(visit.zoomed)
                self.finish(before)

    def test_zoom_uses_current_buttons_even_when_check_tried_a_different_row(self):
        self.install(16, BUILDS[16].replace("A I, B J", "A J, B I"))
        visit, _, before = self.explain("I", ("E", "J", "I"), "Wire A to I")
        self.assertEqual(self.g.marked_case.inputs, "01")
        self.assertEqual(self.g.bits, {"A": 0, "B": 0})
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.key(pg.K_z)
        view = visit.zoom_view.part_map
        self.assertEqual(view.readings, {"E": 0, "J": 0, "I": 0})
        self.assertIn("A = 0 and B = 0", view.note)
        self.finish(before)

    def test_crossed_input_keeps_the_actual_test_case_and_both_leads(self):
        g = self.g
        self.install(16, BUILDS[16].replace("A I, B J", "A J, B I"), spare=True)
        self.assertEqual(g.circuit.signal_source(g.circuit.nodes["I"]), "B")
        visit, practice, before = self.explain("I", ("E", "J", "I"), "Wire A to I")
        self.assertEqual(g.marked_case.pin, "I")
        self.key(pg.K_RETURN)
        self.key(pg.K_2)
        self.assertEqual((practice.choice, visit.reaction.mark), (1, "?"))
        self.click(practice.controls[2].center)
        self.assertEqual((practice.choice, visit.reaction.mark), (2, "bulb"))
        self.key(pg.K_LEFT)
        self.key(pg.K_1)
        self.assertEqual((visit.page, practice.choice), (0, 2))
        self.finish(before)
        self.assertTrue(g.circuit.failed_cases)

    def test_wrong_feed_unpowered_rail_and_short_keep_their_own_diagnosis(self):
        for fault in ("wrong feed", "unpowered rail", "short"):
            with self.subTest(fault=fault):
                self.install(15, BUILDS[15].replace("- G, ", ""))
                g = self.g
                if fault == "wrong feed":
                    self.link(g.pins["+"], g.pins["G"])
                    self.assertEqual(g.circuit.wrong_feed("G", "-"), "+")
                elif fault == "unpowered rail":
                    self.link(g.pins["G"], hole(0, board.RAIL_COLUMNS[2], LOWER_MINUS))
                    self.assertEqual(g.circuit.missing_feed, "-")
                else:
                    self.link(g.pins["+"], g.pins["-"])
                    self.assertTrue(g.circuit.short)
                self.check()
                target = g.marked_hole
                self.assertIsNone(nano_hint.nano_at(g, target))
                rendered = g.message + " " + g.indication[2]
                self.assertIn({"wrong feed": "Separate", "unpowered rail": "no supply", "short": "Short"}[fault], rendered)
                before = self.state()
                self.key(pg.K_h, delay=.84)
                self.assertIsNotNone(g.hint_visit)
                self.assertNotIsInstance(g.hint_visit.illustration, nano_hint.NanoPractice)
                self.finish(before)
