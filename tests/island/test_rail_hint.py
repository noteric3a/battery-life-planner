"""A printed rail sign stays fixed even when a supply is absent or reversed."""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from battery_quest.common.wiring import LOWER_MINUS, LOWER_PLUS, TOP_MINUS, TOP_PLUS, hole, strip
from battery_quest.island import rail_hint as hint
from battery_quest.island.island_circuit import Circuit, pin_holes
from tests.island.test_board_workspace import ALL_LEVELS, BUILDS, BoardWindowFixture, board, build, pg


class RailModel(TestCase):
    def test_each_move_matches_real_feed_and_open_strips_on_two_boards(self):
        for number, pin, supply in ((7, "PWR", "+"), (8, "P-", "-"), (13, "X+", "+"), (15, "G", "-")):
            level = ALL_LEVELS[number]
            pins = pin_holes(level, range(len(level.modules)))
            for page, row in ((0, LOWER_PLUS), (0, LOWER_MINUS), (1, TOP_MINUS), (1, TOP_PLUS)):
                target = hole(page, 20, row)
                wires = [w for w in build(pins, BUILDS[number], alternate=bool(page))
                         if strip(pins[pin]) not in map(strip, w)]
                wires.append((target, pins[pin]))
                game = SimpleNamespace(circuit=Circuit(level, pins, wires), marked_case=None)
                practice = hint.rail_at(game, target)
                with self.subTest(pin=pin, page=page, row=row):
                    self.assertEqual(practice.pin, pin)
                    self.assertEqual(practice.printed_plus, row in (TOP_PLUS, LOWER_PLUS))
                    self.assertEqual(practice.reading, "OPEN")
                    for i, end in enumerate(practice.ends):
                        event = pg.event.Event(pg.KEYDOWN, key=pg.K_1 + i)
                        self.assertTrue(practice.event(SimpleNamespace(animation_time=1, press=lambda _: None), 1, event))
                        # Use an empty strip for the isolated practice column. The
                        # actual controller's G occupies that position on board 1.
                        tap = hole(page, 0 if i == 1 else end[2], end[3])
                        if i == 1:
                            self.assertNotIn(strip(tap), map(strip, pins.values()))
                        actual = Circuit(level, pins, [*wires, (pins[supply], tap)])
                        self.assertEqual(practice.reading, actual.rail_label(target))
                        self.assertEqual(practice.reading == "OPEN", i == 1)
                        if i != 1:
                            self.assertIsNone(hint.rail_at(SimpleNamespace(circuit=actual, marked_case=None), target))
                    self.assertIn("Both ends", practice.reply().line)

    def test_a_real_column_occupied_by_ground_can_also_feed_the_rail(self):
        level = ALL_LEVELS[15]
        pins = pin_holes(level, range(len(level.modules)))
        target = hole(0, 20, LOWER_MINUS)
        wires = [w for w in build(pins, BUILDS[15]) if pins["G"] not in w]
        wires.append((target, pins["G"]))
        self.assertEqual(Circuit(level, pins, wires).rail_label(target), "OPEN")
        tap = hole(0, pins["G"][2], 2)
        self.assertNotEqual(tap, pins["G"])
        wires.append((pins["-"], tap))
        self.assertEqual(Circuit(level, pins, wires).rail_label(target), "0 V")

    def test_skip_other_faults_and_existing_sources(self):
        level = ALL_LEVELS[7]
        pins = pin_holes(level, range(len(level.modules)))
        spare = hole(0, 2, LOWER_PLUS)
        base = build(pins, BUILDS[7], power_buttons=False)
        base.append((pins["PWR"], spare))
        for source in ("A", "+", "-"):
            circuit = Circuit(level, pins, [*base, (spare, pins[source])])
            self.assertIsNone(hint.rail_at(SimpleNamespace(circuit=circuit, marked_case=None), spare))
        game = SimpleNamespace(circuit=Circuit(level, pins, base), marked_case=None)
        self.assertIsNone(hint.rail_at(game, pins["PWR"]))
        game.marked_case = True
        self.assertIsNone(hint.rail_at(game, spare))
        # The active-low enable has its own guide because a signal can drive it.
        wires = [w for w in build(pins, BUILDS[7]) if pins["N-"] not in w]
        circuit = Circuit(level, pins, [*wires, (pins["N-"], spare)])
        self.assertEqual(circuit.missing_feed, "-")
        self.assertIsNone(hint.rail_at(SimpleNamespace(circuit=circuit, marked_case=None), spare))


class RailVisit(BoardWindowFixture):
    def state(self):
        g = self.g
        return g.snapshot(), g.bits.copy(), g.past[:], g.future[:], g.hints, g.stage, g.best.copy(), g.view.crop.copy()

    def test_try_every_end_without_touching_the_board_then_repair_a_different_hole(self):
        self.begin(7)
        g = self.g
        target = hole(0, 3, LOWER_PLUS)
        for lead in [*build(g.pins, BUILDS[7], power_buttons=False), (g.pins["PWR"], target)]:
            for end in lead:
                self.use(board.point(end), delay=.04)
        self.key(pg.K_RETURN)
        self.assertIn("has no supply", g.message)
        self.assertNotIn("B1 top", g.message + g.indication[2] + g.logic_check.summary)
        before = self.state()
        self.key(pg.K_h, delay=.86)
        visit = g.hint_visit
        self.assertEqual(visit.target, target)
        practice = visit.illustration
        self.assertIsInstance(practice, hint.RailPractice)
        self.key(pg.K_RETURN)
        self.key(pg.K_1, repeat=True)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.assertIsNone(practice.choice)
        self.click(hint.CONTACTS[1].center)
        self.assertEqual(visit.reaction.mark, "?")
        self.assertEqual(practice.reading, "OPEN")
        self.key(pg.K_KP3)
        self.assertEqual(practice.reading, "5 V")
        g.c.reduced_motion = self.app.settings["reduced_motion"] = True
        with patch.object(hint.pg.draw, "circle", wraps=pg.draw.circle) as circles:
            self.click(hint.CONTROLS[0].center, delay=.28)
            self.assertFalse(any(call.args[1] == hint.SUN and call.args[3] == 5 for call in circles.call_args_list))
        self.assertIn("Both ends", visit.current_line)
        self.key(pg.K_RIGHT)
        self.key(pg.K_LEFT)
        self.assertEqual((practice.found, practice.reading), ({0, 2}, "5 V"))
        self.key(pg.K_ESCAPE, delay=.86)
        self.assertEqual(before, self.state())
        for end in (hole(0, 22, LOWER_PLUS), g.pins["+"]):
            self.use(board.point(end))
        self.assertFalse(g.circuit.error)
        self.assertEqual(g.circuit.rail_label(target), "5 V")
