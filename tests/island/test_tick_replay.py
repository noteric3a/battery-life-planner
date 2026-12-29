"""Replay a board capture without clocking the lesson or the practice pins."""

from battery_quest.common.wiring import hole, normalized_wire, strip
from battery_quest.island import sensor_sampler, tick_replay
from battery_quest.island.island_drafts import saved_fault_hole
from battery_quest.island.island_entry import clock_readings
from battery_quest.island.island_trials import tick_trace_label
from tests.island.test_board_workspace import BoardWindowFixture, board, pg
from tests.island.test_island import BUILDS, build


class TickReplayTests(BoardWindowFixture):
    def wired(self, number, plan=None):
        self.begin(number)
        g = self.g
        wires = build(g.pins, plan or BUILDS[number], alternate=bool(plan))
        g.wires = dict.fromkeys(wires, "Auto")
        g.update()
        self.frame(.8)
        return g

    def state(self):
        g = self.g
        return (g.bits.copy(), g.snapshot(), g.stage, g.hints, g.best.copy(), g.last_sample,
                g.tick_at, g.missed_tick, g.drafts.path.read_bytes())

    def test_echo_step_scrubs_a_single_edge_and_closes_to_unchanged_board(self):
        g = self.wired(44)
        self.key(pg.K_v)
        self.assertEqual(g.mode, "play")
        self.key(pg.K_1)
        self.key(pg.K_t)
        before = self.state()
        self.assertEqual(g.last_sample, ("00", "01", (("A", 1), ("B", 0))))
        self.click(tick_replay.BOARD.center)
        self.assertEqual(g.mode, "tick_replay")
        replay = g.replay
        self.assertEqual(replay.page, 0)
        self.assertEqual(replay.now[:2], ("01", "11"))
        self.assertEqual(replay.loop, (1, 0))
        self.key(pg.K_RETURN)
        self.assertEqual(replay.page, 1)
        self.assertEqual(replay.source_label(replay.sources[0]), "Old Q0")
        self.key(pg.K_t)
        self.click(tick_replay.NEXT.center)
        self.assertEqual(replay.page, 2)
        self.assertEqual(replay.source_label(replay.sources[0]), "Q0")
        self.assertIn("Q0 sends 1 to D1", replay.guide()[1])
        self.key(pg.K_LEFT)
        self.assertEqual(replay.page, 1)
        self.click(tick_replay.BACK.center)
        self.assertEqual((g.mode, self.state()), ("play", before))

    def test_alternate_inputs_and_an_independent_practice_tick_do_not_replace_the_sample(self):
        plan = BUILDS[44].replace("A X1, B X2", "A X2, B X1")
        g = self.wired(44, plan)
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.key(pg.K_2)
        self.assertEqual(g.last_sample.d, "01")
        g.datasheet(next(m for m in g.level.modules if m.pins[0] == "D1"))
        self.frame(.6)
        self.key(pg.K_t)
        practice = g.sheet_module, g.pin_setting, g.pin_stored, g.pin_tick_at
        before = self.state()
        self.assertNotEqual(g.pin_stored, g.bits["Q1"])
        self.player.meter_key(pg.K_v)
        self.player.meter_key(pg.K_3)
        self.frame()
        self.assertEqual((g.mode, g.replay.page), ("tick_replay", 0))
        self.assertEqual(g.replay.before.switches, (("A", 1), ("B", 0)))
        self.assertEqual(g.replay.now, ("01", "10", (("A", 1), ("B", 1))))
        self.click(tick_replay.TABS[2].center)
        self.assertEqual(g.replay.page, 2)
        self.player.meter_key(pg.K_ESCAPE)
        self.player.meter_key(pg.K_t)
        self.frame()
        self.assertEqual(g.mode, "sheet")
        self.assertEqual((g.sheet_module, g.pin_setting, g.pin_stored, g.pin_tick_at), practice)
        self.assertEqual(self.state(), before)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_t)
        self.assertEqual(g.last_sample[:2], ("01", "10"))

    def test_wrong_build_replays_actual_data_and_earns_no_credit(self):
        plan = BUILDS[44].replace("A X1", "A X1 D0").replace(", X D0", "")
        g = self.wired(44, plan)
        self.key(pg.K_1)
        self.key(pg.K_2)
        self.assertTrue(g.live.target.endswith("00"))
        self.assertEqual(g.next_memory, {"Q1": 0, "Q0": 1})
        g.tick()
        self.frame()
        self.key(pg.K_v)
        self.assertEqual(g.replay.sources, ("Q0", "A"))
        self.assertEqual(g.replay.before.d, "01")
        self.assertEqual(g.replay.now[:2], ("01", "11"))
        self.assertEqual(g.stage, 0)

    def test_blocked_tick_preserves_the_previous_edge_then_rewiring_invalidates_it(self):
        # B also disables the inverter on the second pattern.
        g = self.wired(50, BUILDS[50].replace("B J", "B J N-"))
        self.key(pg.K_1)
        g.tick()
        original = g.last_sample
        self.key(pg.K_2)
        self.assertIsNone(g.next_memory)
        g.tick()
        self.assertIs(g.last_sample, original)
        g.datasheet()
        self.frame()
        self.click(tick_replay.OPEN.center)
        self.key(pg.K_3)
        self.assertEqual(g.replay.now[:2], ("01", "0?"))
        self.assertIn("D0 has no signal", g.replay.guide()[1])
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        g.remove(next(iter(g.wires)))
        self.frame()
        self.assertIsNone(g.last_sample)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.key(pg.K_v)
        self.assertEqual(g.mode, "play")
        self.assertIsNone(g.last_sample)
        self.assertEqual(g.memory_value(g.bits), 1)

    def test_replay_never_interrupts_a_held_wire_or_consumes_queued_keys(self):
        g = self.wired(49)
        self.key(pg.K_t)
        self.use(board.point(g.pins["Q0"]))
        self.assertTrue(g.start)
        self.key(pg.K_v)
        self.assertTrue(g.start)
        self.assertEqual(g.mode, "play")
        self.key(pg.K_ESCAPE)
        self.key(pg.K_v, repeat=True)
        self.key(pg.K_v, mod=pg.KMOD_CTRL)
        self.assertEqual(g.mode, "play")
        self.player.meter_key(pg.K_v)
        self.player.meter_key(pg.K_2)
        self.frame()
        self.assertEqual((g.mode, g.replay.page), ("tick_replay", 0))
        self.key(pg.K_F10)
        self.assertTrue(self.app.settings_open)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "tick_replay")
        self.player.meter_key(pg.K_ESCAPE)
        self.player.meter_key(pg.K_t)
        self.frame()
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.memory_value(g.bits), 1)

    def test_shared_disabled_source_marks_both_missing_inputs(self):
        # Both ANDs now depend on the same switchable inverter.
        plan = BUILDS[50].replace("B J", "B J N-").replace("E P1 T1", "E P1").replace("N P2", "N P2 T1")
        g = self.wired(50, plan)
        self.key(pg.K_1)
        g.tick()
        self.key(pg.K_2)
        g.tick()
        g.datasheet()
        self.frame()
        self.key(pg.K_v)
        self.key(pg.K_3)
        self.assertEqual(g.replay.now[:2], ("01", "??"))
        self.assertIn("D1 and D0 have no signal", g.replay.guide()[1])
        self.assertIsNone(g.replay.loop)

    def test_backbeat_inverted_loop_and_motion_preferences(self):
        g = self.wired(41)
        self.key(pg.K_t)
        self.key(pg.K_v)
        self.assertEqual((g.replay.before.d, g.replay.now.d, g.replay.loop), ("1", "0", (0, 0)))
        for still in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = still
            self.key(pg.K_3, .3)
            self.assertIn("NOT flips it", g.replay.guide()[1])
            area = g.c.screen.subsurface((103, 213, 741, 351))
            first = pg.image.tobytes(area, "RGB")
            self.frame(2)
            self.assertEqual(first == pg.image.tobytes(area, "RGB"), still)
            self.click(tick_replay.NEXT.center)
            self.assertEqual(g.replay.page, 0)

    def test_backbeat_sensor_only_samples_a_rising_output(self):
        plan = BUILDS[41]
        for wiring in (plan, "Q0 N1 R2, N D0, R1 L, K -"):
            with self.subTest(wiring=wiring):
                g = self.wired(41, wiring)
                self.assertEqual(sensor_sampler.readings(g), (None, 0, 1, False))
                for i, expected in enumerate((sensor_sampler.SAMPLE, sensor_sampler.REARM, sensor_sampler.SAMPLE)):
                    g.tick()
                    before, now, after, paused = sensor_sampler.readings(g)
                    self.assertEqual(sensor_sampler.edge(before, now), expected)
                    self.assertEqual(after, before)
                    self.assertFalse(paused)
                    self.assertEqual(g.stage, min(i + 1, 2))
                before = g.snapshot(), g.bits.copy(), g.stage, g.hints
                g.drafts.save(g)
                g.begin(41)
                self.assertTrue(g.drafts.restore(g))
                self.assertEqual(sensor_sampler.readings(g), (None, 1, 0, False))
                self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), before)

        g = self.wired(41)
        bypass = normalized_wire(g.pins["Q0"], g.pins["D0"])
        g.remove(normalized_wire(g.pins["N"], g.pins["D0"]))
        self.assertEqual(sensor_sampler.readings(g), (None, 0, None, True))
        g.wires[bypass] = "Auto"
        g.update()
        for bit in (0, 1):
            g.bits["Q0"] = bit
            g.tick()
            self.assertEqual(sensor_sampler.readings(g), (bit, bit, bit, False))
            self.assertEqual(sensor_sampler.edge(bit, bit), sensor_sampler.HOLD)
            self.assertEqual(g.stage, 0)

    def test_backbeat_locates_the_wire_returning_the_same_bit(self):
        bypass = BUILDS[41].replace("N D0", "Q0 D0")
        for plan in (bypass, bypass.replace("K R1, R2 -", "K R2, R1 -")):
            with self.subTest(plan=plan):
                g = self.wired(41, plan)
                memory_strip = strip(g.pins["D0"])
                wire = next(w for w in g.wires if any(strip(h) == memory_strip for h in w))
                end = next(h for h in wire if strip(h) == memory_strip)
                self.assertEqual((g.circuit.fault_wire, g.circuit.fault_hole), (wire, end))
                self.assertIn("Q0 feeds D0", g.circuit.error)
                g.tick()
                g.drafts.save(g)
                record = g.drafts.boards[41]
                self.assertIn("Find wire to D0", clock_readings(41, record)[2])
                self.frame()
                before = g.bits.copy(), g.snapshot(), g.stage
                g.trace_tick(g.missed_tick)
                self.frame()
                self.assertEqual((g.marked_wire, g.reviewed_hole), (wire, end))
                self.assertIsNone(g.repair_socket)
                self.assertEqual((g.bits, g.snapshot(), g.stage), before)
                g.explain_fault()
                self.assertIn("back to D0", g.hint_visit.lines[0])
                self.assertFalse(g.hint_visit.paid)
                self.key(pg.K_ESCAPE, delay=.8)
                checked = {**record, "checked_hole": list(g.pins["N"])}
                self.assertEqual(saved_fault_hole(g.circuit, checked), end)
                g.remove(wire)
                self.assertIn("D0", g.circuit.error)
                g.wires[normalized_wire(end, g.pins["N"])] = "Auto"
                g.update()
                self.assertFalse(g.circuit.error)
                self.assertIsNone(g.circuit.fault_wire)
                for expected in (1, 0):
                    g.tick()
                    self.assertEqual(g.bits["Q0"], expected)

    def test_backbeat_leaves_parallel_feedback_leads_unmarked(self):
        g = self.wired(41, BUILDS[41].replace("N D0", "Q0 D0"))
        d, q = g.pins["D0"], g.pins["Q0"]
        spare_d, spare_q = (hole(h[1], h[2], h[3] // 5 * 5 + 4) for h in (d, q))
        parallel = normalized_wire(spare_d, spare_q)
        self.assertNotIn(parallel, g.wires)
        g.wires[parallel] = "Auto"
        g.update()
        self.assertTrue(g.circuit.memory_bypass)
        self.assertEqual((g.circuit.fault_hole, g.circuit.fault_wire), (d, None))
        self.assertEqual(tick_trace_label(g.circuit), "Find D0")

    def test_return_frame_reveals_the_live_board_and_rejects_a_queued_zoom(self):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = False
        g = self.wired(44)
        self.key(pg.K_1)
        self.key(pg.K_t)
        contact = hole(0, 6, 6)
        pos = self.ui.project(board.point(contact))
        self.move(pos)
        crop = g.view.crop.copy()
        self.key(pg.K_v, .75)
        self.app.present(.75)
        self.assertEqual(g.mode, "tick_replay")
        area = pg.Rect(0, 0, 21, 21)
        area.center = pos
        replay = pg.image.tobytes(g.c.screen.subsurface(area), "RGB")
        self.player.meter_key(pg.K_ESCAPE)
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, pos=pos, x=0, y=1, precise_x=0., precise_y=1.))
        self.press(pos)
        self.release(pos)
        self.assertEqual(g.view.crop, crop)
        self.assertIsNone(g.start)
        self.app.advance(.016)
        self.app.present(.016)
        self.assertEqual(self.app.transition.outgoing.get_alpha(), 64)
        self.assertNotEqual(pg.image.tobytes(g.c.screen.subsurface(area), "RGB"), replay)
        self.press(pos)
        self.release(pos)
        self.assertEqual(g.start, contact)
