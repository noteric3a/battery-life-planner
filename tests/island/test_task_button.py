"""Exercise the raised task in both board views, including a mouse to keyboard handoff."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.common.console import font
from battery_quest.workbench.drawer_keys import CHECKLIST
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui


class TaskButtonChecks(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(pg.display, "get_window_size", return_value=(640, 392)))

    def current(self):
        active = [r for r, _ in self.g.c.targets if CHECKLIST.contains(r)]
        self.assertEqual(len(active), 1)
        return active[0]

    def ready_row(self):
        self.begin(8, True)
        self.key(pg.K_1)
        self.key(pg.K_2)
        self.assertTrue(self.g.can_record)
        self.assertEqual(self.g.stage, 0)

    def test_mouse_opened_tasks_records_one_ready_observation_on_enter(self):
        self.ready_row()
        g = self.g
        self.click(ui.TASKS.center)
        first = self.current()
        self.key(pg.K_RETURN, repeat=True)
        self.key(pg.K_RETURN, mod=pg.KMOD_CTRL)
        self.assertEqual((self.ui.drawer, g.mode), ("tasks", "play"))
        self.key(pg.K_RETURN, delay=.01)
        self.assertIsNone(self.ui.drawer)
        self.assertEqual(g.mode, "flow")
        self.frame(12)
        self.frame()
        self.assertEqual((g.stage, g.hints), (1, 0))
        self.click(ui.TASKS.center)
        self.assertNotEqual(self.current(), first)
        self.key(pg.K_2)
        self.assertIsNone(self.ui.drawer)
        self.assertTrue(g.can_record)
        self.click(ui.TASKS.center)
        self.key(pg.K_KP_ENTER, delay=.01)
        self.assertEqual(g.mode, "flow")
        self.frame(12)
        self.assertEqual((g.stage, g.hints), (2, 0))

    def test_no_inferred_choice_during_opening_a_loose_wire_or_a_paid_hint(self):
        self.ready_row()
        g, w = self.g, self.ui
        self.click(ui.TASKS.center, delay=.015)
        self.key(pg.K_RETURN)
        self.assertEqual((w.drawer, w.menu_keys.focus), ("tasks", self.current()))
        self.key(pg.K_ESCAPE)
        self.use(board.point(g.pins["P1"]))
        pending = g.start, g.snapshot(), len(g.past)
        self.assertTrue(g.start)
        self.click(ui.TASKS.center)
        self.key(pg.K_RETURN)
        self.assertEqual((g.start, g.snapshot(), len(g.past)), pending)
        self.assertEqual((w.drawer, g.stage), ("tasks", 0))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.begin(20)
        self.click(ui.EXTRA.center)
        self.key(pg.K_RETURN)
        self.assertEqual((w.drawer, w.menu_keys.focus), ("tasks", self.current()))
        self.assertFalse(g.hints or g.hint_visit)

    def test_pointer_plays_only_on_current_row_without_moving_the_click_target(self):
        self.begin(8, True)
        g, w = self.g, self.ui
        before = g.snapshot(), len(g.past)
        for layout in (ui.TASKS, ui.GUIDE):
            self.click(layout.center)
            current = self.current()
            pos = w.project(current.center)
            box = current.copy()
            box.center = pos
            for steady in (False, True):
                self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                self.move((1, 1))
                self.frame(.41)
                self.move(pos)
                cuts = set()
                for _ in range(10):
                    self.frame(.02)
                    self.assertEqual(w.locate(pos), current.center)
                    self.assertEqual(self.current(), current)
                    cuts.add(pg.image.tobytes(g.c.screen.subsurface(box), "RGB"))
                if steady:
                    self.assertEqual(len(cuts), 1)
                else:
                    self.assertGreaterEqual(len(cuts), 5)
            self.assertEqual((g.snapshot(), len(g.past)), before)
            if w.drawer:
                self.key(pg.K_ESCAPE)

    def test_guide_check_appears_after_wiring_and_the_next_task_becomes_live(self):
        self.begin(8, True)
        g = self.g
        self.key(pg.K_F2)
        end = g.pins["PWR"]
        wire = next(w for w in g.wires if end in w)
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            g.remove(wire)
            self.frame()
            goal = self.current()
            self.assertEqual(goal.x, 29)
            for pin in wire:
                self.use(board.point(pin), delay=.01)
            self.assertEqual(self.current().x, 525)
            images = set()
            for _ in range(12):
                images.add(pg.image.tobytes(g.c.screen.subsurface((34, 114, 17, 17)), "RGB"))
                self.frame(.022)
            if steady:
                self.assertEqual(len(images), 1)
            else:
                self.assertGreaterEqual(len(images), 4)

    def test_late_goals_keep_meter_units_and_price_inside_the_sheet(self):
        real = board_text.show
        for num in (20, 24, 50):
            self.begin(num)
            self.click(ui.TASKS.center)
            with patch.object(board_text, "show", wraps=real) as paint:
                self.frame()
            self.assertTrue(self.app.canvas.small_window)
            items = [call for call in paint.call_args_list if str(call.args[2]).startswith("Goal ·")
                     or "costs one star" in call.args[2]]
            self.assertEqual(len(items), 2)
            for item in items:
                _, area, text, *opts = item.args
                area = pg.Rect(area)
                maximum = item.kwargs.get("maximum") or opts[-1]
                size, lines, _, height = board_text.layout(text, *area.size, maximum, item.kwargs["rows"])
                self.assertGreaterEqual(size, 15)
                self.assertTrue(all(font(size).size(line)[0] <= area.w for line in lines))
                self.assertLessEqual(height * len(lines) + 2 * (len(lines) - 1), area.h)
                if num == 24 and text.startswith("Goal"):
                    self.assertEqual(sum(line.count("10 kΩ") for line in lines), 2)
                    self.assertTrue(any("330 Ω" in line for line in lines))
            self.assertEqual(self.g.hints, 0)
            self.key(pg.K_ESCAPE)
