"""Verify the rescue timing on the player's actual Freeze frame circuit."""

import json
import unittest
from unittest.mock import patch

from battery_quest.common.console import MINT
from battery_quest.common.wiring import normalized_wire
from battery_quest.island import rescue_clock
from battery_quest.island.island_circuit import Circuit
from battery_quest.island.island_route import STORY, next_stop
from tests.island.test_board_workspace import BoardWindowFixture, board, pg
from tests.island.test_cove_levels import BUILDS, circuit_for
from tests.island.test_island import build


DATA_FRAMES = (("0111000", "0001100"), ("0011100", "0000110"), ("0001110", "0111000"))
VALID_SLOTS = ((1, 2), (2, 3), (4, 5))
OVERLAP = (3, 4, 3)
LEVEL = 40
NEXT = next_stop(LEVEL)


class RescueTimingChecks(unittest.TestCase):
    def test_both_protector_positions_capture_all_six_edges_in_each_variant(self):
        for alternate in (False, True):
            circuit = circuit_for(LEVEL, alternate=alternate)
            self.assertFalse(circuit.error)
            for variant, inputs in enumerate(DATA_FRAMES):
                test = rescue_clock.RescueClock(circuit, variant)
                winners = []
                for slot in range(6):
                    with self.subTest(alternate=alternate, variant=variant, slot=slot):
                        test.choose(slot)
                        test.run(slot)
                        if test.passed:
                            winners.append(slot)
                        for frames, signal in zip(test.report, inputs, strict=True):
                            sampled = int(signal[slot])
                            stored = (0,) * slot + (sampled,) * (len(signal) - slot)
                            expected = tuple(rescue_clock.Frame(int(data), saved, str(saved), index == slot)
                                             for index, (data, saved) in enumerate(zip(signal, stored, strict=True)))
                            self.assertEqual(frames, expected)
                self.assertEqual(tuple(winners), VALID_SLOTS[variant])
                test.run(OVERLAP[variant])
                self.assertFalse(test.passed)
                self.assertEqual(tuple(pass_[-1].lamp for pass_ in test.report), ("1", "1"))

    def test_missing_data_never_captures_a_false_zero(self):
        good = circuit_for(LEVEL)
        d_wire = normalized_wire(good.pins["A"], good.pins["D0"])
        self.assertIn(d_wire, good.wires)
        broken = Circuit(good.lesson, good.pins, [wire for wire in good.wires if wire != d_wire])
        self.assertEqual(broken.floating_input, "D0")
        test = rescue_clock.RescueClock(broken, 0)
        test.run(VALID_SLOTS[0][0])
        self.assertFalse(test.passed)
        for frames in test.report:
            self.assertEqual(tuple((f.data, f.stored, f.sampled) for f in frames), ((None, 0, False),) * 7)


