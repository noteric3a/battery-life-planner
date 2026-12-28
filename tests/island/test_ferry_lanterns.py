"""Check real two-lantern layouts and isolation of the copied Ferry bell."""

from copy import deepcopy
import unittest

from battery_quest.common.wiring import COLUMNS, hole, normalized_wire, strip
from battery_quest.island import island_board as board
from battery_quest.island.ferry_lanterns import FERRY_BELL, copy_ferry_lanterns, ferry_lantern_lesson
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_drafts import saved_wires, valid_slots
from battery_quest.island.island_labs import Repair
from battery_quest.island.island_levels import with_gates


EXPECTED = "00 00 01 11 01 11 01 11".split()
POWER = "+ PWR, + C+, + P+, - P-, + O+, - O-, "
CALL_THEN_PERMIT = POWER + "A O1, B O2, O P1, C P2, P L, K R1, R2 -"
TWO_PERMITTED_CALLS = POWER + "+ G1+, - G1-, A P1, C P2, B G1a, C G1b, P O1, G1 O2, O L, K R1, R2 -"
FERRY_SLOTS = (1, 4, 7, 10, 2, 9)


def record(recipe=CALL_THEN_PERMIT, *, slots=FERRY_SLOTS, gates=(), pages=1):
    level = with_gates(FERRY_BELL, gates)
    placed = Repair("", slots, recipe).wires(level)
    return dict(
        pages=pages, page=0, slots=list(slots), bits={"A": 0, "B": 1, "C": 0}, gates=list(gates),
        wires=[[list(a), list(b), "Red" if i == 0 else color] for i, ((a, b), color) in enumerate(placed.items())],
        repair=False, switch_open=False, hints=0, shown_hint=0, stage=0, probe_index=0, measured=0,
    )


def spare(pin, wire_ends, row_order):
    """Choose a free hole on one of the observed signal's connected strips."""
    for row in row_order:
        h = hole(*pin[1:3], row)
        if strip(h) == strip(pin) and h != pin and h not in wire_ends:
            return h
    raise AssertionError("Test signal has no spare contact")


class FerryLanternTests(unittest.TestCase):
    def check_pairs(self, level, pins, wires):
        observed = Circuit(level, pins, wires)
        self.assertFalse(observed.error, observed.error)
        self.assertEqual([row.actual for row in observed.rows], EXPECTED)
        self.assertFalse(observed.bare_leds)

    def test_retains_working_board_and_accepts_two_physical_taps(self):
        source = record()
        before = deepcopy(source)
        copy = copy_ferry_lanterns(source)
        original_pins = pin_holes(FERRY_BELL, source["slots"])
        pins = pin_holes(copy.lesson, copy.slots)
        original_wires = saved_wires(source)
        self.assertEqual(copy.slots[:len(FERRY_SLOTS)], list(FERRY_SLOTS))
        self.assertEqual({k: pins[k] for k in original_pins}, original_pins)
        self.assertEqual({w: copy.wires[w] for w in original_wires}, original_wires)
        self.assertEqual(copy.pages, 1)
        self.assertEqual(copy.page, 0)
        self.assertEqual(len(copy.wires), len(original_wires) + 2)
        self.assertEqual(copy.bits, source["bits"])
        initial = Circuit(copy.lesson, pins, copy.wires)
        self.assertEqual([r.actual for r in initial.rows], [r[0] + "?" for r in EXPECTED])
        used = {h for wire in copy.wires for h in wire}
        for start, rows in (("O", range(10)), ("P1", reversed(range(10)))):
            with self.subTest(tap=start):
                signal = spare(pins[start], used, rows)
                wire = normalized_wire(signal, pins["L1"])
                self.check_pairs(copy.lesson, pins, (*copy.wires, wire))

        wrong = Circuit(copy.lesson, pins, (*copy.wires, normalized_wire(pins["P"], pins["L1"])))
        self.assertEqual(sum(row.passed for row in wrong.rows), 5)
        self.assertEqual(wrong.rows[5].actual, "11")  # Permitted call looks right.
        self.assertEqual(wrong.rows[4].actual, "00")  # Holding permission off exposes the fault.
        copy.wires.clear()
        copy.slots[0] = None
        copy.bits["C"] = 1
        self.assertEqual(source, before)

    def test_copy_without_a_call_tap_allows_a_new_request_gate(self):
        source = record(TWO_PERMITTED_CALLS, slots=(*FERRY_SLOTS, 16), gates=("AND",), pages=2)
        original = with_gates(FERRY_BELL, ("AND",))
        old_pins = pin_holes(original, source["slots"])
        old_wires = saved_wires(source)
        old = Circuit(original, old_pins, old_wires)
        request = [int(pair[1]) for pair in EXPECTED]
        self.assertFalse(old.error, old.error)
        self.assertFalse(any([row.levels.get(pin) for row in old.rows] == request for pin in old_pins))

        copy = copy_ferry_lanterns(source)
        self.assertEqual(copy.gates, ("AND",))
        actual = pin_holes(copy.lesson, copy.slots)
        self.assertEqual({name: actual[name] for name in old_pins}, old_pins)
        self.assertEqual({w: copy.wires[w] for w in old_wires}, old_wires)
        level = ferry_lantern_lesson((*copy.gates, "OR"))
        self.assertTrue(level.open_gates)
        self.assertFalse(level.required(level.modules[-1]))
        new_slot = next(board.positions(level.modules[-1], copy.pages))
        slots = [*copy.slots, new_slot]
        self.assertTrue(valid_slots(level, slots, copy.pages + 1))
        pins = pin_holes(level, slots)
        extra = tuple(normalized_wire(pins[a], pins[b])
                      for a, b in (("A", "G2a"), ("B", "G2b"), ("+", "G2+"), ("-", "G2-"), ("G2", "L1")))
        self.check_pairs(level, pins, (*copy.wires, *extra))

    def test_packed_copy_opens_reversible_space_on_one_more_board(self):
        source = record(pages=2)
        # An unused or redundant jumper still occupies its old sockets and strip.
        for page in range(source["pages"]):
            for column in range(COLUMNS):
                for row in (0, 5):
                    source["wires"].append([list(hole(page, column, row)), list(hole(page, column, row + 1)), "Auto"])
        before = deepcopy(source)
        copy = copy_ferry_lanterns(source)
        self.assertEqual(copy.pages, source["pages"] + 1)
        self.assertEqual(copy.page, source["pages"])
        self.assertEqual(source, before)
        pins = pin_holes(copy.lesson, copy.slots)
        self.assertEqual(pins["L1"][1], copy.page)
        self.assertEqual(pins["U2"][1], copy.page)
        self.assertTrue(all(copy.wires[w] == color for w, color in saved_wires(source).items()))
        self.check_pairs(copy.lesson, pins, (*copy.wires, normalized_wire(pins["O"], pins["L1"])))

    def test_refuses_incomplete_or_invalid_layouts(self):
        source = record()
        source["wires"].pop()
        self.assertIsNone(copy_ferry_lanterns(source))
        self.assertIsNone(copy_ferry_lanterns(None))
        source["slots"] = list(reversed(source["slots"]))
        self.assertIsNone(copy_ferry_lanterns(source))
