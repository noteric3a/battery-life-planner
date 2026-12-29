"""Operate the picture picker and check the practice and board underneath."""

from unittest.mock import patch

from battery_quest.island import memory_sheet, part_picker as picker
from battery_quest.island.island_sheet import practice_setup
from battery_quest.island.fixture_names import fixture_name
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_levels import with_gates
from battery_quest.island.island_route import STORY
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class PicturePickerPlay(BoardWindowFixture):
    def state(self):
        g = self.g
        return (g.snapshot(), g.bits.copy(), g.start, g.past[:], g.future[:], g.hints,
                g.view.crop.copy(), g.drafts.path.read_bytes())

    def test_cancel_and_both_ways_to_reselect_keep_the_resistor_experiment(self):
        self.begin(8, wired=True)
        g = self.g
        self.use(board.point(g.pins["+"]))
        self.assertIsNotNone(g.start)
        before = self.state()
        part = next(m for m in g.level.modules if m.ohms)
        g.datasheet(part)
        self.frame()
        for key in (pg.K_1, pg.K_r, pg.K_SPACE):
            self.key(key)
        self.assertEqual((g.pin_setting, g.pin_enabled), (3, False))
        started = g.pin_started
        self.click(picker.OPEN.center)
        self.key(pg.K_UP)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "sheet")
        self.key(pg.K_F3)
        self.key(pg.K_RETURN)
        self.assertEqual(g.mode, "sheet")
        index = g.level.modules.index(part)
        self.click((150, 180 + 32 * (index + 1) + 16))
        self.assertIs(g.sheet_module, part)
        self.assertEqual((g.pin_setting, g.pin_enabled, g.pin_started), (3, False, started))
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, self.state()), ("play", before))

    def test_queued_keys_and_clicks_wait_for_the_visible_card_and_its_sheet(self):
        self.begin(8)
        g = self.g
        g.datasheet(g.level.modules[0])
        self.frame()
        for options in ({"repeat": True}, {"mod": pg.KMOD_CTRL}):
            self.key(pg.K_F3, **options)
            self.assertEqual(g.mode, "sheet")
        raw = self.player.meter_key
        raw(pg.K_F3)
        raw(pg.K_ESCAPE)
        self.frame()
        self.assertEqual(g.mode, "part_picker")
        raw(pg.K_RIGHT)
        raw(pg.K_RETURN)
        self.press(picker.ACCEPT.center)
        self.release(picker.ACCEPT.center)
        self.assertEqual(g.mode, "part_picker")
        self.frame()
        self.assertEqual(g.part_picker.focus, 2)
        self.key(pg.K_LEFT)
        self.key(pg.K_DOWN)
        raw(pg.K_KP_ENTER)
        raw(pg.K_g)
        self.frame()
        self.assertEqual((g.mode, g.sheet_module.op), ("sheet", "AND"))
        self.key(pg.K_g)
        self.assertEqual(g.mode, "gate_lab")

    def test_settings_must_uncover_the_chosen_part_before_enter_can_select_it(self):
        self.begin(43)
        g = self.g
        chip = next(m for m in g.level.modules if m.pins[0] == "D0")
        g.datasheet(chip)
        self.frame()
        self.key(pg.K_t)
        steps = list(g.pin_steps)
        self.key(pg.K_F3)
        self.key(pg.K_RIGHT)
        index = g.part_picker.focus
        self.key(pg.K_F10)
        self.assertTrue(self.app.settings_open)
        self.player.meter_key(pg.K_ESCAPE)
        self.player.meter_key(pg.K_KP_ENTER)
        self.assertFalse(self.app.settings_open)
        self.assertEqual(g.mode, "part_picker")
        self.assertIs(g.sheet_module, chip)
        self.assertEqual(list(g.pin_steps), steps)
        self.frame()
        self.key(pg.K_KP_ENTER)
        self.assertEqual(g.mode, "sheet")
        self.assertIs(g.sheet_module, g.level.modules[index])

    def test_same_card_keeps_tick_history_and_another_chip_reads_its_own_bit(self):
        self.begin(43)
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        before = self.state()
        chips = [m for m in g.level.modules if m.label == "D flip-flop"]
        g.datasheet(chips[0])
        self.frame()
        self.key(pg.K_1)
        self.key(pg.K_t)
        steps = list(g.pin_steps)
        self.assertEqual(len(steps), 3)
        for chip in chips:
            self.key(pg.K_F3)
            index = g.level.modules.index(chip)
            card = dict(g.part_picker.cards())[index]
            self.click(card.center, delay=.035)
            self.click(card.center)
            self.assertEqual(g.mode, "sheet")
            self.assertIs(g.sheet_module, chip)
            if chip is chips[0]:
                self.assertEqual(list(g.pin_steps), steps)
            else:
                self.assertEqual(len(g.pin_steps), 1)
                self.assertEqual(g.pin_stored, g.bits[chip.pins[1]])
        self.assertEqual(self.state(), before)

    def test_spare_chips_keep_absolute_pin_names_across_pages(self):
        self.begin(50)
        g = self.g
        g.level = with_gates(g.level, ("NAND",) * 14)
        g.datasheet(g.level.modules[0])
        self.frame()
        self.key(pg.K_F3)
        p = g.part_picker
        for page in range(3):
            self.assertEqual(p.page, page)
            cards = dict(p.cards())
            self.assertEqual(list(cards), list(range(12 * page, min(12 * page + 12, 25))))
            if page != 2:
                self.click(picker.NEXT.center)
        self.key(pg.K_PAGEUP)
        self.key(pg.K_PAGEDOWN)
        self.click(cards[24].center)
        self.assertIs(g.sheet_module, g.level.modules[24])
        self.assertIn("G14", picker.labels(g.sheet_module)[0])
        self.key(pg.K_UP)
        self.assertEqual(g.sheet_module.pins[-1], "G13")
        self.click((145, 180 + 22 + 11))
        self.assertEqual(g.sheet_module.pins[-1], "G2")

    def test_selector_lesson_stays_simple_and_board_keeps_all_parts(self):
        self.begin(14)
        g = self.g
        g.teach()
        self.frame()
        self.key(pg.K_d)
        self.key(pg.K_F3)
        self.assertEqual((g.mode, g.sheet_return), ("sheet", "lesson"))
        self.assertNotIn(picker.OPEN, [rect for rect, _ in g.c.targets])
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_F2)
        self.click((844, 36))
        self.key(pg.K_F3)
        self.assertEqual((g.mode, g.sheet_return), ("part_picker", "play"))

    def test_dense_tools_entry_opens_one_part_and_keeps_its_practice_through_targets(self):
        self.begin(50, wired=True)
        g = self.g
        before = self.state()
        self.key(pg.K_F5)
        for _ in range(3):
            self.key(pg.K_TAB)
        self.key(pg.K_RETURN)
        self.assertEqual(g.mode, "part_picker")
        self.assertTrue(g.part_picker.from_board)

        self.key(pg.K_RIGHT)
        self.key(pg.K_RETURN)
        self.assertEqual((g.mode, g.part_reference, g.sheet_module.pins), ("sheet", "part", ("D0", "Q0")))
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.key(pg.K_1)
        self.assertNotEqual(g.pin_setting, g.pin_stored)
        sample = (g.pin_setting, g.pin_stored, tuple(g.pin_steps))
        self.key(pg.K_z)
        self.assertEqual(g.mode, "sheet")
        self.key(pg.K_d)
        self.assertEqual(g.part_reference, "full")
        self.key(pg.K_z)
        self.assertEqual(g.mode, "memory_rows")
        self.key(pg.K_ESCAPE)
        self.key(pg.K_d)
        self.assertEqual(g.part_reference, "part")
        self.assertEqual((g.pin_setting, g.pin_stored, tuple(g.pin_steps)), sample)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, self.state()), ("play", before))

    def test_dense_picker_has_direct_full_reference_and_back_routes(self):
        self.begin(50)
        g = self.g
        for key in (pg.K_ESCAPE, pg.K_d):
            self.key(pg.K_F2)
            self.use(pg.Rect(776, 16, 147, 40).center)
            self.assertEqual(g.mode, "part_picker")
            self.key(key)
            if key == pg.K_d:
                self.assertEqual((g.mode, g.part_reference), ("sheet", "full"))
                self.key(pg.K_ESCAPE)
            self.assertEqual(g.mode, "play")
            self.key(pg.K_F2)

    def test_mounted_d1_part_pane_keeps_part_and_sample_through_all_references(self):
        self.begin(STORY[40], wired=True)
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = False
        before = self.state()
        chip = next(part for part in g.level.modules if part.pins == ("D1", "Q1"))
        gate = next(part for part in g.level.modules if part.op == "XOR")
        buttons = next(part for part in g.level.modules if part.is_button)

        def select(part):
            card = dict(g.part_picker.cards())[g.level.modules.index(part)]
            self.click(card.center)

        def sample():
            return g.pin_setting, g.pin_stored, tuple(g.pin_steps)

        def press_on(key, rect):
            with patch.object(g.c, "press", wraps=g.c.press) as press:
                self.key(key)
            press.assert_any_call(rect.center)

        g.datasheet(chip)
        self.frame()
        self.assertIsNone(g.part_reference)
        self.assertNotIn(memory_sheet.PART_BOARD_PREVIEW, [rect for rect, _ in g.c.targets])
        self.key(pg.K_ESCAPE)
        g.board_datasheet()
        self.frame()
        select(chip)
        self.assertIs(g.sheet_module, chip)
        self.assertTrue(memory_sheet.part_focus_available(g))
        self.assertFalse(g.part_board_preview)
        self.assertIn(memory_sheet.PART_FLIP, [rect for rect, _ in g.c.targets])
        self.assertNotIn(g.copy_memory, [action for _, action in g.c.targets])

        press_on(pg.K_t, memory_sheet.PART_TICK)
        press_on(pg.K_1, memory_sheet.PART_FLIP)
        self.assertIn((memory_sheet.PART_COPY, g.copy_memory), g.c.targets)
        held = sample()
        for options in ({"repeat": True}, {"mod": pg.KMOD_CTRL}):
            self.key(pg.K_p, **options)
            self.assertFalse(g.part_board_preview)
        for key in (pg.K_p, pg.K_p, pg.K_b):
            self.player.meter_key(key)
        self.assertTrue(g.part_board_preview)
        self.assertEqual(sample(), held)
        self.frame()
        self.assertIn((memory_sheet.PART_PREVIEW_COPY, g.copy_memory), g.c.targets)
        _, tick, flip = memory_sheet.controls(memory_sheet.PART_PREVIEW_TOP)
        press_on(pg.K_t, tick)
        press_on(pg.K_1, flip)
        held = sample()
        self.key(pg.K_F3)
        self.assertEqual(g.mode, "part_picker")
        self.key(pg.K_ESCAPE)
        self.assertTrue(g.part_board_preview)
        self.key(pg.K_F3)
        select(chip)
        self.assertEqual(sample(), held)
        self.key(pg.K_c)
        self.assertEqual(g.mode, "clock_lab")
        self.key(pg.K_ESCAPE)
        self.key(pg.K_d)
        self.assertEqual(g.part_reference, "full")
        self.key(pg.K_z)
        self.assertEqual(g.mode, "memory_rows")
        self.key(pg.K_ESCAPE)
        self.key(pg.K_d)
        self.assertTrue(g.part_board_preview)
        self.assertIs(g.sheet_module, chip)
        self.assertEqual(sample(), held)

        self.key(pg.K_p)
        self.assertIn((memory_sheet.PART_COPY, g.copy_memory), g.c.targets)
        self.key(pg.K_b)
        self.assertEqual((g.pin_setting, g.pin_stored), (practice_setup(g, chip)[0], g.bits["Q1"]))
        self.assertEqual(len(g.pin_steps), 1)
        self.assertNotIn(g.copy_memory, [action for _, action in g.c.targets])
        self.key(pg.K_F3)
        select(gate)
        self.assertFalse(memory_sheet.part_focus_available(g))
        self.key(pg.K_p)
        self.assertFalse(g.part_board_preview)
        self.key(pg.K_F3)
        select(buttons)
        power = g.pin_enabled
        self.key(pg.K_p)
        self.assertEqual(g.pin_enabled, not power)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, self.state()), ("play", before))

    def test_every_logic_level_has_distinct_labels_and_separate_card_targets(self):
        for level in ALL_LEVELS:
            if not level.table:
                continue
            labels = [picker.labels(m) for m in level.modules]
            self.assertEqual(len(set(labels)), len(labels), level.title)
            for m, (title, detail) in zip(level.modules, labels):
                if m.led:
                    self.assertEqual(title, fixture_name(m) or m.label)
                    self.assertIn(f"+ {m.pins[0]}", detail)
                    self.assertIn(f"− {m.pins[1]}", detail)
            self.g.level, self.g.sheet_module = level, level.modules[0]
            cards = dict(picker.PartPicker(self.g).cards())
            self.assertEqual(len(cards), len(level.modules))
            for i, rect in cards.items():
                self.assertGreaterEqual(rect.h, 80)
                self.assertEqual(rect.collidedictall(cards, True), [(i, rect)])