class RescueTimingPlay(BoardWindowFixture):
    def show_rescue_test(self, *, variant=0, alternate=False):
        g = self.g
        self.begin(LEVEL)
        plan = "A D0, Q0 R2, R1 L, K -" if alternate else BUILDS[LEVEL]
        for wire in build(g.pins, plan, alternate=alternate):
            for contact in wire:
                self.use(board.point(contact))
        self.assertFalse(g.circuit.error)
        for pin_state in (1, 0):
            self.key(pg.K_1)
            self.key(pg.K_t)
            self.assertEqual(g.bits["Q0"], pin_state)
            self.assertEqual(g.mode, "play")
        self.assertTrue(g.ready)
        self.assertIn("rescue signal", g.check_caption)
        with patch.object(rescue_clock, "randrange", return_value=variant):
            self.key(pg.K_RETURN)
            self.frame(10)
        self.assertEqual(g.mode, "rescue_clock")
        self.assertNotIn(LEVEL, g.best)
        return g.rescue_clock

    def test_overlap_and_back_leave_the_score_locked_until_visible_finish(self):
        g = self.g
        clock = self.show_rescue_test(alternate=True)
        original = g.snapshot(), g.bits.copy(), g.stage, g.hints
        self.assertFalse(g.unlocked(NEXT))

        self.key(pg.K_1)
        self.key(pg.K_RETURN)
        self.assertEqual(clock.tested, 0)
        self.assertFalse(clock.passed)

        self.click(rescue_clock.SLOTS[OVERLAP[0]].center)
        self.click(rescue_clock.ACTION.center)
        self.assertEqual(tuple(p[-1].lamp for p in clock.report), ("1", "1"))
        self.assertFalse(clock.passed)
        self.key(pg.K_LEFT)
        self.assertEqual(clock.slot, VALID_SLOTS[0][1])
        self.player.meter_key(pg.K_KP_ENTER)
        self.player.meter_key(pg.K_RETURN)  # Still the painted Test timing button.
        self.assertTrue(clock.passed)
        self.assertNotIn(LEVEL, g.best)
        self.assertEqual(g.mode, "rescue_clock")
        self.assertEqual(tuple((p[-1].data, p[-1].stored, p[-1].lamp) for p in clock.report),
                         ((0, 1, "1"), (0, 0, "0")))

        self.frame()
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "play")
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertIs(g.rescue_clock, clock)
        self.assertFalse(g.unlocked(NEXT))
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), original)
        self.click(rescue_clock.ACTION.center)
        self.assertEqual((g.mode, g.best[LEVEL]), ("win", 3))
        self.assertEqual(g.snapshot(), original[0])

    def test_open_data_pin_blocks_check_after_a_successful_timing_test(self):
        g = self.g
        clock = self.show_rescue_test(variant=1)
        self.key(pg.K_3)
        self.key(pg.K_RETURN)
        self.assertTrue(clock.passed)
        self.key(pg.K_ESCAPE)
        wire = normalized_wire(g.pins["A"], g.pins["D0"])
        self.assertIn(wire, g.wires)
        g.remove(wire)
        self.frame()
        self.assertIsNone(g.next_memory)
        self.assertFalse(clock.same_board(g.circuit))

        self.key(pg.K_1)
        self.key(pg.K_t)
        self.assertEqual(g.bits["Q0"], 0)
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertEqual(g.mode, "play")
        self.assertNotIn(LEVEL, g.best)
        self.assertFalse(g.unlocked(NEXT))

        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertTrue(clock.same_board(g.circuit))
        self.assertEqual(g.next_memory, {"Q0": 0})
        self.key(pg.K_1)
        self.assertEqual(g.next_memory, {"Q0": 1})
        self.assertEqual(g.bits["Q0"], 0)
        self.key(pg.K_t)
        self.assertEqual(g.bits["Q0"], 1)

    def test_cold_resume_recomputes_both_traces_before_finish_and_replay(self):
        g = self.g
        earlier = {key: 3 if key else 0 for key in STORY[:STORY.index(LEVEL)]}
        g.path.write_text(json.dumps(earlier))
        g.best.update(earlier)
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        clock = self.show_rescue_test(variant=2)
        self.key(pg.K_KP6)
        self.key(pg.K_RETURN)
        self.assertTrue(clock.passed)
        y = rescue_clock.PASSES[0].y + 120
        x = rescue_clock.SLOTS[5].centerx
        mint = pg.Color(MINT)
        wave = g.c.screen.get_at
        self.assertEqual(wave((x - 10, y + 28)), mint)
        self.assertNotEqual(wave((x - 10, y)), mint)
        self.assertEqual(wave((x, y + 14)), mint)
        self.assertEqual(wave((x + 10, y)), mint)
        self.assertNotEqual(wave((x + 10, y + 28)), mint)
        self.key(pg.K_m)
        self.assertEqual(g.mode, "map")
        old = g.drafts.boards[LEVEL]
        self.assertEqual(old["rescue_clock"], {"case": 2, "slot": 5, "tested": 5, "open": True})
        self.assertNotIn(LEVEL, g.best)

        self.g = g = self.player.reopen_island()
        self.app = self.player.app
        self.app.attach_window()
        self.ui = self.app.workspace
        self.frame()
        self.player.click_stop(LEVEL)
        self.assertEqual(g.mode, "rescue_clock")
        self.assertIsNone(g.rescue_clock.painted)
        self.player.meter_key(pg.K_RETURN)
        self.assertEqual(g.rescue_clock.report, clock.report)
        self.assertFalse(g.rescue_clock.confirmed or g.unlocked(NEXT))
        self.assertEqual(g.drafts.boards[LEVEL], old)
        self.frame()
        self.key(pg.K_RETURN)
        self.assertEqual((g.mode, g.best[LEVEL]), ("win", 3))
        self.assertTrue(g.unlocked(NEXT))
        self.assertNotIn("rescue_clock", g.drafts.completed[LEVEL])
        self.key(pg.K_ESCAPE)
        self.player.click_stop(LEVEL)
        self.frame()
        self.assertEqual(g.mode, "play")
        self.assertIsNone(g.rescue_clock)
        self.assertEqual(g.best[LEVEL], 3)
