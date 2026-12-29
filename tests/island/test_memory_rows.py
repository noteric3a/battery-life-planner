"""Interactive target rows use the lesson's truth table and never tick the live board."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tests.island import test_campaign as play
from battery_quest.common.console import font
from battery_quest.island import clock_art, memory_rows, six_seven
from battery_quest.island.island_guide import target_row_button
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_route import AURORA, MEMORY

pg = play.pg


class RowTransitions(unittest.TestCase):
    def test_all_target_rows_read_the_old_pair_simultaneously_and_then_recompute_lamps(self):
        game = SimpleNamespace(time=0.)
        for number in MEMORY + AURORA:
            level = ALL_LEVELS[number]
            inputs = level.inputs.split()
            for index, targets in enumerate(level.table):
                with self.subTest(number=number, index=index):
                    view = memory_rows.RowView(level, index, 0.)
                    original = view.current.copy()
                    for key in view.buttons:
                        view.act(game, key)
                        self.assertEqual(view.current[key], 1 - original[key])
                        for q in view.memory:
                            self.assertEqual(view.current[q], original[q])
                        view.act(game, key)
                        self.assertEqual(view.current, original)
                    # Table positions count up in binary, with Q1 and then Q0 last.
                    count = 2 if "Q1" in inputs else 1
                    mask = 2 ** count - 1
                    captured = int(targets[-count:], 2)
                    after = (index & ~mask) | captured
                    self.assertEqual(view.following, after)
                    self.assertEqual(memory_rows.bits(view.current, level.outputs), targets)
                    self.assertEqual(memory_rows.bits(view.future, level.outputs), level.table[after])
                    view.act(game, "tick")
                    self.assertEqual(view.row, after)
                    self.assertEqual(view.previous, original)
                    self.assertEqual(memory_rows.bits(view.current, level.outputs), level.table[after])
                    self.assertEqual(memory_rows.bits(view.current, view.memory), targets[-count:])
                    view.act(game, "reset")
                    self.assertEqual(view.current, original)

    def test_echo_reads_old_q0_and_a_comet_can_go_dark_while_q_is_high(self):
        g = SimpleNamespace(time=.4)
        echo = memory_rows.RowView(ALL_LEVELS[44], 8, 0)
        echo.act(g, "tick")
        self.assertEqual((echo.row, echo.current["Q1"], echo.current["D1"]), (9, 0, 1))
        echo.act(g, "tick")
        self.assertEqual((echo.row, echo.current["Q1"]), (11, 1))
        comet = memory_rows.RowView(ALL_LEVELS[46], 0, 0)
        comet.act(g, "A")
        self.assertEqual((comet.current["Q0"], comet.current["L"]), (0, 1))
        comet.act(g, "tick")
        self.assertEqual((comet.current["Q0"], comet.current["L"]), (1, 0))


class RowPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        p = self.p = play.CampaignChecks()
        self.addCleanup(p.doCleanups)
        p.setUp()
        self.app, self.g = p.app, p.g
        self.click = p.click

    def key(self, key, repeat=False, mod=0):
        self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=mod, repeat=repeat))

    def frame(self, dt=.12):
        self.app.advance(dt)
        self.app.draw()

    def test_row_click_storm_reset_and_lesson_handoff_leave_both_copies_untouched(self):
        g = self.g
        g.begin(50)
        self.p.place_wires(50, alternate=True)
        g.teach()
        self.frame()
        self.key(pg.K_d)
        self.frame()
        self.assertEqual(g.mode, "sheet")
        before = g.example.bits.copy(), g.snapshot(), g.pin_setting, g.pin_stored, g.drafts.path.read_bytes()
        # Deliberately choose A=1, B=0, Q=00, independently of the highlighted row.
        self.click((1075, 225))  # First row in the right bank of the Nano sheet.
        self.key(pg.K_t)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.memory_rows.row), ("memory_rows", 8))
        self.frame()
        self.key(pg.K_t, repeat=True)
        self.key(pg.K_2, mod=pg.KMOD_CTRL)
        self.assertEqual(g.memory_rows.row, 8)
        for pair in ("01", "11", "10", "00", "01"):
            self.key(pg.K_t)
            with patch.object(six_seven, "signal", wraps=six_seven.signal) as signal:
                self.frame(.08)
            self.assertEqual(signal.call_args.args[4], pair)
            self.assertEqual(g.memory_rows.row, 8 + int(pair, 2))
        self.click((116, memory_rows.SWITCHES[1].top - 24))
        self.assertEqual(g.memory_rows.row, 13)
        self.key(pg.K_t)
        self.assertEqual(g.memory_rows.row, 12)
        self.key(pg.K_r)
        self.assertEqual(g.memory_rows.row, 8)
        self.key(pg.K_ESCAPE)
        for key in (pg.K_DOWN, pg.K_1, pg.K_t, pg.K_z, pg.K_ESCAPE):
            self.key(key)
        self.frame()
        self.assertEqual(g.mode, "sheet")
        self.assertEqual((g.example.bits, g.snapshot(), g.pin_setting, g.pin_stored, g.drafts.path.read_bytes()), before)
        self.click(target_row_button(g.level).center)
        self.frame()
        self.assertEqual(g.memory_rows.row, memory_rows.current_row(g))
        self.click(memory_rows.BACK.center)
        self.frame()
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "lesson")

    def test_both_nano_table_banks_open_each_displayed_input_and_memory_pair(self):
        g = self.g
        for number in (20, 50):
            g.begin(number)
            g.datasheet(next(m for m in g.level.modules if m.is_controller))
            self.frame()
            for index in range(16):
                with self.subTest(number=number, index=index):
                    x = 849 if index < 8 else 1075
                    self.click((x, 225 + 28 * (index % 8)))
                    self.assertEqual((g.mode, g.memory_rows.row), ("memory_rows", index))
                    self.frame()
                    self.key(pg.K_ESCAPE)
                    self.frame()
                    self.assertEqual(g.mode, "sheet")
            self.key(pg.K_ESCAPE)
            self.frame()

    def test_tag_reader_practice_compares_the_read_signal_without_touching_the_sample(self):
        g = self.g
        g.begin(47)
        self.p.place_wires(47)
        g.toggle("A")
        g.tick()
        self.assertEqual((g.bits, g.live.actual), ({"A": 1, "Q0": 1}, "01"))
        g.datasheet()
        self.frame()
        saved = g.snapshot(), g.bits.copy(), g.last_sample, g.stage, g.drafts.path.read_bytes()
        self.key(pg.K_z)
        self.frame()
        self.key(pg.K_LEFT)
        with patch.object(memory_rows, "center", wraps=memory_rows.center) as center:
            self.frame()
        drawn = [call.args[1] for call in center.call_args_list]
        self.assertIn("Pass", drawn)
        self.assertEqual(drawn.count("Reader L"), 2)
        self.assertLess(drawn.index("1 · Read signal"), drawn.index("0 · Reader idle"))
        self.click(memory_rows.TICK.center)
        self.assertEqual(g.memory_rows.explain(47)[1][1], "Read signal before Tick. Reader idle now.")
        self.key(pg.K_t)
        self.assertEqual(g.memory_rows.explain(47)[1][1], "Reader idle before Tick and now.")
        self.key(pg.K_ESCAPE)
        self.frame()
        self.assertEqual(g.mode, "sheet")
        self.assertEqual((g.snapshot(), g.bits, g.last_sample, g.stage, g.drafts.path.read_bytes()), saved)

    def test_real_sheet_with_a_missing_wire_keeps_board_and_practice_separate(self):
        g = self.g
        g.begin(44)
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        g.datasheet(next(m for m in g.level.modules if "D1" in m.pins))
        self.frame()
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.assertIsNone(g.next_memory)
        before = g.snapshot(), g.pin_setting, g.pin_stored, g.bits.copy(), g.hints
        self.key(pg.K_z)
        self.frame(.1)
        self.assertEqual(g.memory_rows.row, 0)
        self.key(pg.K_LEFT)
        self.assertEqual(g.memory_rows.row, 15)
        self.key(pg.K_RIGHT)
        self.key(pg.K_KP1)
        self.key(pg.K_t)
        self.frame(.1)
        self.assertEqual(g.memory_rows.row, 9)
        first = pg.image.tobytes(g.c.screen, "RGB")
        self.frame(.88)
        self.assertTrue(first == pg.image.tobytes(g.c.screen, "RGB"))
        self.key(pg.K_z)
        self.frame()
        self.assertEqual(g.mode, "sheet")
        self.assertEqual((g.snapshot(), g.pin_setting, g.pin_stored, g.bits, g.hints), before)
        self.assertIsNone(g.next_memory)

    def test_all_guide_lines_fit_and_a_nonmemory_sheet_has_no_extra_controls(self):
        for number in MEMORY + AURORA:
            level = ALL_LEVELS[number]
            for row in range(len(level.table)):
                view = memory_rows.RowView(level, row, 0.)
                for action in ("open", *view.buttons, "tick", "reset", "next"):
                    if action != "open":
                        view.act(self.g, action)
                    for line in view.explain(number)[1]:
                        self.assertLessEqual(font(30).size(line)[0], clock_art.BUBBLE.w - 46, line)
        self.g.begin(13)
        self.g.datasheet()
        self.frame()
        self.assertNotIn(target_row_button(self.g.level), [rect for rect, _ in self.g.c.targets])
        self.key(pg.K_z)
        self.assertEqual(self.g.mode, "sheet")
