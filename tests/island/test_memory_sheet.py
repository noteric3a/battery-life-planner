"""Track real data changes separately from the clock in the Mini datasheet."""

import unittest
from unittest.mock import patch

from battery_quest.common.wiring import strip
from battery_quest.island import island_guide, island_sheet, memory_rows, memory_sheet
from tests.island import test_clock_prediction as prediction

pg = prediction.pg


class MemorySheetPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prediction.ClockPredictionPlay.setUpClass()
        cls.addClassCleanup(prediction.ClockPredictionPlay.doClassCleanups)

    def setUp(self):
        p = self.player = prediction.ClockPredictionPlay()
        self.addCleanup(p.doCleanups)
        p.setUp()
        self.g, self.key, self.click, self.frame = p.game, p.key, p.click, p.frame

    def enter(self, level=40, *, alternate=True, steady=False):
        g = self.g
        self.player.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        g.begin(level)
        self.player.route.p.place_wires(level, alternate=alternate)
        self.frame()
        self.click((837, 35))
        self.frame()
        self.assertEqual((g.mode, g.sheet_module.pins), ("sheet", ("D0", "Q0")))
        self.top = island_guide.practice_area(g.level).top + 64
        self.copy, self.tick, self.flip = memory_sheet.controls(self.top)

    def board(self):
        g = self.g
        return (g.snapshot(), g.bits.copy(), tuple(g.past), tuple(g.future), g.hints, g.stage,
                g.drafts.path.read_bytes())

    def test_two_banks_of_eight_keep_the_selected_chip_and_every_target(self):
        self.enter(43, steady=True)
        g = self.g
        before = self.board()
        self.key(pg.K_DOWN)
        self.frame()
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.frame()
        self.assertEqual(g.sheet_module.pins, ("D1", "Q1"))
        steps = list(g.pin_steps)
        for i in range(16):
            rect = pg.Rect(742 + 226 * (i // 8), 211 + 28 * (i % 8), 214, 28)
            self.assertIn(rect, [area for area, _ in g.c.targets])
            self.click(rect.center)
            self.frame()
            self.assertEqual((g.mode, g.memory_rows.row), ("memory_rows", i))
            self.key(pg.K_t)
            self.frame()
            self.click(memory_rows.BACK.center)
            self.frame()
            self.assertEqual((g.mode, g.sheet_module.pins), ("sheet", ("D1", "Q1")))
            self.assertEqual(list(g.pin_steps), steps)
        self.assertEqual(self.board(), before)

    def test_real_forecast_highlights_the_selected_bit_and_ignores_a_practice_tick(self):
        self.enter(43)
        g = self.g
        self.key(pg.K_DOWN)
        self.frame()
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.assertEqual(g.pin_stored, 1)
        with (patch.object(island_sheet, "center", wraps=island_sheet.center) as board,
              patch.object(memory_sheet, "center", wraps=memory_sheet.center) as practice):
            self.frame()
        labels = [c.args[1] for c in board.call_args_list]
        self.assertIn("Your board B1", labels)
        self.assertIn("After Tick", labels)
        selected = [c.args[1] for c in board.call_args_list
                    if c.args[1].startswith("Q") and c.args[4] == island_sheet.GOLD]
        self.assertEqual(selected, ["Q1=0", "Q1=0"])
        self.assertEqual(labels.count("Q0=0"), 2)
        self.assertIn("Tick copied 1. Q1 went from 0 to 1.", [c.args[1] for c in practice.call_args_list])

    def test_both_missing_inputs_pause_the_real_forecast_and_keep_practice_available(self):
        self.enter(43)
        g = self.g
        self.key(pg.K_ESCAPE)
        self.frame()
        for pin in ("D1", "D0"):
            g.remove(next(w for w in g.wires if strip(g.pins[pin]) in map(strip, w)))
        before = self.board()
        g.datasheet(next(m for m in g.level.modules if m.pins[0] == "D1"))
        self.frame()
        self.key(pg.K_1)
        self.key(pg.K_t)
        with patch.object(island_sheet, "center", wraps=island_sheet.center) as paint:
            self.frame()
        labels = [c.args[1] for c in paint.call_args_list]
        self.assertIn("Tick paused", labels)
        self.assertIn("D1 and D0", labels)
        self.assertNotIn("After Tick", labels)
        self.assertEqual((g.pin_stored, g.next_memory), (1, None))
        self.assertEqual(self.board(), before)

    def test_lesson_predicts_the_next_sample_even_when_data_changes_after_a_tick(self):
        g = self.g
        g.begin(40)
        self.player.route.p.place_wires(40, alternate=True)
        g.teach()
        self.frame()
        self.key(pg.K_d)
        self.frame()
        self.click(memory_sheet.FULL_REFERENCE.center)
        self.frame()
        chip = next(m for m in g.level.modules if m.label == "D flip-flop")
        g.select_pin_demo(chip)
        self.frame()
        before = self.board(), g.example.bits.copy()
        for _ in range(2):
            self.key(pg.K_t)
            self.key(pg.K_1)
            with (patch.object(memory_sheet, "center", wraps=memory_sheet.center) as paint,
                  patch.object(memory_sheet, "draw_memory_result") as mounted):
                self.frame()
            mounted.assert_not_called()
            labels = [c.args[1] for c in paint.call_args_list]
            self.assertIn("Next practice Tick", labels)
            self.assertNotEqual(g.pin_setting, g.pin_stored)
            self.assertEqual([s for s in labels if str(s).startswith("Q0=")],
                             [f"Q0={g.pin_stored}", f"Q0={g.pin_setting}"])
        self.assertEqual((self.board(), g.example.bits), before)

    def test_freeze_frame_focus_preserves_the_sample_through_full_reference_and_row_lookup(self):
        g = self.g
        g.begin(40)
        self.player.route.p.place_wires(40, alternate=True)
        g.teach()
        self.frame()
        before = self.board(), g.example.bits.copy()

        self.key(pg.K_d)
        self.frame()
        self.assertTrue(g.sheet_practice)
        for key in (pg.K_z, pg.K_F3, pg.K_DOWN):
            self.key(key)
        self.assertEqual((g.mode, g.sheet_module.pins), ("sheet", ("D0", "Q0")))
        self.key(pg.K_t)
        self.assertEqual((g.pin_setting, g.pin_stored), (0, 0))
        self.click(memory_sheet.FOCUSED_FLIP.center)
        self.assertEqual((g.pin_setting, g.pin_stored), (1, 0))
        self.click(memory_sheet.FOCUSED_TICK.center)
        self.key(pg.K_1)
        self.assertEqual((g.pin_setting, g.pin_stored), (0, 1))
        steps = list(g.pin_steps)

        self.click(memory_sheet.FULL_REFERENCE.center)
        self.frame()
        self.assertFalse(g.sheet_practice)
        self.click((962, 313))
        self.frame()
        self.assertEqual((g.mode, g.memory_rows.row), ("memory_rows", 2))
        self.key(pg.K_t)
        self.key(pg.K_ESCAPE)
        self.frame()
        self.key(pg.K_d)
        self.frame()
        self.assertTrue(g.sheet_practice)
        self.assertEqual((g.pin_setting, g.pin_stored, list(g.pin_steps)), (0, 1, steps))
        self.key(pg.K_c)
        self.frame()
        self.assertEqual(g.mode, "clock_lab")
        self.key(pg.K_ESCAPE)
        self.frame()
        self.assertTrue(g.sheet_practice)
        self.key(pg.K_ESCAPE)
        self.frame()
        self.assertEqual(g.mode, "lesson")
        self.assertEqual((self.board(), g.example.bits), before)

    def test_focused_sheet_waits_for_the_reference_before_accepting_lookup_keys(self):
        g = self.g
        g.begin(40)
        g.teach()
        self.frame()
        self.key(pg.K_d)
        self.frame()
        self.assertTrue(g.sheet_practice)
        self.key(pg.K_d)
        self.key(pg.K_z)
        self.key(pg.K_DOWN)
        self.assertFalse(g.sheet_practice)
        self.assertEqual((g.mode, g.sheet_module.pins), ("sheet", ("D0", "Q0")))
        self.frame()
        self.key(pg.K_z)
        self.assertEqual(g.mode, "memory_rows")

    def test_fast_changes_hold_the_sample_and_hover_reads_history(self):
        self.enter()
        g = self.g
        before = self.board()
        for code in (pg.K_KP1, pg.K_t, pg.K_1):
            self.key(code)
        self.assertEqual(list(g.pin_steps), [
            ("Start", 0, 0), ("Change", 1, 0), ("Tick", 1, 1), ("Change", 0, 1)])
        with patch.object(memory_sheet, "storage_cell", wraps=memory_sheet.storage_cell) as cell:
            self.frame(.08)
            self.assertEqual(cell.call_args.args[4], (0, 1))
            self.assertIsNotNone(cell.call_args.args[5])
        with patch.object(pg.mouse, "get_pos", return_value=(620, self.top + 69)), patch.object(
                memory_sheet, "center", wraps=memory_sheet.center) as labels:
            self.frame(.5)
            text = " ".join(labels.call_args.args[1].split())
            self.assertEqual(text, "Earlier Tick D0 = 1 Q0 = 1")
        self.assertEqual((g.pin_setting, g.pin_stored), (0, 1))
        self.click(self.tick.center)
        self.click(self.tick.center)
        self.click(memory_sheet.data_button(self.top).center)
        # Keep one more move than we display for the incoming edges of the oldest column.
        self.assertEqual(list(g.pin_steps), [
            ("Tick", 1, 1), ("Change", 0, 1), ("Tick", 0, 0), ("Tick", 0, 0), ("Change", 1, 0)])
        self.assertEqual(self.board(), before)

    def test_copy_needs_a_visible_button_and_a_different_reading(self):
        self.enter(43, alternate=False, steady=True)
        g = self.g
        before = self.board()
        self.key(pg.K_1)
        self.key(pg.K_b)  # No Copy button drawn yet.
        self.assertEqual(g.pin_setting, 1)
        self.frame()
        self.assertIn(self.copy, [area for area, _ in g.c.targets])
        self.key(pg.K_1)
        g.c.hit(self.copy.center)  # Now the copy is stale. Keep the three columns.
        self.frame()
        self.assertNotIn(self.copy, [area for area, _ in g.c.targets])
        self.key(pg.K_b)
        self.assertEqual(len(g.pin_steps), 3)
        self.click(self.flip.center)
        self.key(pg.K_t)
        self.key(pg.K_1)
        with patch.object(memory_sheet, "storage_cell", wraps=memory_sheet.storage_cell) as cell:
            self.frame(.09)
            self.assertIsNone(cell.call_args.args[5])
        self.assertEqual((g.pin_setting, g.pin_stored), (0, 1))
        self.key(pg.K_b)
        self.assertEqual(list(g.pin_steps), [("Start", 0, 0)])
        self.assertIsNone(g.pin_tick_at)
        self.assertEqual(self.board(), before)

    def test_practice_survives_clock_lab_and_target_view_until_chip_changes(self):
        self.enter(43)
        g = self.g
        before = self.board()
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.frame()
        steps = tuple(g.pin_steps)
        # Clicking the highlighted D0 row again isn't a request to copy the real board.
        self.click((405, 260))
        self.assertEqual(tuple(g.pin_steps), steps)
        self.assertEqual((g.pin_setting, g.pin_stored), (1, 1))
        for key, mode in ((pg.K_c, "clock_lab"), (pg.K_z, "memory_rows")):
            self.key(key)
            self.frame()
            self.assertEqual(g.mode, mode)
            self.key(pg.K_t)
            self.key(pg.K_ESCAPE)
            self.frame()
            self.assertEqual(g.mode, "sheet")
            self.assertEqual(tuple(g.pin_steps), steps)
        self.key(pg.K_DOWN)
        self.key(pg.K_t)
        self.frame()
        self.assertEqual(g.sheet_module.pins, ("D1", "Q1"))
        self.assertEqual(list(g.pin_steps), [("Start", 0, 0)])
        self.key(pg.K_1)
        self.assertEqual(g.pin_steps[-1], ("Change", 1, 0))
        self.assertEqual(self.board(), before)
