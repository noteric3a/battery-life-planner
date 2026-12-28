"""Reopen a saved board mid-repair, with no undo history or live circuit cache."""

import json
import tempfile
import unittest
from dataclasses import replace
from types import SimpleNamespace

from battery_quest.common.wiring import normalized_wire
from battery_quest.island.campaign import Campaign
from battery_quest.island.island_circuit import pin_holes
from battery_quest.island.island_drafts import failure_preview, saved_pier_check, saved_wire_end, wiring_preview
from battery_quest.island.island_entry import clock_readings, pier_resume
from tests.island.test_island import BUILDS, build


class RepairDrafts(unittest.TestCase):
    """Check that a saved repair can resume without stale simulation state."""

    def setUp(self):
        """Allocate an isolated directory for saved builds and checkpoints."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def open_board(self, number, resume=False):
        """Start a campaign at the requested stop using the test save directory."""
        game = Campaign(SimpleNamespace(targets=[], reduced_motion=False), self.folder, None)
        game.begin(number)
        if resume:
            self.assertTrue(game.drafts.restore(game))
        else:
            game.place_all()
            game.wires = dict.fromkeys(build(game.pins, BUILDS[number]), "Auto")
            game.update()
            self.assertFalse(game.circuit.error)
        return game

    def interrupt(self, game):
        """Save the working build, introduce a wiring change and leave for the map."""
        game.drafts.save(game)
        game.connect(game.pins["+"])
        game.connect(game.pins["-"])
        self.assertTrue(game.circuit.short)
        game.show_map()

    def test_packing_resume_reads_the_saved_count_and_optional_seal(self):
        game = self.open_board(45)
        game.toggle("A")
        game.tick()
        game.tick()
        game.toggle("A")
        game.tick()
        game.toggle("A")
        game.tick()
        self.assertEqual((game.stage, game.memory_value(game.bits)), (4, 3))
        game.drafts.save(game)
        self.assertEqual(
            clock_readings(45, game.drafts.boards[45]),
            ({"L0", "L1"}, "Cartons 3/4", "After Resume, one more Tick seals the batch."),
        )

        game.tick()
        game.tick()
        game.toggle("A")
        game.show_map()
        record = game.drafts.boards[45]
        lights, status, action = clock_readings(45, record)
        self.assertEqual(lights & {"L0", "L1"}, {"L0"})
        self.assertEqual(
            (status, action),
            ("Cartons 1/4   ·   Paused", "Resume to finish the level or keep counting."),
        )
        reopened = self.open_board(45, resume=True)
        self.assertEqual((reopened.bits, reopened.stage, reopened.snapshot()), (game.bits, 4, game.snapshot()))

    def test_packing_resume_keeps_the_open_clock_warning(self):
        game = self.open_board(45)
        game.toggle("A")
        game.tick()
        game.remove(normalized_wire(game.pins["Y"], game.pins["D1"]))
        game.show_map()
        lights, status, action = clock_readings(45, game.drafts.boards[45])
        self.assertEqual(lights, {"L0"})
        self.assertIn("Clock paused", status)
        self.assertEqual(action, "Restore the signal at D1 before pressing Tick.")

    def test_resume_the_selected_second_memory_fault_only_if_it_is_still_open(self):
        g = self.open_board(43)
        g.toggle("A")
        g.tick()
        self.assertEqual(g.memory_value(g.bits), 1)
        g.wires = dict.fromkeys(build(g.pins, BUILDS[43].replace("A D0, B D1, ", "")), "Auto")
        g.update()
        g.pause_tick("D1")
        target = g.pins["D1"]
        self.assertNotEqual(g.circuit.fault_hole, target)
        self.assertEqual(g.checked_hole, target)
        g.show_map()
        record = g.drafts.boards[43]
        contact, lamps, issue = wiring_preview(43, record)
        self.assertEqual((contact, lamps), (target, {"L1": "0", "L0": "1"}))
        self.assertIn("D1", issue)
        restored = self.open_board(43, resume=True)
        self.assertEqual((restored.checked_hole, restored.repair_socket), (target, target))
        self.assertEqual(restored.bits, g.bits)
        self.assertIn("Saved pair stays 01", restored.message)
        restored.wires = dict.fromkeys(build(restored.pins, BUILDS[43].replace("A D0, ", "")), "Auto")
        restored.update()
        restored.drafts.save(restored)
        stale = dict(restored.drafts.boards[43], checked_hole=list(target))
        self.assertIsNone(wiring_preview(43, stale))

    def test_resume_the_other_end_of_a_buoy_repair_on_a_second_board(self):
        g = self.open_board(4)
        g.pages = 2
        g.slots[next(i for i, m in enumerate(g.level.modules) if "T1" in m.pins)] = (1, 13, 3)
        pins = pin_holes(g.level, g.slots)
        g.wires = dict.fromkeys(build(pins, "+ R1, R2 A1, K1 T1, T2 A2, K2 -", alternate=True), "Blue")
        g.update()
        g.hints = 1
        g.show_fault()
        wire = g.wire_marker
        end = next(h for h in wire if h[1] == 1)
        g.find_marked_end(wire, end)
        before = g.snapshot()
        g.show_map()
        record = g.drafts.boards[4]
        _, state, action = pier_resume(4, record)
        self.assertIn("Port buoy on", state)
        self.assertIn("Starboard buoy on", state)
        self.assertIn("B2 /", state)
        self.assertIn("K1–T1", action)
        for moving in (False, True):
            g = self.open_board(4, resume=True)
            self.assertEqual((g.page, g.hints, g.wire_marker), (1, 1, wire))
            self.assertEqual(g.reviewed_hole, end)
            self.assertFalse(g.moving_wire or g.start or g.past)
            self.assertEqual(g.snapshot(), before)
            if not moving:
                g.move_end(wire, end, marked=True)
                self.assertEqual(g.guided_gap, ("K1", "-"))
                g.show_map()
        g.back()
        g.show_map()
        self.assertNotIn("pier_check", g.drafts.boards[4])
        self.assertIsNone(self.open_board(4, resume=True).indication)

    def test_pier_check_requires_a_fault_and_only_accepts_a_contact_on_that_jumper(self):
        g = self.open_board(1)
        data = {"pier_check": True, "checked_hole": list(g.pins["R2"])}
        self.assertFalse(saved_pier_check(g.circuit, data))
        g.wires = dict.fromkeys(build(g.pins, "+ A, K -"), "Auto")
        g.update()
        g.show_fault()
        self.assertTrue(saved_pier_check(g.circuit, data))
        self.assertFalse(saved_pier_check(g.circuit, {**data, "completed": True}))
        self.assertIsNone(saved_wire_end(g.wire_marker, data))
        for bad in ("yes", 1, [], None):
            self.assertFalse(saved_pier_check(g.circuit, {"pier_check": bad}))
            self.assertIsNone(saved_wire_end(g.wire_marker, {"checked_hole": bad}))
        g.show_map()
        _, state, action = pier_resume(1, g.drafts.boards[1])
        self.assertIn("needs a resistor", state)
        self.assertIn("330 Ω", action)
        self.assertTrue(self.open_board(1, resume=True).wire_marker)

    def test_resume_an_unpowered_not_at_the_checked_contact_or_leave_it_dismissed(self):
        game = self.open_board(7)
        power = game.pins["N+"]
        game.remove(next(w for w in game.wires if power in w))
        game.hints = 1
        game.show_fault()
        game.start_at_fault(power)
        self.assertEqual(game.start, power)
        game.show_map()
        record = game.drafts.boards[7]
        self.assertEqual(record["checked_hole"], list(power))
        self.assertEqual(wiring_preview(7, record), (power, {"L": "?"}, game.circuit.error))
        restored = self.open_board(7, resume=True)
        self.assertFalse(restored.start or restored.past)
        self.assertEqual(restored.repair_socket, power)
        self.assertEqual(restored.hints, 1)
        self.assertEqual(restored.snapshot(), game.snapshot())
        restored.back()
        restored.show_map()
        self.assertNotIn("checked_hole", restored.drafts.boards[7])
        self.assertFalse(self.open_board(7, resume=True).indication)

    def test_stale_or_invalid_contact_cannot_restore_a_different_fault(self):
        game = self.open_board(8)
        game.drafts.save(game)
        passing = {**game.drafts.boards[8], "checked_hole": list(game.pins["P+"])}
        self.assertIsNone(wiring_preview(8, passing))
        game.remove(next(w for w in game.wires if game.pins["P+"] in w))
        game.drafts.save(game)
        for bad in (None, [], "P+", ["hole", True, 0, 0], list(game.pins["A"])):
            data = {**game.drafts.boards[8], "checked_hole": bad}
            self.assertIsNone(wiring_preview(8, data))
            game.drafts.path.write_text(json.dumps({"8": data}))
            restored = self.open_board(8, resume=True)
            self.assertEqual(restored.snapshot(), game.snapshot())
            self.assertFalse(restored.indication or restored.alert or restored.repair_socket)

    def test_untraced_storm_resumes_even_when_the_new_row_passes(self):
        game = self.open_board(50)
        bypass = BUILDS[50].replace("E P1 T1", "E P1, A T1")
        game.wires = dict.fromkeys(build(game.pins, bypass), "Auto")
        game.update()
        game.toggle("A")
        game.tick()
        game.toggle("B")
        game.tick()
        self.assertTrue(game.live.passed)
        self.assertEqual((game.missed_tick.inputs, game.live.inputs), ("1101", "1110"))
        message = game.message
        game.show_map()
        record = game.drafts.boards[50]
        self.assertEqual(record["missed_tick"], "1101")
        lights, status, action = clock_readings(50, record)
        self.assertEqual((lights, status), ({"L1"}, message))
        self.assertIn("Trace last tick", action)
        restored = self.open_board(50, resume=True)
        self.assertEqual(restored.message, message)
        self.assertFalse(restored.indication or restored.hints or restored.alert)
        restored.trace_tick(restored.missed_tick)
        self.assertEqual((restored.marked_case.pin, restored.live.inputs), ("T1", "1110"))
        restored.show_map()
        self.assertNotIn("missed_tick", restored.drafts.boards[50])
        self.assertEqual(restored.drafts.boards[50]["tested_inputs"], "1101")

    def test_untraced_tick_needs_matching_memory_switches_and_a_real_mismatch(self):
        game = self.open_board(50)
        self.assertIsNone(game.missed_tick)
        game.wires = dict.fromkeys(build(game.pins, BUILDS[50].replace("E P1 T1", "E T1, A P1")), "Auto")
        game.update()
        game.toggle("A")
        game.toggle("B")
        game.tick()
        game.show_map()
        record = game.drafts.boards[50]
        self.assertEqual(record["missed_tick"], "1100")
        for bad in ({"missed_tick": []}, {"missed_tick": "1111"}, {"missed_tick": "12"},
                    {"bits": dict(game.bits, Q0=0)}, {"bits": dict(game.bits, B=0)}):
            data = {**record, **bad}
            self.assertIsNone(clock_readings(50, data))
            game.drafts.path.write_text(json.dumps({"50": data}))
            restored = self.open_board(50, resume=True)
            self.assertEqual(restored.snapshot(), game.snapshot())
            self.assertFalse(restored.missed_tick or restored.alert)

    def test_resume_marks_the_sampled_storm_even_after_the_clock_stores_another_row(self):
        game = self.open_board(50)
        bypass = BUILDS[50].replace("E P1 T1", "E T1, A P1")
        game.wires = dict.fromkeys(build(game.pins, bypass, True), "Auto")
        game.update()
        game.toggle("A")
        game.toggle("B")
        game.tick()
        game.trace_tick(game.missed_tick)
        game.show_map()
        record = game.drafts.boards[50]
        self.assertEqual(record["tested_inputs"], "1100")
        row, case = failure_preview(50, record)
        self.assertEqual((row.actual, case.pin), ("0001", "P1"))
        restored = self.open_board(50, resume=True)
        self.assertEqual((restored.live.inputs, restored.marked_case), ("1101", case))
        self.assertEqual(restored.marked_hole, restored.pins["P1"])
        self.assertTrue(restored.alert and restored.indication)
        self.assertFalse(restored.start or restored.past or restored.hints)
        restored.back()
        restored.drafts.save(restored)
        self.assertNotIn("tested_inputs", restored.drafts.boards[50])

    def test_bad_or_passing_test_reference_does_not_discard_a_build(self):
        game = self.open_board(36)
        game.drafts.save(game)
        for pattern in ("10", "xyz", [], 11):
            data = {**game.drafts.boards[36], "tested_inputs": pattern}
            self.assertIsNone(failure_preview(36, data))
            game.drafts.path.write_text(json.dumps({"36": data}))
            restored = self.open_board(36, resume=True)
            self.assertEqual(restored.snapshot(), game.snapshot())
            self.assertFalse(restored.indication or restored.alert)

    def test_repair_resumes_trial_without_rewinding_memory_or_hint_cost(self):
        """Recover trial progress after a repair while retaining stored bits and hint cost."""
        game = self.open_board(45)
        game.toggle("A")
        game.tick()
        game.tick()
        self.interrupt(game)
        restored = self.open_board(45, resume=True)
        self.assertEqual(restored.stage, 0)
        self.assertFalse(restored.ready)
        self.assertFalse(restored.past)
        restored.toggle("A")
        restored.hints = 1
        restored.remove(restored.circuit.fault_wire)
        self.assertEqual(restored.stage, 2)
        self.assertEqual(restored.memory_value(restored.bits), 2)
        restored.tick()
        self.assertEqual(restored.memory_value(restored.bits), 2)
        restored.toggle("A")
        restored.tick()
        self.assertTrue(restored.ready)
        self.assertEqual(restored.rating, 2)

    def test_ignore_invalid_probe_data_without_losing_the_saved_wiring(self):
        game = self.open_board(22)
        game.toggle_meter()
        game.touch_meter(game.pins["M"])
        game.drafts.save(game)
        data = json.loads(game.drafts.path.read_text())
        tip = data["22"]["meter_tips"][0]
        for damaged in (None, {}, [None], [[0, 1]], [tip, tip], [tip, tip, tip], [["hole", 1, 0, 3]],
                        [["hole", 0, 5, -2]], [["hole", 0, 1, True]]):
            with self.subTest(tips=damaged):
                data["22"]["meter_tips"] = damaged
                game.drafts.path.write_text(json.dumps(data))
                resumed = self.open_board(22, resume=True)
                self.assertIsNone(resumed.tips)
                self.assertFalse(resumed.ready)
                self.assertEqual(resumed.wires, game.wires)

    def test_parked_probes_are_remeasured_and_do_not_replay_an_unfinished_move(self):
        game = self.open_board(22)
        game.toggle_meter()
        game.touch_meter(game.pins["+"])
        game.touch_meter(game.pins["M"])
        game.move_tip(1)
        game.show_map()
        resumed = self.open_board(22, resume=True)
        self.assertIsNone(resumed.moving_tip)
        self.assertEqual(resumed.tips, [game.pins["+"], game.pins["M"]])
        self.assertAlmostEqual(resumed.manual_reading[0], 4)
        self.assertFalse(resumed.can_log_reading)
        self.assertEqual(resumed.meter_instruction().control, "Swap tips")
        resumed.swap_tips()
        self.assertTrue(resumed.ready)
        self.assertAlmostEqual(resumed.manual_reading[0], -4)
        resumed.clear_tips()
        resumed.show_map()
        reopened = self.open_board(22, resume=True)
        self.assertIsNone(reopened.tips)
        self.assertTrue(reopened.ready)

    def test_old_counter_save_loads_by_pin_name_even_when_ones_bit_comes_first(self):
        """Restore older counter drafts by terminal name regardless of key order."""
        game = self.open_board(20)
        game.toggle("A")
        game.tick()
        game.drafts.save(game)
        path = game.drafts.path
        data = json.loads(path.read_text())
        data["20"]["bits"] = {"A": 1, "B": 0, "Q0": 1, "Q1": 0}
        data["20"]["stage"] = 1  # Legacy saves counted live practice on the final puzzle.
        del data["20"]["hint_page"]
        path.write_text(json.dumps(data))
        restored = self.open_board(20, resume=True)
        self.assertEqual(restored.live.actual, "0110")
        self.assertEqual(restored.stage, 1)
        self.assertEqual(restored.live.lit, {"L0"})
        restored.tick()
        self.assertEqual(restored.live.actual, "1011")
        self.assertEqual(restored.live.lit, {"L1"})
        self.assertEqual(restored.stage, 1)

    def test_older_ferry_gate_draft_keeps_its_jumpers_when_the_permit_is_added(self):
        """Fit the expanded level around a saved circuit that predates the permit."""
        game = self.open_board(27)
        legacy = replace(game.level, modules=game.level.modules[:4])
        old_slots = game.slots[:4]
        pins = pin_holes(legacy, old_slots)
        old_wires = build(pins, "A O1, B O2, O L, K R1, R2 -")
        game.drafts.save(game)
        path = game.drafts.path
        data = json.loads(path.read_text())
        data["27"].update(
            slots=data["27"]["slots"][:4],
            wires=[[list(a), list(b), "Auto"] for a, b in old_wires],
            bits={"A": 1, "B": 0},
            stage=1,
        )
        path.write_text(json.dumps(data))
        restored = self.open_board(27, resume=True)
        self.assertEqual(restored.slots, [*old_slots, None, None])
        self.assertEqual(restored.wires, dict.fromkeys(old_wires, "Auto"))
        self.assertEqual(restored.bits, {"A": 1, "B": 0, "C": 0})
        self.assertEqual(restored.stage, 0)

    def test_remove_only_the_wire_that_recovers_a_logged_measurement_after_relaunch(self):
        for number, added in ((22, "M +"), (22, "S1 S2"), (22, "- R2"), (25, "4 -"), (25, "6 3")):
            with self.subTest(number=number, added=added):
                g = self.open_board(number)
                g.move_probes()
                self.assertTrue(g.ready)
                g.drafts.save(g)
                # The distracting jumper can be the first of several wires on this strip.
                wire, = build(g.pins, added, alternate=True)
                g.wires = {wire: "Pink", **g.wires}
                g.update()
                g.show_fault()
                self.assertEqual(g.wire_marker, wire)
                self.assertIn("restores your readings", g.indication[2])
                self.assertEqual(g.measured, 0)
                if added == "6 3":
                    self.assertIn("both inputs", g.message)
                if added == "4 -":
                    self.assertIn("−5 V", g.message)
                g.show_map()
                restored = self.open_board(number, resume=True)
                self.assertIn("restores your readings", restored.indication[2])
                self.assertEqual(restored.measured, 0)
                restored.remove_displayed_wire(wire)
                self.assertTrue(restored.ready)
                self.assertEqual((restored.measured, restored.hints), (1, 0))

    def test_a_plausible_zero_on_a_faulty_board_returns_as_a_preview_only(self):
        for number, added in ((22, "M +"), (24, "F1 F2"), (25, "6 3")):
            with self.subTest(number=number):
                g = self.open_board(number)
                wire, = build(g.pins, added)
                g.wires[wire] = "Blue"
                g.update()
                g.move_probes()
                self.assertIn("Both tips", g.message)
                self.assertEqual((g.probe_index, g.measured), (1, 0))
                g.show_map()
                _, status, action = pier_resume(number, g.drafts.boards[number])
                self.assertIn("Preview only", status)
                self.assertIn("0.00 V", status)
                self.assertIn("Check circuit", action)
                restored = self.open_board(number, resume=True)
                self.assertEqual(restored.message, action)
                self.assertEqual((restored.probe_index, restored.measured), (1, 0))
                restored.show_fault()
                restored.remove_displayed_wire(wire)
                self.assertFalse(restored.circuit.error or restored.ready or restored.measured)
                restored.move_probes()
                self.assertTrue(restored.ready)

    def test_no_reading_is_promised_for_a_circuit_that_was_never_measured(self):
        g = self.open_board(22)
        wire, = build(g.pins, "M -")
        g.wires[wire] = "Auto"
        g.update()
        g.show_fault()
        self.assertEqual(g.wire_marker, wire)
        self.assertNotIn("readings", g.indication[2])
        g.remove_displayed_wire(wire)
        self.assertFalse(g.circuit.error or g.measured or g.ready)

    def test_probe_credit_is_specific_to_the_tested_connections(self):
        """Associate completed readings with the wiring on which they were taken."""
        game = self.open_board(23)
        game.move_probes()
        self.interrupt(game)
        restored = self.open_board(23, resume=True)
        restored.wires = dict.fromkeys(build(restored.pins, "+ R2, W T1, - U1, R1 T2 U2 M"), "Auto")
        restored.update()
        self.assertFalse(restored.circuit.error)
        self.assertEqual((restored.measured, restored.probe_index), (0, 0))
        restored.wires = dict.fromkeys(build(restored.pins, BUILDS[23], alternate=True), "Auto")
        restored.update()
        self.assertEqual((restored.measured, restored.probe_index), (1, 1))
        restored.move_probes()
        self.assertTrue(restored.ready)

    def test_missing_or_corrupt_checkpoint_does_not_discard_the_build_or_grant_credit(self):
        """Keep valid wiring but reset unverified progress when checkpoint data is bad."""
        game = self.open_board(8)
        game.toggle("A")
        game.toggle("B")
        game.check()
        game.advance(10)
        self.assertEqual(game.stage, 1)
        self.interrupt(game)
        path = game.drafts.path
        data = json.loads(path.read_text())
        checkpoint = data["8"].pop("last_check")
        for bad in (
            None,
            {},
            checkpoint | {"stage": True},
            checkpoint | {"stage": 3},
            checkpoint | {"groups": [[{}] * len(game.level.pins)]},
            checkpoint | {"groups": [["A"]]},
        ):
            with self.subTest(bad=bad):
                if bad is not None:
                    data["8"]["last_check"] = bad
                path.write_text(json.dumps(data))
                restored = self.open_board(8, resume=True)
                self.assertEqual(restored.snapshot(), game.snapshot())
                restored.remove(restored.circuit.fault_wire)
                self.assertFalse(restored.circuit.error)
                self.assertEqual(restored.stage, 0)
