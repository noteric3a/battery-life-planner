"""Use the optional diagnosis through the lesson, with real gates and safe return."""

from copy import deepcopy
import json

from battery_quest.common.wiring import normalized_wire
from battery_quest.island import dock_inspection as dock, lesson_zoom
from battery_quest.island.island_circuit import Circuit
from battery_quest.island.island_levels import LESSONS
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class DockInspectionChecks(BoardWindowFixture):
    def lesson_end(self):
        g = self.g
        g.tell(g.teach)
        self.frame()
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "lesson")
        self.assertGreater(g.example.last_step, 0)
        self.assertNotIn(dock.ENTRY, [rect for rect, _ in g.c.targets])
        self.key(pg.K_i)
        self.assertEqual(g.example.step, 0)
        while g.example.step < g.example.last_step:
            self.key(pg.K_RETURN)

    def campaign_state(self):
        g = self.g
        files = {p.name: p.read_bytes() for p in (g.path, g.drafts.path) if p.exists()}
        return (g.snapshot(), g.example, g.example.step, g.example.bits.copy(), g.example.controls,
                g.hints, g.start, g.past[:], g.future[:], dict(g.best), deepcopy(g.drafts.boards), files)

    def test_both_discriminating_choices_and_reversible_real_replacements(self):
        for steady, first in ((True, 0), (False, 1)):
            with self.subTest(steady=steady, first=first):
                self.app.settings["reduced_motion"] = steady
                self.begin(8)
                self.lesson_end()
                self.click(dock.ENTRY.center)
                g = self.g
                panel = g.inspection
                self.assertEqual((g.mode, panel.stage), ("dock_inspection", "inspect"))
                self.assertNotIn(dock.VIEW, [rect for rect, _ in g.c.targets])
                self.key(pg.K_v)
                self.assertFalse(panel.show_results)
                for kind, outputs in (("AND", "0001"), ("OR", "0111")):
                    circuit = panel.circuits[kind]
                    self.assertEqual("".join(row.actual for row in circuit.rows), outputs)
                    self.assertFalse(any((circuit.short, circuit.bare_leds, circuit.unpowered_buttons,
                                          circuit.gate_supply_faults, circuit.floating_input)))
                self.key(pg.K_1)  # No visible replacements yet.
                self.key(pg.K_RETURN)
                self.assertEqual((panel.tests, panel.feedback), ({"00"}, "A 0   B 0 matched."))
                self.key(pg.K_RETURN)
                self.assertEqual(panel.tests, {"00"})
                self.click(dock.SWITCHES[0].center)
                self.assertEqual(panel.feedback, "")
                self.key(pg.K_b)
                self.key(pg.K_RETURN)
                self.assertEqual((panel.tests, panel.stage), ({"00", "11"}, "inspect"))
                self.click(dock.SWITCHES[first].center)
                self.assertEqual(panel.feedback, "")
                self.assertIsNone(panel.difference)  # Live comparison still needs a deliberate Test.
                self.player.meter_key(pg.K_RETURN)
                self.player.meter_key(pg.K_1)  # Queued before the repair controls are painted.
                self.assertIsNone(panel.fitted)
                self.frame()
                observed, expected = panel.difference
                inputs = "01" if first == 0 else "10"
                self.assertEqual((observed.inputs, observed.actual, expected.actual), (inputs, "1", "0"))
                self.key(pg.K_a)
                self.assertIs(panel.difference[0], observed)
                self.key(pg.K_RETURN)  # Verify is inactive until a part has been fitted.
                self.assertEqual(panel.verified, ())
                self.key(pg.K_KP2)
                self.click(dock.ACTION.center)
                self.assertEqual([row.passed for row in panel.verified], [True, False, False, True])
                rejected = panel.verified
                self.assertTrue(panel.show_results)
                self.click(dock.VIEW.center)
                self.assertFalse(panel.show_results)
                self.key(pg.K_a)
                self.assertIs(panel.verified, rejected)
                self.assertIs(panel.difference[0], observed)
                self.key(pg.K_v)
                self.assertTrue(panel.show_results)
                self.click(dock.FITS[0].center)
                self.assertEqual(panel.verified, ())
                self.assertFalse(panel.show_results)
                self.assertNotIn(dock.VIEW, [rect for rect, _ in g.c.targets])
                self.key(pg.K_KP_ENTER)
                self.assertEqual(panel.stage, "complete")
                self.assertTrue(all(row.passed for row in panel.verified))
                passed = panel.verified
                self.key(pg.K_v)
                self.assertFalse(panel.show_results)
                self.key(pg.K_b)
                self.assertIs(panel.verified, passed)
                self.assertEqual(panel.stage, "complete")
                self.click(dock.VIEW.center)
                self.assertTrue(panel.show_results)
                self.click(dock.RETRY.center)
                self.assertEqual((panel.stage, panel.bits, panel.difference, panel.verified), ("inspect", 0, None, ()))
                self.assertFalse(panel.show_results)
                self.click(dock.BACK.center)
                self.assertEqual(g.mode, "lesson")

    def test_verification_row_selects_live_inputs_without_changing_the_result(self):
        self.begin(8)
        self.lesson_end()
        before = self.campaign_state()
        self.key(pg.K_i)
        panel = self.g.inspection
        for key in (pg.K_a, pg.K_RETURN, pg.K_2, pg.K_RETURN):
            self.key(key)
        previous = panel.difference, panel.verified, panel.tests.copy()
        b_only = (110, 393)
        both_on = (110, 495)

        self.click(b_only)
        self.assertEqual((panel.bits, panel.show_results), (1, True))
        self.assertEqual((panel.difference, panel.verified, panel.tests), previous)
        self.player.meter_key(pg.K_v)
        self.press(both_on)  # The previous table is still painted.
        self.release(both_on)
        self.assertEqual((panel.bits, panel.show_results), (1, False))
        self.frame()
        self.assertEqual([panel.circuits[kind].rows[panel.bits].actual for kind in ("AND", "OR")], ["0", "1"])

        self.key(pg.K_a)
        self.key(pg.K_b)
        self.assertEqual(panel.bits, 2)
        self.key(pg.K_v)
        self.player.meter_key(pg.K_1)
        self.press(both_on)  # Fitting another gate must retire the old row.
        self.release(both_on)
        self.assertEqual((panel.bits, panel.verified, panel.show_results), (2, (), False))
        self.frame()
        self.key(pg.K_KP_ENTER)
        passed = panel.verified
        self.click(both_on)
        self.assertEqual((panel.bits, panel.stage, panel.show_results), (3, "complete", True))
        self.assertIs(panel.verified, passed)
        self.key(pg.K_v)
        self.assertEqual(panel.circuits["AND"].rows[panel.bits].actual, "1")
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.campaign_state(), before)

    def test_resumed_board_and_exact_lesson_page_survive_both_return_paths(self):
        self.begin(8)
        g = self.g
        for pin in ("A", "P1"):
            self.use(board.point(g.pins[pin]))
        old = json.loads(g.drafts.path.read_text())
        self.assertIn("8", old)
        for field in ("inventory_first", "last_check"):
            old["8"].pop(field, None)
        g.drafts.path.write_text(json.dumps(old))
        old_stars = {0: 0, **dict.fromkeys(range(1, 8), 2)}
        g.path.write_text(json.dumps(old_stars))
        wires = dict(g.wires)
        self.g = g = self.player.reopen_island()
        self.app = self.player.app
        self.app.attach_window()
        self.ui = self.app.workspace
        self.assertEqual(g.best, old_stars)
        g.begin(8)
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual(g.wires, wires)
        self.lesson_end()
        self.key(pg.K_z)
        self.assertIs(g.example.controls, lesson_zoom.LARGE)
        self.key(pg.K_1)
        self.assertIn(dock.LARGE_ENTRY, [rect for rect, _ in g.c.targets])
        before = self.campaign_state()
        self.player.meter_key(pg.K_i)
        self.player.meter_key(pg.K_a)  # No painted dock controls yet.
        self.assertEqual(g.inspection.bits, 0)
        self.frame()
        self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
        self.key(pg.K_TAB)
        self.key(pg.K_SPACE)
        self.assertEqual(g.inspection.bits, 2)
        self.player.meter_key(pg.K_ESCAPE)
        self.player.meter_key(pg.K_RETURN)  # Still the displayed inspection, even after Escape.
        self.frame()
        self.assertEqual(g.mode, "lesson")
        self.assertEqual(self.campaign_state(), before)
        self.click(dock.LARGE_ENTRY.center)
        self.assertEqual(g.inspection.bits, 0)
        self.click(dock.BACK.center)
        self.assertEqual(self.campaign_state(), before)
        self.key(pg.K_RETURN)
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.wires, wires)

    def test_an_open_input_is_neither_a_low_signal_nor_a_gate_diagnosis(self):
        panel = dock.DockInspection(LESSONS[8])
        # Remove B's signal wire, keeping every supply and the protected lamp connected.
        faulty = panel.circuits["OR"]
        removed = normalized_wire(faulty.pins["B"], faulty.pins["P2"])
        wires = [wire for wire in faulty.wires if wire != removed]
        panel.circuits["OR"] = Circuit(faulty.lesson, faulty.pins, wires)
        self.assertEqual([row.actual for row in panel.circuits["OR"].rows], ["?"] * 4)
        for bits in range(4):
            panel.bits = bits
            panel.test(0)
            self.assertIn("no definite result", panel.feedback)
            self.assertIsNone(panel.difference)
