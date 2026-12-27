"""Track real data changes separately from the clock in the Mini datasheet."""

import unittest
from unittest.mock import patch

from battery_quest.island import island_guide, memory_sheet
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
