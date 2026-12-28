"""Packing feedback follows the actual sample, including paused and invalid clocks."""

from battery_quest.common.wiring import normalized_wire
from battery_quest.island import island_board as board
from battery_quest.island.island_drafts import Drafts
from battery_quest.island.packing_counter import packing_state, seal_handoff
from tests.island.test_board_workspace import BoardWindowFixture, pg
from tests.island.test_cove_levels import BUILDS
from tests.island.test_island import build


ALTERNATE = "A X2 P2, Q0 R1 X1 P1, R2 L0, K0 -, X D0, Q1 U1 Y1, U2 L1, K1 -, P Y2, Y D1"


class PackingCounterChecks(BoardWindowFixture):
    def reach_handoff(self):
        self.begin(45, wired=True)
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.key(pg.K_t)
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.assertEqual((self.g.stage, packing_state(self.g).count), (4, 3))

    def test_handoff_is_available_in_both_layouts_and_pauses_for_edits(self):
        g = self.g
        for guide in (False, True):
            with self.subTest(guide=guide):
                self.reach_handoff()
                if guide:
                    self.key(pg.K_F2)
                cue = seal_handoff(g)
                self.assertEqual(cue, "Try one more Tick to seal the batch.")
                self.assertEqual(g.task_status, cue)
                self.assertEqual(g.check_caption, "Finish level")

                self.key(pg.K_1)
                self.assertIsNone(seal_handoff(g))
                self.key(pg.K_1)
                self.assertEqual(g.task_status, cue)

                self.key(pg.K_F4)
                self.assertIsNone(seal_handoff(g))
                self.key(pg.K_ESCAPE)
                self.frame()
                self.assertEqual(g.task_status, cue)

                self.use(board.point(g.pins["D1"]))
                self.assertTrue(g.editing_clock_board)
                self.key(pg.K_t)
                self.assertEqual(g.memory_value(g.bits), 3)
                self.assertIsNone(seal_handoff(g))
                self.key(pg.K_ESCAPE)
                self.assertEqual(g.task_status, cue)

                g.remove(normalized_wire(g.pins["Y"], g.pins["D1"]))
                self.frame()
                self.assertIsNone(seal_handoff(g))
                self.key(pg.K_z, mod=pg.KMOD_CTRL)
                self.assertEqual(g.task_status, cue)
                if guide:
                    self.use(g.tick_key_target)
                else:
                    self.key(pg.K_t)
                self.assertTrue(packing_state(g).sealed)
                self.assertIsNone(seal_handoff(g))

    def test_handoff_can_be_skipped_after_resuming(self):
        self.reach_handoff()
        g = self.g
        g.drafts.save(g)
        g.drafts = Drafts(g.drafts.path)
        g.begin(45)
        self.assertTrue(g.drafts.restore(g))
        self.frame()
        self.assertIsNotNone(seal_handoff(g))
        self.assertEqual(g.memory_value(g.bits), 3)
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertEqual((g.mode, g.best[45], g.memory_value(g.bits)), ("win", 3, 3))

    def test_one_batch_uses_four_real_ticks_on_two_builds(self):
        g = self.g
        for alternate in (False, True):
            with self.subTest(alternate=alternate):
                self.begin(45)
                plan = ALTERNATE if alternate else BUILDS[45]
                g.wires = dict.fromkeys(build(g.pins, plan, alternate=alternate), "Auto")
                g.update()
                self.frame()
                self.assertFalse(g.circuit.error)
                self.key(pg.K_1)
                self.assertEqual((packing_state(g).count, packing_state(g).loaded), (0, False))
                for expected in (1, 2, 3):
                    self.key(pg.K_t)
                    state = packing_state(g)
                    self.assertEqual((state.count, state.loaded, state.sealed), (expected, True, False))
                self.key(pg.K_1)
                self.key(pg.K_t)
                self.assertEqual(packing_state(g), (3, "3/4 · Paused", False, False))
                self.key(pg.K_1)
                self.assertEqual(packing_state(g), (3, "3/4 · Tick seals", False, False))
                self.key(pg.K_t)
                self.assertEqual(packing_state(g), (0, "Batch packed", True, True))
                self.key(pg.K_t)
                self.assertEqual(packing_state(g), (1, "1/4 in box", True, False))

    def test_resume_and_open_d_do_not_create_a_carton(self):
        self.begin(45, wired=True)
        g = self.g
        self.key(pg.K_1)
        for _ in range(3):
            self.key(pg.K_t)
        g.drafts.save(g)
        saved = g.snapshot(), g.bits.copy(), g.stage, g.rating
        g.drafts = Drafts(g.drafts.path)
        g.begin(45)
        self.assertTrue(g.drafts.restore(g))
        self.frame()
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.rating), saved)
        self.assertEqual(packing_state(g), (3, "3/4 · Tick seals", False, False))
        self.assertIsNone(seal_handoff(g))  # The live count can reach three before the hold check.

        g.remove(normalized_wire(g.pins["Y"], g.pins["D1"]))
        self.frame()
        self.key(pg.K_t)
        self.assertEqual(g.bits, saved[1])
        self.assertIsNone(packing_state(g))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.rating), saved)
        self.assertFalse(packing_state(g).sealed)
        self.key(pg.K_t)
        self.assertTrue(packing_state(g).sealed)

    def test_bad_controller_cannot_report_success_from_one_matching_tick(self):
        self.begin(45, wired=True)
        g = self.g
        self.key(pg.K_1)
        for _ in range(3):
            self.key(pg.K_t)
        g.remove(normalized_wire(g.pins["Y"], g.pins["D1"]))
        # A stuck-low D1 coincidentally gives the right bits on the rollover.
        g.wires[normalized_wire(g.pins["-"], g.pins["D1"])] = "Auto"
        g.update()
        self.frame()
        self.assertTrue(g.circuit.error)
        self.assertEqual(g.next_memory, {"Q1": 0, "Q0": 0})
        self.assertIsNone(seal_handoff(g))
        self.key(pg.K_t)
        self.assertEqual(g.memory_value(g.bits), 0)
        self.assertIsNone(packing_state(g))
