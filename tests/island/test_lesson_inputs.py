"""Practice controls must work between draws and keep the mounted circuit intact."""

from unittest.mock import patch

from battery_quest.island import island_story
from battery_quest.island import island_elephant as elephant
from battery_quest.island.island_guide import LESSON_NEXT, LESSON_RETRY
from battery_quest.island.island_signals import NOT_POWER, SIGNAL_BUTTON, SIGNAL_LATCH, SIGNAL_LEAD, gate_row_rect
from battery_quest.island.island_table import PRACTICE_ROWS
from tests.island.test_board_workspace import BoardWindowFixture, pg


class LessonInputs(BoardWindowFixture):
    def lesson(self, number):
        self.g.begin(number)
        self.g.teach()
        self.frame()
        return self.g.example

    def pixels(self, box):
        return pg.image.tobytes(self.g.c.screen.subsurface(box), "RGB")

    def burst(self, *keys):
        for key in keys:
            self.player.meter_key(key)

    def test_held_space_navigates_only_one_line_and_a_second_tap_cannot_flip_a(self):
        g = self.g
        g.begin(7)
        g.tell(g.teach)
        self.frame()
        self.assertLess(g.story.visible_characters, len(g.story.lines[0]))
        self.key(pg.K_SPACE)
        self.assertEqual((g.story.page, g.story.visible_characters), (0, len(g.story.lines[0])))
        self.key(pg.K_SPACE, repeat=True, delay=.01)
        self.assertEqual(g.story.page, 0)
        self.key(pg.K_SPACE)
        for k in (pg.K_SPACE, pg.K_RIGHT, pg.K_KP_ENTER):
            self.key(k, repeat=True, delay=.01)
        self.assertEqual((g.mode, g.story.page), ("story", 1))
        self.key(pg.K_BACKSPACE)
        self.assertEqual(g.story.page, 0)
        self.key(pg.K_KP_ENTER)
        for _ in range(2):
            self.click((650, 431), delay=.03)
        self.assertEqual((g.mode, g.example.bits["A"]), ("lesson", 0))
        self.click(NOT_POWER.center, delay=.01)
        self.assertTrue(g.example.powered)

    def test_story_types_in_place_and_finishes_the_same_line_on_click(self):
        g = self.g
        g.begin(0)
        g.tell()
        story = g.story
        story.step(2)

        def painted_text():
            with patch.object(g.c, "text", wraps=g.c.text) as paint:
                g.draw()
            return [(text, y) for text, x, y, *_ in (call.args for call in paint.call_args_list)
                    if x == story.text_area.x and story.text_area.top <= y < story.text_area.bottom]

        self.frame(.24)
        first = painted_text()
        self.frame(.89)
        middle = painted_text()
        self.assertEqual(len(first), 1)
        self.assertEqual(len(middle), 2)
        self.assertTrue(middle[0][0].startswith(first[0][0]))
        self.assertEqual(middle[0][1], first[0][1])
        self.click(story.bubble.center, delay=.02)
        complete = painted_text()
        self.assertEqual(" ".join(text for text, _ in complete), story.lines[2])
        self.assertEqual(complete[0], middle[0])
        self.assertTrue(complete[1][0].startswith(middle[1][0]))
        self.assertEqual((g.mode, story.page), ("story", 2))
        self.key(pg.K_BACKSPACE)
        self.assertEqual((story.page, story.visible_characters), (1, len(story.lines[1])))
        g.c.reduced_motion = True
        self.key(pg.K_RETURN, delay=.01)
        self.assertEqual(painted_text(), complete)

    def test_story_reread_reopens_a_completed_line_in_full(self):
        g = self.g
        g.begin(0)
        original = g.snapshot(), len(g.past), g.hints
        g.tell()
        story = g.story
        self.frame(.25)
        self.key(pg.K_SPACE, delay=.02)
        self.assertEqual((story.page, story.visible_characters), (0, len(story.lines[0])))
        self.click((story.bubble.left + 568, 542), delay=.14)
        self.assertEqual(story.page, 1)
        self.assertLess(story.visible_characters, len(story.lines[1]))

        self.click((story.bubble.left + 73, 542), delay=.02)
        self.key(pg.K_RIGHT, delay=.14)
        self.assertEqual(story.page, 1)
        self.assertLess(story.visible_characters, len(story.lines[1]))
        self.click(story.bubble.center, delay=.30)
        self.assertEqual(story.visible_characters, len(story.lines[1]))
        full = self.pixels(story.text_area)

        self.key(pg.K_BACKSPACE, delay=.02)
        self.click((story.bubble.left + 568, 542), delay=.14)
        self.assertEqual((story.page, story.visible_characters), (1, len(story.lines[1])))
        self.assertEqual(self.pixels(story.text_area), full)
        self.key(pg.K_RETURN, delay=.14)
        self.assertEqual(story.page, 2)
        self.assertLess(story.visible_characters, len(story.lines[2]))
        self.assertEqual((g.snapshot(), len(g.past), g.hints), original)

    def test_story_text_grows_in_a_small_window_without_advancing_the_line(self):
        g = self.g
        g.begin(0)
        g.tell()
        story = g.story
        story.step(2)
        self.frame(.28)
        original = story.page, story.visible_characters
        self.assertLess(original[1], len(story.lines[2]))
        for window, size in (((640, 392), 30), ((1280, 784), 24)):
            with self.subTest(window=window), patch.object(pg.display, "get_window_size", return_value=window):
                with patch.object(island_story, "wrap", wraps=island_story.wrap) as paint:
                    self.frame(0)
                self.assertEqual((story.page, story.visible_characters), original)
                self.assertEqual(paint.call_args.args[:4], (g.c, story.lines[2], story.text_area, size))
                self.assertEqual(paint.call_args.kwargs["characters"], original[1])
        with patch.object(pg.display, "get_window_size", return_value=(640, 392)):
            self.click(story.bubble.center, delay=.02)
            self.assertEqual((story.page, story.visible_characters), (2, len(story.lines[2])))
            self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "play")

    def test_story_speaker_pauses_at_punctuation_and_when_players_finish_or_reread(self):
        g = self.g
        g.begin(0)
        g.tell()
        story = g.story
        with patch.object(island_story, "walker", wraps=island_story.walker) as draw:
            self.frame(.105)  # The comma in "Ahoy, crew!" is already visible.
            self.assertEqual(draw.call_args.kwargs, {"mood": "warm", "voice": 0})
            self.frame(.31)
            self.assertIn(draw.call_args.kwargs["voice"], (1, 2))
            self.click(story.bubble.center, delay=.025)
            self.assertEqual(story.page, 0)
            self.assertEqual(draw.call_args.kwargs["voice"], 0)
            self.key(pg.K_SPACE, delay=.3)
            self.assertEqual(story.page, 1)
            self.assertEqual(draw.call_args.kwargs["mood"], "alert")
            self.key(pg.K_LEFT)
            self.assertEqual((story.page, story.visible_characters), (0, len(story.lines[0])))
            self.assertEqual(draw.call_args.kwargs, {"mood": "warm", "voice": 0})

    def test_story_speaking_changes_pixels_and_reduced_motion_retains_the_expression(self):
        poses = [island_story.shark_pose(1, 0, False, True, True, mood="alert", voice=voice)
                 for voice in (0, 1, 2)]
        self.assertEqual(len({pg.image.tobytes(pose, "RGBA") for pose in poses}), 3)
        self.assertTrue(all(pose.get_bounding_rect() == poses[0].get_bounding_rect() for pose in poses))
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = True
        for stop in (0, 7, 15, 46):
            with self.subTest(stop=stop):
                self.g.begin(stop)
                self.g.tell()
                self.frame(.55)
                before = self.pixels(self.g.c.screen.get_rect())
                self.frame(1.37)
                self.assertEqual(before, self.pixels(self.g.c.screen.get_rect()))
                self.assertEqual(self.g.story.voice(self.g.story.visible_characters), 0)

    def test_previous_line_reverses_the_guide_at_the_current_step(self):
        g = self.g
        g.begin(7)
        g.tell(g.teach)
        with patch.object(elephant, "entrance", wraps=elephant.entrance) as draw:
            def position():
                return draw.call_args.args[1]

            self.frame(2)
            initial = position()
            self.key(pg.K_RIGHT, delay=.02)
            self.frame(.065)
            middle = position()
            self.assertLess(middle, initial)
            self.key(pg.K_LEFT, delay=.005)
            self.assertLessEqual(abs(position() - middle), 2)
            self.frame(.4)
            self.assertEqual(position(), initial)
            g.c.reduced_motion = True
            self.key(pg.K_RIGHT, delay=.01)
            self.assertEqual(position(), initial - 33)
            self.key(pg.K_LEFT, delay=.01)
            self.assertEqual(position(), initial)

    def test_first_signal_distinguishes_zero_and_open_with_either_held_value(self):
        demo = self.lesson(26)
        before = self.g.snapshot()
        self.assertEqual(demo.result["L"], 0)
        self.key(pg.K_1)
        self.assertIn("5 V", demo.coach(""))
        self.key(pg.K_j)
        self.assertIsNone(demo.result["L"])
        self.key(pg.K_KP1)
        self.assertIsNone(demo.result["L"])
        self.click(SIGNAL_LEAD.center)
        self.assertEqual(demo.result["L"], 0)
        self.burst(pg.K_RETURN, pg.K_1)
        self.assertIn("0 V", demo.coach(""))
        self.burst(pg.K_RETURN, pg.K_1, pg.K_j)
        self.assertEqual(demo.result["L"], 1)
        self.assertEqual((self.g.snapshot(), self.g.bits), (before, {"A": 0}))

    def test_first_signal_offers_a_mouse_only_hold_after_a_plain_face_click(self):
        demo = self.lesson(26)
        self.click(SIGNAL_BUTTON.center)
        self.assertTrue(demo.signal_tip)
        self.assertIn("Hold A", demo.coach(""))
        self.assertFalse(demo.bits["A"])
        self.click(SIGNAL_LATCH.center)
        self.assertFalse(demo.signal_tip)
        self.assertEqual(demo.result["L"], 1)
        self.click(SIGNAL_BUTTON.center)
        self.assertIn("Release A", demo.coach(""))
        self.click(SIGNAL_LATCH.center)
        self.assertEqual(demo.result["L"], 0)
        self.assertFalse(demo.signal_tip)

    def test_clip_lifts_and_reverses_without_waiting_or_filling_the_gap(self):
        for steady in (False, True):
            self.g.c.reduced_motion = steady
            demo = self.lesson(26)
            box = (725, 372, 32, 32)
            empty = self.pixels(box)
            self.key(pg.K_j, delay=.01)
            images = [self.pixels(box)]
            for dt in (.032, .04, .08, .16):
                self.frame(dt)
                images.append(self.pixels(box))
            self.assertEqual(len(set(images)) == 1, steady)
            self.assertNotIn(empty, images)
            self.key(pg.K_j, delay=.01)
            self.assertEqual(demo.result["L"], 0)
            self.frame(.045)
            self.key(pg.K_j, delay=.01)
            self.assertIsNone(demo.result["L"])
            self.frame(.4)
            self.assertEqual(self.pixels(box), images[-1])
            self.key(pg.K_j)
            self.frame(.31)
            self.assertEqual(self.pixels(box), empty)

    def test_hold_and_retry_glints_end_at_a_steady_outline_around_the_action(self):
        for steady in (False, True):
            self.g.c.reduced_motion = steady
            for n, box in ((26, SIGNAL_LATCH), (49, LESSON_RETRY)):
                self.lesson(n)
                strip = pg.Rect(box.left, box.top - 4, box.width, 4)
                before = self.pixels(strip)
                if n == 26:
                    self.click(SIGNAL_BUTTON.center, delay=.01)
                else:
                    self.key(pg.K_t)
                    self.key(pg.K_t, delay=.01)
                samples = [self.pixels(strip)]
                for dt in (.09, .12, .18, .33, .55):
                    self.frame(dt)
                    samples.append(self.pixels(strip))
                self.assertNotEqual(before, samples[-1])
                self.assertEqual(samples[-1], samples[-2])
                self.assertEqual(len(set(samples)) == 1, steady)

    def test_truth_rows_wrap_and_pressed_rows_match_their_actual_inputs(self):
        demo = self.lesson(8)
        self.key(pg.K_UP, delay=.01)
        self.assertEqual(demo.result["L"], 1)
        self.assertEqual(self.g.c.press_point, PRACTICE_ROWS[3].center)
        self.key(pg.K_DOWN)
        self.assertFalse(any(demo.bits.values()))
        self.burst(pg.K_RETURN, pg.K_LEFT)
        self.assertEqual(demo.result["L"], 1)
        self.assertEqual(self.g.c.press_point, gate_row_rect(4, 3).center)
        self.burst(pg.K_RIGHT, pg.K_RIGHT)
        self.assertEqual(demo.bits, {"A": 0, "B": 1})
        self.burst(pg.K_BACKSPACE, pg.K_KP1)
        self.assertEqual(demo.bits, {"A": 1, "B": 0})
        self.assertTrue(demo.table_practice)

    def test_disabled_not_has_no_rows_and_enabling_it_does_not_touch_the_board(self):
        demo = self.lesson(7)
        self.key(pg.K_RIGHT)
        self.assertFalse(demo.bits["A"])
        self.burst(pg.K_e, pg.K_RIGHT)
        self.assertEqual((demo.powered, demo.bits["A"], demo.result["L"]), (True, 1, 0))
        self.assertEqual(self.g.c.press_point, gate_row_rect(2, 1).center)
        self.key(pg.K_LEFT)
        self.assertEqual(demo.result["L"], 1)
        self.assertEqual(self.g.bits, {"A": 0})

    def test_counting_accepts_keys_only_on_the_unfinished_answer(self):
        demo = self.lesson(13)
        self.burst(pg.K_LEFT, pg.K_RIGHT)
        self.assertEqual(demo.counting.answer, 0)
        self.burst(*(pg.K_RETURN,) * 4, pg.K_LEFT, pg.K_KP_ENTER, pg.K_RIGHT)
        self.assertTrue(demo.counting.solved)
        self.burst(pg.K_RETURN, pg.K_2)
        self.assertFalse(demo.counting_active)
        self.assertEqual(demo.bits["B"], 1)
        self.burst(pg.K_BACKSPACE, pg.K_RIGHT)
        self.assertTrue(demo.counting_active and demo.counting.solved)

    def test_the_pair_stays_put_while_the_single_crate_lands(self):
        for steady in (False, True):
            self.g.c.reduced_motion = steady
            self.lesson(13)
            self.key(pg.K_RETURN)
            self.key(pg.K_RETURN)
            self.frame(1)
            left, right = (654, 366, 92, 59), (907, 366, 92, 59)
            pair = self.pixels(left)
            self.key(pg.K_RETURN, delay=.02)
            scenes = set()
            for dt in (.01, .14, .13, .15, .18, .24):
                self.frame(dt)
                self.assertEqual(pair, self.pixels(left))
                scenes.add(self.pixels(right))
            self.assertEqual(len(scenes) == 1, steady)

    def test_a_burst_can_power_the_nano_and_toggle_only_after_it_has_power(self):
        demo = self.lesson(15)
        self.burst(pg.K_1)
        self.assertEqual(demo.bits["A"], 0)
        self.burst(pg.K_RETURN, pg.K_KP1)
        self.assertEqual(demo.result["L"], 1)
        self.burst(pg.K_RETURN, pg.K_BACKSPACE)
        self.assertFalse(demo.powered)
        self.assertIsNone(demo.result["L"])
        self.burst(pg.K_1, pg.K_KP_ENTER)
        self.assertEqual(demo.result["L"], 0)

    def test_paused_practice_and_datasheet_resume_the_exact_step(self):
        demo = self.lesson(44)
        self.burst(pg.K_KP1, pg.K_t)
        self.assertTrue(demo.step_matched)
        self.key(pg.K_d)
        self.assertEqual(self.g.mode, "sheet")
        self.burst(pg.K_DOWN, pg.K_1, pg.K_t)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_F10)
        self.assertTrue(self.app.settings_open)
        self.burst(pg.K_2, pg.K_t)
        self.key(pg.K_F10)
        self.assertEqual(self.g.mode, "lesson")
        self.assertEqual(demo.stored, "01")
        self.assertTrue(demo.step_matched)
        self.burst(pg.K_RETURN, pg.K_2, pg.K_t)
        self.assertEqual(demo.stored, "10")
        self.assertTrue(demo.step_matched)
        self.assertFalse(any(self.g.bits.values()))

    def test_retry_uses_the_start_of_this_step_and_stops_in_free_play(self):
        demo = self.lesson(49)
        self.burst(pg.K_t, pg.K_RETURN, pg.K_t, pg.K_t)
        self.assertTrue(demo.needs_retry)
        self.key(pg.K_r, repeat=True)
        self.key(pg.K_r, mod=pg.KMOD_CTRL)
        self.assertTrue(demo.needs_retry)
        self.burst(pg.K_r, pg.K_t)
        self.assertEqual(demo.stored, "11")
        self.assertTrue(demo.step_matched)
        while demo.step < demo.last_step:
            self.burst(pg.K_RETURN)
        self.burst(pg.K_t, pg.K_r)
        self.assertTrue(demo.clocked)
        self.assertEqual(self.g.mode, "lesson")

    def test_freeze_frame_prepared_input_survives_next_without_a_second_tick(self):
        demo = self.lesson(40)
        original = self.g.snapshot(), self.g.bits.copy(), self.g.stage
        self.burst(pg.K_1, pg.K_t, pg.K_1)
        self.assertTrue(demo.step_matched)
        self.assertFalse(demo.clocked or demo.needs_retry)
        self.assertIn("D0 is 0. Q0 still holds 1", demo.coach(""))
        self.assertEqual(demo.result["L"], 1)
        with patch.object(demo, "tick", wraps=demo.tick) as tick:
            self.key(pg.K_RETURN)
            tick.assert_not_called()
        self.assertEqual((demo.step, demo.bits), (1, {"A": 0, "Q0": 1}))
        self.assertFalse(demo.step_matched or demo.needs_retry)
        self.assertEqual(demo.next_input, ("Tick", "Press Tick"))
        self.key(pg.K_t)
        self.assertTrue(demo.step_matched)
        self.assertEqual((demo.before_tick, demo.stored, demo.result["L"]), ("1", "0", 0))
        self.burst(pg.K_r)
        self.assertEqual((demo.step, demo.bits), (1, {"A": 1, "Q0": 1}))
        self.assertFalse(demo.step_matched)
        self.burst(pg.K_BACKSPACE)
        self.assertEqual((demo.step, demo.bits), (0, {"A": 0, "Q0": 0}))
        self.burst(pg.K_RETURN)  # Skip with A already off, without having stored a 1.
        self.assertEqual((demo.step, demo.bits), (1, {"A": 1, "Q0": 1}))
        self.assertFalse(demo.clocked or demo.step_matched)
        self.assertEqual((self.g.snapshot(), self.g.bits, self.g.stage), original)

    def test_free_play_keeps_the_completed_freeze_frame_pose_until_tick(self):
        self.begin(40, wired=True)
        self.burst(pg.K_1, pg.K_t)
        g = self.g
        original = g.snapshot(), g.bits.copy(), g.stage, g.drafts.path.read_bytes()
        g.teach()
        self.frame()
        demo = g.example
        self.burst(pg.K_1, pg.K_t, pg.K_RETURN, pg.K_1, pg.K_t, pg.K_1)
        self.assertTrue(demo.step_matched)
        self.assertEqual((demo.bits, demo.result["L"]), ({"A": 1, "Q0": 0}, 0))

        with patch.object(demo, "tick", wraps=demo.tick) as tick:
            self.click(LESSON_NEXT.center)
            tick.assert_not_called()
        self.assertEqual(demo.step, demo.last_step)
        self.assertEqual((demo.bits, demo.result["D0"], demo.result["L"]), ({"A": 1, "Q0": 0}, 1, 0))
        self.assertFalse(demo.clocked or demo.step_matched)
        self.key(pg.K_t)
        self.assertEqual((demo.before_tick, demo.stored, demo.result["L"]), ("0", "1", 1))

        self.key(pg.K_BACKSPACE)
        self.assertEqual((demo.step, demo.bits), (1, {"A": 1, "Q0": 1}))
        self.key(pg.K_1)
        self.assertFalse(demo.step_matched)
        self.key(pg.K_RETURN)  # Skip the unfinished final exercise.
        self.assertEqual((demo.step, demo.bits), (demo.last_step, {"A": 0, "Q0": 0}))
        self.assertFalse(demo.clocked)
        self.key(pg.K_RETURN)
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.drafts.path.read_bytes()), original)

    def test_free_play_keeps_the_comet_on_when_d_and_q_disagree(self):
        demo = self.lesson(46)
        self.burst(pg.K_1, pg.K_t, pg.K_RETURN, pg.K_t, pg.K_RETURN, pg.K_1, pg.K_t, pg.K_1)
        self.assertTrue(demo.step_matched)
        self.assertEqual((demo.bits, demo.result["L"]), ({"A": 1, "Q0": 0}, 1))
        self.key(pg.K_RETURN)
        self.assertEqual((demo.step, demo.bits, demo.result["L"]), (demo.last_step, {"A": 1, "Q0": 0}, 1))
        self.key(pg.K_t)
        self.assertEqual((demo.bits, demo.result["L"]), ({"A": 1, "Q0": 1}, 0))

    def test_live_comet_lamp_can_change_after_the_observed_edge(self):
        demo = self.lesson(46)
        self.burst(pg.K_1, pg.K_t)
        self.assertEqual(demo.result["L"], 0)
        self.key(pg.K_1)
        self.assertTrue(demo.step_matched)
        self.assertEqual((demo.result["L"], demo.stored), (1, "1"))
        self.assertIn("lamp is on", demo.coach(""))
        self.key(pg.K_1)
        self.assertIn("lamp is off", demo.coach(""))
        self.key(pg.K_t)  # A new edge from Q=1 cannot stand for the original 0 to 1.
        self.assertTrue(demo.needs_retry)

    def test_backspace_reverses_the_step_marker_and_steady_never_drifts(self):
        for steady in (False, True):
            self.g.c.reduced_motion = steady
            self.lesson(8)
            rail = (1054, 181, 126, 5)
            start = self.pixels(rail)
            self.click(LESSON_NEXT.center, delay=.015)
            self.frame(.034)
            middle = self.pixels(rail)
            self.assertNotEqual(start, middle)
            self.frame(.38)
            self.assertEqual(self.pixels(rail) == middle, steady)
            self.key(pg.K_BACKSPACE)
            self.frame(.23)
            self.assertEqual(self.pixels(rail), start)


