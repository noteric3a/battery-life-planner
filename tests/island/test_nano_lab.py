"""The pin map follows physical headers. Exploring a copy never edits the board."""

from unittest.mock import patch

from battery_quest.common.wiring import LOWER_PLUS, hole
from battery_quest.island import island_guide, nano_lab as lab, nano_sheet
from battery_quest.island.gate_focus import PRACTICE
from battery_quest.island.island_circuit import MCU_PROGRAMS, programmed_output
from tests.island.test_board_workspace import BoardWindowFixture, BUILDS, board, build, pg


class NanoMap(BoardWindowFixture):
    def circuit(self, number, swap=False, omit=None):
        self.begin(number)
        g = self.g
        plan = BUILDS[number]
        if swap:
            plan = plan.replace("A I, B J", "A J, B I")
        g.wires = {pair: "Auto" for pair in build(g.pins, plan) if not omit or g.pins[omit] not in pair}
        g.update()
        self.frame()
        return g

    def state(self):
        g = self.g
        return (g.snapshot(), g.bits.copy(), g.start, g.marked_case, g.indication, g.hints,
                g.stage, g.best.copy(), g.past[:], g.future[:], g.program, g.view.crop.copy())

    def enter(self):
        g = self.g
        g.datasheet(next(m for m in g.level.modules if m.is_controller))
        self.frame()
        self.click(lab.OPEN.center)
        self.assertEqual(g.mode, "nano_lab")
        return g.nano_lab

    def test_direct_practice_from_each_header_uses_the_physical_nano_without_waiting(self):
        for number in (15, 17):
            g = self.circuit(number)
            index = next(i for i, m in enumerate(g.level.modules) if m.is_controller)
            nano = g.level.modules[index]
            for guide in (False, True):
                if guide:
                    self.key(pg.K_F2)
                before = self.state()
                for pin in (None, *nano.terminals):
                    with self.subTest(number=number, guide=guide, pin=pin):
                        point = board.point(g.pins[pin]) if pin else board.body(g, index).center
                        self.move(self.ui.project(g.view.screen(point)))
                        self.player.meter_key(pg.K_d)
                        self.assertEqual(g.mode, "sheet")
                        self.assertIs(g.sheet_module, nano)
                        self.player.meter_key(pg.K_n)
                        self.frame()
                        self.assertEqual(g.mode, "sheet")
                        self.key(pg.K_1)
                        self.key(pg.K_n)
                        self.assertIs(g.nano_lab.module, nano)
                        self.key(pg.K_ESCAPE)
                        self.key(pg.K_ESCAPE)
                        self.assertEqual((g.mode, self.ui.panels, self.state()), ("play", guide, before))
                if guide:
                    self.key(pg.K_F2)

    def test_try_nano_dwell_and_handoff_to_a_neighbor_keep_the_live_monitor(self):
        g = self.circuit(17)
        nano = next(i for i, m in enumerate(g.level.modules) if m.is_controller)
        gate = next(m for m in g.level.modules if m.op == "OR")
        before = self.state()
        self.move(self.ui.project(board.body(g, nano).center))
        self.frame(.02)
        self.assertNotIn(PRACTICE, [r for r, _ in g.c.targets])
        self.frame(.4)
        self.assertIn(PRACTICE, [r for r, _ in g.c.targets])
        self.assertIsNone(g.inspected_gate)
        self.move(self.ui.project(PRACTICE.center))
        self.frame(.3)
        self.use(PRACTICE.center)
        self.assertIs(g.sheet_module, g.level.modules[nano])
        self.key(pg.K_ESCAPE)
        self.move(self.ui.project(board.point(g.pins["J"])))
        self.frame(.02)
        self.frame(.4)
        self.assertIn(PRACTICE, [r for r, _ in g.c.targets])
        self.move(self.ui.project(board.point(g.pins[gate.pins[0]])))
        self.frame(.07)
        self.assertNotIn(PRACTICE, [r for r, _ in g.c.targets])
        self.key(pg.K_d)
        self.assertIs(g.sheet_module, gate)
        self.key(pg.K_ESCAPE)
        self.move(self.ui.project(board.point(g.pins["V"])))
        self.key(pg.K_d)
        self.assertIs(g.sheet_module, g.level.modules[nano])
        self.key(pg.K_ESCAPE)
        self.assertFalse(g.gate_focus.pinned)
        self.assertEqual(self.state(), before)

    def test_shortcut_waits_for_the_board_and_leaves_a_loose_lead_alone(self):
        g = self.circuit(15, omit="G")
        pin = self.ui.project(board.point(g.pins["G"]))
        self.move(pin)
        self.key(pg.K_F1)
        self.player.meter_key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.drawn_mode), ("play", "controls"))
        self.key(pg.K_d)
        self.assertEqual(g.mode, "play")
        self.move(pin)
        self.key(pg.K_d)
        self.assertEqual(g.mode, "sheet")
        self.key(pg.K_ESCAPE)
        self.use(board.point(g.pins["-"]))
        before = self.state()
        self.move(pin)
        self.frame(.05)
        self.frame(.5)
        self.assertNotIn(PRACTICE, [r for r, _ in g.c.targets])
        self.key(pg.K_d)
        self.assertEqual((g.mode, self.state()), ("play", before))
        self.click(pin)
        self.assertEqual(g.live.levels["E"], 0)

    def test_settings_cover_blocks_only_hidden_nano_shortcuts_on_the_second_board(self):
        self.begin(16)
        g = self.g
        index = next(i for i, m in enumerate(g.level.modules) if m.is_controller)
        g.set_page(1)
        g.slots[index] = max(board.positions(g.level.modules[index], 1), key=lambda s: s[1])
        g.update()
        self.frame()
        body = board.body(g, index)
        for covered, x in ((True, body.centerx), (False, body.left + 10)):
            point = self.ui.project((x, body.centery))
            self.move(point)
            self.key(pg.K_F10)
            self.assertEqual(any(r.collidepoint(point) for r in self.app.settings_covers), covered)
            self.player.meter_key(pg.K_ESCAPE)
            self.player.meter_key(pg.K_d)
            if covered:
                self.assertEqual(g.mode, "play")
                self.frame()
                self.move(point)
                self.player.meter_key(pg.K_d)
            self.assertEqual(g.mode, "sheet")
            self.assertIs(g.sheet_module, g.level.modules[index])
            self.frame()
            self.key(pg.K_ESCAPE)
            self.assertEqual(g.page, 1)

    def test_sheet_keys_press_the_corresponding_switch_and_only_copy_painted_inputs(self):
        g = self.circuit(16, swap=True)
        self.key(pg.K_1)
        before = self.state()
        g.datasheet(next(m for m in g.level.modules if m.is_controller))
        self.frame()
        top = island_guide.practice_area(g.level).top + 64
        copy = nano_sheet.copy_button(top)
        self.assertEqual(g.pin_setting, 1)  # I sees B off, J sees A on.
        self.assertNotIn(copy, [r for r, _ in g.c.targets])
        self.player.meter_key(pg.K_KP1)
        self.assertEqual(g.c.press_point, nano_sheet.card(top, "I").center)
        self.player.meter_key(pg.K_b)
        self.assertEqual(g.pin_setting, 3)  # Copy has not appeared yet.
        self.frame()
        self.assertIn((copy, g.copy_nano), g.c.targets)
        self.key(pg.K_b, mod=pg.KMOD_CTRL)
        self.assertEqual(g.pin_setting, 3)
        self.key(pg.K_b)
        self.assertEqual(g.pin_setting, 1)
        self.player.meter_key(pg.K_2)
        self.assertEqual(g.c.press_point, nano_sheet.card(top, "J").center)
        self.frame()
        self.assertEqual(g.pin_setting, 0)
        self.click(nano_sheet.advance(top).center)
        self.assertEqual(g.pin_setting, 1)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.state(), before)

    def test_sheet_experiments_have_large_separate_targets_even_without_a_supply(self):
        for number in (15, 16, 17, 20, 38, 39, 42, 48, 50):
            with self.subTest(number=number):
                g = self.circuit(number, omit="G")
                module = next(m for m in g.level.modules if m.is_controller)
                g.datasheet(module)
                self.frame()
                top = island_guide.practice_area(g.level).top + 64
                self.assertEqual(g.pin_setting, 0)
                rects = [r for r, _ in g.c.targets]
                for pin in module.pins[2:-1]:
                    card = nano_sheet.card(top, pin)
                    self.assertGreaterEqual(card.w // 2, 90)
                    self.assertGreaterEqual(card.h // 2, 38)
                    self.assertEqual([r for r in rects if card.colliderect(r)], [card])
                    self.click(card.center)
                self.assertEqual(g.pin_setting, 3 if "J" in module.pins else 1)
                self.assertNotIn(nano_sheet.copy_button(top), [r for r, _ in g.c.targets])
                self.key(pg.K_b)
                self.assertEqual(g.pin_setting, 3 if "J" in module.pins else 1)
                self.assertIsNone(g.live.levels.get("E"))
                self.key(pg.K_ESCAPE)

    def test_missing_ground_can_be_explored_while_holding_the_real_lead(self):
        g = self.circuit(15, omit="G")
        self.assertEqual(g.bits["A"], 0)
        self.use(board.point(g.pins["-"]))
        before = self.state()
        demo = self.enter()
        self.assertEqual(demo.focus, "G")
        self.assertIsNone(demo.readings(g)["E"])
        self.assertIn("return", demo.line(g, demo.readings(g)))
        self.key(pg.K_p)
        self.assertEqual(demo.readings(g)["E"], 0)
        self.click(lab.nano_pad(lab.NANO, "I"))
        self.assertEqual(demo.readings(g)["E"], 1)
        self.key(pg.K_g)
        self.assertEqual(demo.seen, {0, 1, None})
        self.assertTrue(demo.finished)
        self.assertIsNone(demo.readings(g)["E"])
        self.key(pg.K_v)
        self.key(pg.K_g)
        self.assertIsNone(demo.readings(g)["E"])
        self.key(pg.K_v)
        self.assertEqual(demo.readings(g)["E"], 1)
        self.click(lab.BOARD.center)
        self.assertIsNone(demo.readings(g)["E"])
        self.click(lab.BACK.center)
        self.assertEqual((g.mode, g.pin_setting), ("sheet", 0))
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.state(), before)
        self.use(board.point(g.pins["G"]))
        self.assertEqual(g.live.levels["E"], 0)
        self.key(pg.K_1)
        self.assertEqual(g.live.levels["E"], 1)

    def test_swapped_wires_show_their_real_sources_and_all_four_practice_pairs(self):
        g = self.circuit(16, swap=True)
        self.key(pg.K_1)
        before = self.state()
        demo = self.enter()
        self.assertEqual(demo.readings(g), {"V": 1, "G": 0, "I": 0, "J": 1, "E": 0})
        for pin, driver in (("I", "B"), ("J", "A")):
            self.click(lab.nano_pad(lab.NANO, pin))
            self.assertIn(driver + " feeds", demo.line(g, demo.readings(g)))
        self.key(pg.K_p)
        pairs = {}
        for key in (pg.K_KP1, pg.K_2, pg.K_1, pg.K_KP2):
            self.key(key)
            pins = demo.readings(g)
            pairs[pins["I"], pins["J"]] = pins["E"]
        self.assertEqual(pairs, {(0, 0): 0, (0, 1): 0, (1, 0): 1, (1, 1): 0})
        self.key(pg.K_b)
        self.assertEqual(demo.readings(g)["J"], 1)
        self.assertEqual(self.state(), before)

    def test_only_the_visible_pads_and_cards_toggle_the_copy_and_credit_survives_review(self):
        g = self.circuit(16)
        before = self.state()
        demo = self.enter()
        self.click(lab.TRY.center)
        for pin, pad in demo.pads.items():
            self.assertEqual(pad.center, lab.nano_pad(lab.NANO, pin))
            self.assertEqual(pad.collidelistall(list(demo.pads.values())), [demo.pins.index(pin)])
            self.assertTrue(g.c.screen.get_at(pad.topleft) in (pg.Color(lab.EDGE), pg.Color(lab.WHITE)))
            self.assertGreaterEqual(lab.CARDS[pin].height, 88)
        for pin in "EJI":
            pad = demo.pads[pin]
            self.click((pad.centerx, pad.bottom + 2))
            self.click((pad.right, pad.centery))
        self.assertEqual((demo.setting, demo.seen), (0, {0}))
        self.click(demo.pads["I"].center)
        self.assertEqual(demo.readings(g)["E"], 1)
        self.click(lab.CARDS["G"].center)
        self.assertTrue(demo.finished and demo.celebrating)
        self.click(lab.NEXT.center)
        self.assertFalse(demo.celebrating)
        self.assertTrue(demo.finished)
        self.assertIn("paused", demo.line(g, demo.readings(g)))
        self.click(lab.BOARD.center)
        self.assertEqual(demo.readings(g)["G"], 0)
        self.click(lab.TRY.center)
        self.assertTrue(demo.finished)
        self.assertIsNone(demo.readings(g)["G"])
        self.click(lab.BACK.center)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.state(), before)

    def test_fixed_block_input_has_no_button_and_stays_on_its_rail(self):
        for rail, voltage, bit in (("+", "5 V", 1), ("-", "0 V", 0)):
            g = self.circuit(16, omit="J")
            g.wires[g.pins["J"], g.pins[rail]] = "Auto"
            g.update()
            for signal in (0, 1):
                demo = self.enter()
                self.key(pg.K_2)
                values = demo.readings(g)
                self.assertEqual((values["I"], values["J"], values["E"]), (signal, bit, signal if not bit else 0))
                self.assertIn(f"{voltage} feeds D3", demo.line(g, values))
                self.key(pg.K_ESCAPE)
                self.key(pg.K_ESCAPE)
                self.key(pg.K_1)

    def test_unrelated_output_conflict_pauses_readings_without_accusing_either_power_pin(self):
        g = self.circuit(16)
        g.wires[g.pins["A"], g.pins["B"]] = "Auto"
        g.update()
        demo = self.enter()
        self.assertEqual(demo.conflict, ("A", "B"))
        self.assertFalse(demo.faults)
        self.assertEqual(set(demo.readings(g).values()), {None})
        self.assertIn("A and B", demo.line(g, demo.readings(g)))
        self.key(pg.K_p)
        self.assertIsNone(demo.conflict)
        self.assertEqual(demo.readings(g)["E"], 0)
        self.key(pg.K_b)
        self.assertEqual(demo.conflict, ("A", "B"))

    def test_each_practice_program_matches_the_loaded_program_and_has_reachable_goals(self):
        g = self.circuit(38)
        for program in MCU_PROGRAMS:
            with self.subTest(program=program):
                g.program = program
                g.update()
                demo = self.enter()
                self.assertEqual(demo.readings(g)["E"], g.live.levels["E"])
                self.key(pg.K_p)
                for _ in range(2):
                    self.key(pg.K_1)
                    self.assertEqual(demo.readings(g)["E"], programmed_output(program, demo.setting))
                self.key(pg.K_v)
                self.assertEqual(demo.seen, set(demo.goals))
                self.key(pg.K_ESCAPE)
                self.key(pg.K_ESCAPE)

    def test_wrong_feed_spare_and_conflict_never_appear_as_ground(self):
        for source in ("+", "spare", "short"):
            g = self.circuit(15, omit="G")
            target = hole(0, 4, LOWER_PLUS) if source == "spare" else g.pins["+"]
            g.wires[g.pins["G"], target] = "Auto"
            if source == "short":
                g.wires[g.pins["-"], target] = "Auto"
            g.update()
            demo = self.enter()
            self.key(pg.K_g)
            values = demo.readings(g)
            self.assertIsNone(values["E"])
            self.assertIsNone(values["G"])
            self.assertEqual(demo.faults, {"G": "Wrong feed"} if source == "+" else {})
            self.assertIn({"+": "wrong", "spare": "return", "short": "conflict"}[source], demo.line(g, values))
            self.key(pg.K_ESCAPE)
            self.key(pg.K_ESCAPE)

    def test_shortcuts_wait_for_their_panel_and_reduced_motion_is_still(self):
        g = self.circuit(16)
        g.datasheet()
        self.frame()
        self.player.meter_key(pg.K_n)
        self.player.meter_key(pg.K_p)
        self.frame()
        demo = g.nano_lab
        self.assertFalse(demo.practice)
        self.player.meter_key(pg.K_p)
        self.player.meter_key(pg.K_1)
        self.frame()
        self.assertTrue(demo.practice)
        self.assertEqual(demo.setting, 0)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.key(pg.K_1, repeat=True)
        self.assertEqual(demo.setting, 0)
        self.key(pg.K_RIGHT)
        self.assertEqual(demo.focus, "J")
        self.key(pg.K_LEFT)
        self.assertEqual(demo.focus, "I")
        with patch.object(lab, "moving_bit", wraps=lab.moving_bit) as travel:
            self.key(pg.K_1, delay=.16)
            self.assertTrue(travel.called)
            travel.reset_mock()
            g.c.reduced_motion = self.app.settings["reduced_motion"] = True
            self.key(pg.K_2, delay=.16)
            self.frame(1.4)
            self.assertFalse(travel.called)
        self.player.meter_key(pg.K_ESCAPE)
        self.player.meter_key(pg.K_1)
        self.frame()
        self.assertEqual((g.mode, g.pin_setting), ("sheet", 0))

    def test_all_leads_remain_distinct_from_each_other_and_meet_the_printed_pads(self):
        paths = []
        for pin in "VGIJE":
            path = lab.pin_path(pin)
            self.assertIn(lab.nano_pad(lab.NANO, pin), (path[0], path[-1]))
            layer = pg.Surface((1280, 784), pg.SRCALPHA)
            pg.draw.lines(layer, "white", False, path, 7)
            pg.draw.circle(layer, "white", lab.nano_pad(lab.NANO, pin), 16)
            mask = pg.mask.from_surface(layer)
            for previous in paths:
                self.assertIsNone(previous.overlap(mask, (0, 0)))
            paths.append(mask)
