"""Small-screen practice faces, matching circuit contacts and keyboard activation."""

from unittest.mock import patch

from battery_quest.common.console import GOLD, MINT
from battery_quest.island import capture_display, capture_hint, capture_pair
from battery_quest.island import lamp_hint, practice_choice, probe_hint, short_hint
from battery_quest.island.island_pulse import CLOCK_RISE
from tests.island.test_board_workspace import BoardWindowFixture, pg


class PracticeChoices(BoardWindowFixture):
    def test_shortcuts_and_long_captions_fit_even_during_a_press(self):
        c = self.g.c
        examples = (
            (short_hint.CONTROLS[0], 1, "", None),
            (lamp_hint.SERIES_BUTTONS[1], 2, "Resistor first", None),
            (probe_hint.CONTROLS[0], 1, "+5 V rail", "rail-5"),
            (probe_hint.CONTROLS[2], 3, "Free strip", "free-strip"),
            (capture_hint.TICK, "T", "Tick", "clock-edge"),
            (capture_display.REVIEW, "R", "Earlier", None),
            (capture_pair.BUTTONS[3], 4, "Open", None),
            (capture_pair.BUTTONS[4], 5, "0", None),
        )
        for rect, key, label, picture in examples:
            with self.subTest(label=label, key=key):
                c.screen.fill("#ef00ef")
                c.targets.clear()
                c.reduced_motion = False
                c.press(rect.center)
                with patch.object(practice_choice, "caption", wraps=practice_choice.caption) as paint:
                    practice_choice.draw_choice(c, rect, key, label, GOLD, picture=picture)
                text, ink, width = paint.call_args.args
                word = practice_choice.caption(text, ink, width)
                self.assertGreaterEqual(word.get_bounding_rect().h, 21)
                self.assertLessEqual(word.get_width(), width)
                self.assertEqual(c.targets, [(rect, None)])
                for point in (rect.midright, rect.midbottom, (rect.left - 1, rect.centery),
                              (rect.centerx, rect.top - 1)):
                    self.assertEqual(c.screen.get_at(point), pg.Color("#ef00ef"))

    def test_hover_links_the_button_and_the_actual_practice_hole_both_ways(self):
        c = self.g.c
        face, pad = capture_hint.CHOICES[2], capture_hint.SOCKETS[2]

        def paint(point):
            c.pointer_override = point
            c.targets.clear()
            practice.draw(c, 1, 0)
            return tuple(pg.image.tobytes(c.screen.subsurface(r), "RGB") for r in (face, pad))

        for steady in (False, True):
            c.reduced_motion = steady
            practice = capture_hint.CapturePractice("D0", "Q0", 0, None)
            normal = paint((-1, -1))
            self.assertNotEqual(paint(pad.center)[0], normal[0])
            self.assertNotEqual(paint(face.center)[1], normal[1])
            self.assertEqual((practice.data, practice.saved, len(practice.history)), (None, 0, 1))
            self.assertTrue(practice.event(c, 1, pg.event.Event(pg.MOUSEBUTTONDOWN, pos=pad.center, button=1)))
            self.assertEqual((practice.data, practice.saved), (1, 0))

    def test_paired_shortcuts_set_the_value_on_their_own_row(self):
        c = self.g.c
        c.reduced_motion = False
        for index, button in enumerate(capture_pair.BUTTONS):
            with self.subTest(index=index):
                self.assertEqual(button.collidelistall(capture_pair.BUTTONS), [index])
                self.assertGreaterEqual(button.w, 88)
                self.assertFalse(button.colliderect(capture_hint.TICK))
                for event in (
                    pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(button.right - 3, button.centery), button=1),
                    pg.event.Event(pg.KEYDOWN, key=practice_choice.KEYS[index][1]),
                ):
                    peer = capture_hint.PracticeBit("D0", "Q0", None, 1)
                    practice = capture_hint.CapturePractice("D1", "Q1", 0, peer)
                    self.assertTrue(practice.event(c, 1, event))
                    row, option = divmod(index, 3)
                    self.assertEqual(practice.cells[row].data, (None, 0, 1)[option])
                    self.assertIsNone(practice.cells[1 - row].data)
                    self.assertEqual([cell.saved for cell in practice.cells], [0, 1])
                    self.assertEqual(c.press_point, button.center)

    def test_memory_controls_have_room_at_half_size(self):
        for buttons in (capture_hint.CHOICES + capture_hint.SOCKETS, capture_pair.BUTTONS):
            controls = buttons + (capture_hint.TICK, capture_display.REVIEW)
            for rect in controls:
                with self.subTest(control=rect):
                    self.assertGreaterEqual(min(rect.size) // 2, 32)
                    self.assertEqual(rect.inflate(8, 8).collidelistall(controls), [controls.index(rect)])

    def test_last_six_moves_keep_paused_and_real_edges_separate_at_half_size(self):
        c = self.g.c
        c.reduced_motion = True
        # Each sequence scrolls Start away. The two-bit copy waits for D0 as well.
        for paired, moves in ((False, "t3t1t2t"), (True, "t3t6t4t5t")):
            peer = capture_hint.PracticeBit("D0", "Q0", None, 1) if paired else None
            practice = capture_hint.CapturePractice("D1", "Q1", 0, peer)
            for key in moves:
                event = pg.event.Event(pg.KEYDOWN, key=pg.key.key_code(key))
                self.assertTrue(practice.event(c, 1, event))
            practice.draw(c, 1, 0)
            small = pg.transform.scale(c.screen, (640, 392))
            self.assertEqual(len(practice.history), 6)
            self.assertIsNotNone(practice.previous)
            for i, step in enumerate(practice.history):
                with self.subTest(paired=paired, column=i, step=step):
                    # A real edge has a green upstroke in its clock row, even with motion off.
                    clock = small.subsurface((116 + 83 * i, 229, 83, 19))
                    rise = pg.mask.from_threshold(clock, pg.Color(CLOCK_RISE), (1, 1, 1, 255))
                    self.assertEqual(rise.count() > 0, step.action == "Tick")

    def test_steady_keeps_the_link_without_a_press_bounce(self):
        c = self.g.c
        c.reduced_motion = True
        face, pad = probe_hint.CONTROLS[1], probe_hint.CONTACTS[1]
        c.pointer_override = pad.center

        def paint(age):
            c.screen.fill("#102030")
            c.press_point, c.press_age = face.center, age
            practice_choice.draw_choice(c, face, 2, "0 V rail", MINT, contact=pad, picture="rail-0")
            return pg.image.tobytes(c.screen, "RGB")

        self.assertEqual(paint(.02), paint(.3))
        self.assertNotEqual(c.screen.get_at((pad.left + 4, pad.top + 4)), pg.Color("#102030"))
