"""Two powered button outputs can disagree, even if their current bits match."""

from types import SimpleNamespace
from unittest import TestCase

from battery_quest.island.button_pair import comparison
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.wire_controls import REMOVE_MARKED
from tests.island.test_board_workspace import ALL_LEVELS, BoardWindowFixture, board, build, pg


class SourceSelection(TestCase):
    def test_only_two_powered_buttons_on_the_conflicting_strip(self):
        for number, plan, power, expected in (
            (8, "A B", True, ("A", "B")),
            (9, "B C", True, ("B", "C")),
            (8, "A B", False, None),
            (8, "A P", True, None),
            (8, "A +", True, None),
            (9, "A B C", True, None),
            (44, "Q0 Q1", True, None),
        ):
            level = ALL_LEVELS[number]
            pins = pin_holes(level, range(len(level.modules)))
            for spare in (False, True):
                with self.subTest(level=number, plan=plan, power=power, spare=spare):
                    wires = build(pins, plan, alternate=spare, power_buttons=power)
                    circuit = Circuit(level, pins, wires)
                    self.assertEqual(bool(circuit.short), power)
                    game = SimpleNamespace(pins=pins, circuit=circuit, bits=dict.fromkeys(level.inputs.split(), 0))
                    pair = comparison(game)
                    self.assertEqual(pair and pair.pins, expected)


class ButtonPairWalk(BoardWindowFixture):
    def state(self):
        g = self.g
        return (g.snapshot(), g.bits.copy(), g.stage, g.hints, g.past[:], g.future[:],
                g.view.crop.copy(), g.wire_marker, g.drafts.path.read_bytes())

    def conflict(self, a, b):
        g = self.g
        for pin in (a, b):
            self.use(board.point(g.pins[pin]))
        self.assertEqual(g.circuit.short_drivers, (a, b))
        self.key(pg.K_h)
        self.assertIsNone(g.hint_visit)
        self.key(pg.K_RETURN)
        self.assertTrue(g.wire_marker)
        before = self.state()
        self.key(pg.K_h, .9)
        visit = g.hint_visit
        self.assertFalse(visit.paid)
        self.player.meter_key(pg.K_RETURN)
        self.player.meter_key(pg.K_2)  # Before the practice page is visible.
        self.frame(.7)
        self.assertEqual(visit.illustrated_page, 1)
        pair = visit.illustration.signals
        self.assertEqual(pair.bits, (g.bits[a], g.bits[b]))
        return visit, pair, before

    def test_explore_both_disagreements_then_repair_swapped_inputs(self):
        self.begin(8)
        g = self.g
        for wire in build(g.pins, "A P2, B P1, P L, K R1, R2 -", alternate=True):
            for h in wire:
                self.use(board.point(h))
        self.assertFalse(g.circuit.error)
        self.key(pg.K_1)
        good = g.snapshot()
        visit, pair, before = self.conflict("A", "B")
        self.assertEqual(pair.seen, {(1, 0)})
        self.click(pair.contacts[0].center)
        self.assertEqual(pair.bits, (0, 0))
        self.assertEqual(visit.reaction.mark, "?")
        self.key(pg.K_KP2)
        self.assertEqual(pair.bits, (0, 1))
        self.assertEqual(pair.seen, {(1, 0), (0, 1)})
        self.assertIn("5 V and 0 V", visit.reaction.line)
        self.click(pair.controls[0].center)
        self.assertEqual(pair.bits, (1, 1))
        self.assertIn("apart", visit.reaction.line)
        self.key(pg.K_RETURN)
        self.key(pg.K_1)
        self.key(pg.K_LEFT)
        self.assertEqual(pair.bits, (1, 1))
        self.assertEqual(pair.seen, {(1, 0), (0, 1)})
        self.key(pg.K_ESCAPE, .8)
        self.assertEqual(self.state(), before)
        self.use(REMOVE_MARKED.center)
        self.assertEqual(g.snapshot(), good)
        self.assertFalse(g.is_lit("L"))
        self.key(pg.K_2)
        self.assertTrue(g.is_lit("L"))

    def test_keep_board_shortcuts_and_ignore_unrelated_or_repeated_input(self):
        self.begin(9, wired=True)
        self.key(pg.K_F2)
        visit, pair, before = self.conflict("A", "C")
        self.assertEqual(pair.keys, (1, 3))
        self.key(pg.K_2)
        self.key(pg.K_3, repeat=True)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.click(pair.contacts[1].center, button=3)
        self.assertEqual(pair.bits, (0, 0))
        self.assertFalse(pair.seen)
        self.key(pg.K_KP3)
        self.assertEqual(pair.bits, (0, 1))
        self.assertIn("C sends 5 V", visit.reaction.line)
        self.assertEqual(self.state(), before)

    def test_only_motion_enabled_animates_the_changed_output(self):
        self.begin(8, wired=True)
        visit, pair, before = self.conflict("A", "B")
        area = pg.Rect(155, 209, 372, 135)
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
                self.click(pair.contacts[0].center, delay=.06)
                first = pg.image.tobytes(self.g.c.screen.subsurface(area), "RGB")
                self.frame(.75)
                last = pg.image.tobytes(self.g.c.screen.subsurface(area), "RGB")
                self.assertEqual(first == last, steady)
                self.assertEqual(self.state(), before)