class InterruptedClock(BoardWindowFixture):
    def test_click_and_keyboard_explain_the_pause_without_sampling_or_losing_a_contact(self):
        self.begin(44, True)
        g = self.g
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.key(pg.K_w)
        self.key(pg.K_RETURN)
        self.key(pg.K_TAB)
        held = g.start, self.ui.contacts.target, g.tick_at, g.bits.copy(), g.stage
        self.assertTrue(g.start)
        self.assertFalse(g.clock_instruction)
        self.key(pg.K_t)
        self.assertIn("wire", g.clock_instruction)
        before = g.edit_tick_at
        self.use(g.edit_clock_target)
        self.assertGreater(g.edit_tick_at, before)
        for key in (pg.K_F1, pg.K_ESCAPE, pg.K_F10, pg.K_F10, pg.K_F3, pg.K_ESCAPE):
            self.key(key, delay=.04)
        self.assertEqual((g.start, self.ui.contacts.target, g.tick_at, g.bits, g.stage), held)
        self.key(pg.K_ESCAPE)
        self.assertFalse(g.clock_instruction)
        self.key(pg.K_t)
        self.assertEqual((g.tick_from, g.memory_value(g.bits)), (1, 3))

    def test_releasing_an_incomplete_wire_does_not_redirect_a_queued_tick_to_a_fault(self):
        self.begin(44, True)
        g = self.g
        g.remove(next(w for w in g.wires if g.pins["D1"] in w))
        self.frame()
        self.key(pg.K_w)
        self.key(pg.K_RETURN)
        self.key(pg.K_t)
        self.assertIsNotNone(g.edit_tick_at)
        self.assertIsNone(g.blocked_tick_at)
        self.player.meter_key(pg.K_ESCAPE)
        self.player.meter_key(pg.K_t)
        self.assertIsNone(g.blocked_tick_at)
        self.frame()
        self.key(pg.K_t)
        self.assertIsNotNone(g.blocked_tick_at)
        self.assertEqual(g.repair_socket, g.pins["D1"])
