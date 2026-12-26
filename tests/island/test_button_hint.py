"""A checked button, its practice copy, and the signals the real solver can read."""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from battery_quest.common.wiring import LOWER_PLUS, hole
from battery_quest.island import button_hint
from battery_quest.island.island_circuit import Circuit, pin_holes
from tests.island.test_board_workspace import ALL_LEVELS, BUILDS, BoardWindowFixture, board, build, pg


class ButtonModel(TestCase):
    def test_the_four_observations_match_the_real_button_bank_in_both_routings(self):
        level = ALL_LEVELS[8]
        pins = pin_holes(level, range(len(level.modules)))
        for powered in (False, True):
            for alternate in (False, True):
                wires = build(pins, BUILDS[8], alternate, power_buttons=powered)
                circuit = Circuit(level, pins, wires)
                for row in circuit.rows:
                    for pin, position in zip(("A", "B"), row.inputs, strict=True):
                        practice = button_hint.ButtonPractice(pin, "PWR", position == "1")
                        practice.powered = powered
                        self.assertEqual(practice.bit, row.levels.get(pin))

    def test_wrong_supply_and_spare_rail_have_distinct_clues_and_short_takes_priority(self):
        level = ALL_LEVELS[7]
        pins = pin_holes(level, range(len(level.modules)))
        base = build(pins, BUILDS[7], power_buttons=False)

        def check(*extras):
            circuit = Circuit(level, pins, [*base, *extras])
            game = SimpleNamespace(circuit=circuit, pins=pins, bits={"A": 0},
                                   live=circuit.rows[0] if circuit.rows else None, marked_case=None)
            return button_hint.button_at(game, circuit.fault_hole)

        conflict = (pins["PWR"], pins["-"])
        bad = check(conflict)
        self.assertIn("wrong path", bad.lines[0])
        self.assertEqual(bad.conflict, "-")
        spare = check((pins["PWR"], hole(0, 3, LOWER_PLUS)))
        self.assertIn("rail has no supply", spare.lines[0])
        self.assertIsNone(check(conflict, (pins["-"], pins["+"])))
        self.assertIsNone(check((pins["PWR"], pins["+"])))


class ButtonHelp(BoardWindowFixture):
    def open(self, number, held=None):
        self.begin(number)
        g = self.g
        for lead in build(g.pins, BUILDS[number], power_buttons=False):
            for end in lead:
                self.use(board.point(end), delay=.04)
        if held is not None:
            index = next(i for i, m in enumerate(g.level.modules) if m.is_button and held in m.pins)
            face = dict(board.button_faces(g, index))[held].center
            with patch.object(pg.key, "get_mods", return_value=pg.KMOD_SHIFT):
                self.use(face)
            self.assertEqual(g.bits[held], 1)
        self.key(pg.K_RETURN)
        self.assertTrue(g.alert)
        self.assertNotIn("top +", g.message)
        self.assertIsNone(button_hint.button_at(g, g.pins["A"]))
        self.before = self.state()
        self.key(pg.K_h, delay=.86)
        visit = g.hint_visit
        self.assertEqual(visit.target, g.pins["PWR"])
        self.assertIsInstance(visit.illustration, button_hint.ButtonPractice)
        return visit, visit.illustration

    def state(self):
        g = self.g
        return g.snapshot(), g.bits.copy(), g.past[:], g.future[:], g.hints, g.stage, g.best.copy(), g.view.crop.copy()

    def test_held_second_button_survives_mixed_controls_and_spending_no_star(self):
        visit, practice = self.open(8, "B")
        self.assertEqual((practice.pin, practice.state, practice.bit), ("B", (False, True), None))
        self.player.meter_key(pg.K_RETURN)
        self.player.meter_key(pg.K_1)
        self.frame()
        self.assertFalse(practice.powered)
        self.key(pg.K_1, repeat=True)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.assertFalse(practice.powered)
        self.click(button_hint.CONTACTS[1].center)
        self.assertIsNone(practice.bit)
        self.key(pg.K_KP1)
        self.assertEqual(practice.bit, 0)
        self.click(button_hint.CONTROLS[1].center)
        self.assertEqual(practice.bit, 1)
        self.assertEqual(len(practice.seen), 4)
        self.assertIn("All four", visit.current_line)
        self.key(pg.K_RIGHT)
        self.key(pg.K_LEFT)
        self.assertEqual((practice.bit, visit.current_line), (1, practice.lines[1]))
        self.key(pg.K_ESCAPE, delay=.86)
        self.assertIsNone(self.g.hint_visit)
        self.assertEqual(self.before, self.state())
        for pin in ("PWR", "+"):
            self.use(board.point(self.g.pins[pin]))
        self.assertEqual(self.g.live.levels["B"], 1)

    def test_power_and_output_have_separate_pulses_and_never_tick_real_memory(self):
        visit, practice = self.open(40)
        self.key(pg.K_RETURN)
        with patch.object(button_hint, "moving_bit", wraps=button_hint.moving_bit) as pulse:
            self.key(pg.K_2, delay=.21)
            self.assertFalse(pulse.called)
            with patch.object(pg.draw, "line", wraps=pg.draw.line) as line:
                self.key(pg.K_1, delay=.04)
                contacts = [call.args[3] for call in line.call_args_list if call.args[2] == (305, 286)]
            self.assertIn((394, 286), contacts)
            self.assertEqual(practice.bit, 1)
            self.frame(.20)
            self.assertEqual(pulse.call_args.args[1][0], (394, 286))
            self.frame(.24)
            self.assertEqual(pulse.call_args.args[1][0], (696, 286))
            self.g.c.reduced_motion = self.app.settings["reduced_motion"] = True
            pulse.reset_mock()
            self.key(pg.K_2, delay=.25)
            self.assertFalse(pulse.called)
            self.assertEqual(practice.bit, 0)
        self.key(pg.K_t)
        self.assertEqual(visit.page, 1)
        self.assertEqual(self.before, self.state())
